from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from typing import List, Dict, Optional
from app.models.schemas import ReaderEvent, PlateEvent, AccessResponse, GuestCheckin, GuestSchema, GuestDebugPayload
from app.services.mapping_manager import mapping_service
from app.db.local_db import init_db
from app.services.asc_client import asc_client
from app.services.sync_worker import (
    run_sync_faces, run_sync_plates, run_sync_convites, 
    run_expiration_watcher, push_face_to_hardware, save_photo,
    run_nightly_cleanup_worker, wipe_hardware_group, generate_fresh_hw_id
)
from app.core.config import settings
import logging
import json
import asyncio
from contextlib import asynccontextmanager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("asc-bridge")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    # Inicia os workers de sincronia em background
    if settings.sync_faces_enabled:
        asyncio.create_task(sync_worker.run_face_sync())
    
    if settings.sync_plates_enabled:
        asyncio.create_task(sync_worker.run_plate_sync())

    if settings.sync_guests_enabled:
        # Loop principal de convidados (Verifica novos convites na API ASC)
        asyncio.create_task(sync_worker.run_sync_convites())
        # Zelador (Remove convidados expirados do hardware)
        asyncio.create_task(sync_worker.run_expiration_watcher())
    
    # Worker de manutenção master (Limpeza profunda opcional)
    if settings.debug_cleanup_interval > 0:
        asyncio.create_task(sync_worker.run_master_cleanup_worker())

    logger.info(f"Bridge started (Faces Sync: {settings.sync_faces_enabled}, Plates Sync: {settings.sync_plates_enabled}, Guests Sync: {settings.sync_guests_enabled})")
    yield
    # Shutdown

app = FastAPI(title="ASC Club Bridge API", lifespan=lifespan)

@app.post("/v1/access/validate", response_model=AccessResponse)
async def validate_access(event: ReaderEvent, request: Request):
    client_ip = request.client.host
    device = mapping_service.get_device_by_ip(client_ip)
    device_label = device.name if device else f"Unknown ({client_ip})"
    
    logger.info(f"--- NEW IDENTIFICATION AT [{device_label}] ---")
    logger.info(f"[HARDWARE] Camera Internal ID: {event.internal_id}")
    
    equipment_id = event.device_id or (device.equipment_id if device else "generic")
    asc_id = mapping_service.get_asc_id(event.internal_id, equipment_id)
    
    if not asc_id:
        logger.warning(f"Warning: No mapping found for ID {event.internal_id} on this camera.")
        return AccessResponse(
            liberado=False,
            status=0,
            mensagem="ID not identified. Please contact reception.",
            info="ID not identified"
        )

    # 2. LOCAL VERIFICATION (CACHE)
    face_local = mapping_service.get_face(asc_id)
    
    if face_local:
        status_local = "ALLOWED (Local)" if face_local.ativo else "DENIED (Local Blacklist)"
        logger.info(f"[LOCAL DB] Member: {face_local.nome} | Status: {status_local}")
        
        if not face_local.ativo:
            msg = face_local.get_access_message()
            return AccessResponse(
                liberado=False,
                status=0,
                mensagem=msg,
                info=msg
            )
    
    # 3. ASC Club API Consultation
    try:
        result = await asc_client.validate_identifier(asc_id)
        status = "ALLOWED" if result.get("liberado") else "DENIED"
        nome = result.get("nome", "Unknown Name")
        
        logger.info(f"[ASC SYSTEM] Member: {nome} (Global ID: {asc_id})")
        logger.info(f"[API VERDICT] {status} - {result.get('mensagem', '')}")
        logger.info(f"------------------------------------------------")
        
        msg_api = result.get("mensagem")
        if not msg_api:
            msg_api = "Access allowed" if result.get("liberado") else "Access denied, contact support"
            
        return AccessResponse(
            liberado=result.get("liberado", False),
            status=1 if result.get("liberado") else 0,
            mensagem=msg_api,
            info=msg_api,
            nome=nome,
            foto_url=result.get("fotoUrl"),
            detail=result.get("detail")
        )
    except Exception as e:
        logger.error(f"Error communicating with ASC API: {str(e)}")
        
        # OFFLINE LOGIC
        if face_local and face_local.ativo:
            logger.info(f"[OFFLINE MODE] Allowing {face_local.nome} via Local Cache.")
            msg = face_local.get_access_message()
            return AccessResponse(
                liberado=True,
                status=1,
                mensagem=msg,
                info=msg,
                nome=face_local.nome
            )
            
        return AccessResponse(liberado=False, mensagem="Connection error and no local record found.")

@app.post("/v1/access/plate/validate", response_model=AccessResponse)
async def validate_plate_access(event: PlateEvent, request: Request):
    client_ip = request.client.host
    device = mapping_service.get_device_by_ip(client_ip)
    device_label = device.name if device else f"LPR ({client_ip})"
    
    logger.info(f"--- NEW PLATE IDENTIFIED AT [{device_label}] ---")
    logger.info(f"[LPR] Plate: {event.plate}")
    
    plate_local = mapping_service.get_plate(event.plate)
    
    if plate_local:
        status_local = "ALLOWED (Cache)" if plate_local.ativo else "DENIED (Cache)"
        logger.info(f"[LOCAL DB] Member: {plate_local.nome} | Status: {status_local}")
        
        return AccessResponse(
            liberado=plate_local.ativo,
            status=1 if plate_local.ativo else 0,
            mensagem=plate_local.get_access_message(),
            info=plate_local.get_access_message(),
            nome=plate_local.nome
        )
    
    logger.warning(f"[LOCAL DB] Plate {event.plate} not found.")
    return AccessResponse(
        liberado=False,
        status=0,
        mensagem="Vehicle not identified or access blocked.",
        info="Vehicle not identified"
    )

@app.post("/v1/admin/mappings")
async def bulk_mappings(mappings: List[dict]):
    count = 0
    for item in mappings:
        mapping_service.update_mapping(
            item["internal_id"], 
            item["equipment_id"], 
            item["asc_id"]
        )
        count += 1
    return {"status": "success", "inserted": count}

# --- GUEST BACKEND ENDPOINTS ---

@app.get("/v1/guests/pending", response_model=List[GuestSchema])
async def list_pending_guests():
    """Retorna lista de convidados pré-sincronizados que aguardam check-in."""
    return mapping_service.get_pending_guests()

@app.post("/v1/guests/checkin")
async def guest_checkin(checkin: GuestCheckin):
    """
    Realiza o check-in do convidado:
    1. Salva a foto física em disco.
    2. Atualiza o banco local com o status 'Ativo' (2).
    3. Envia os dados para as catracas (Grupo 2).
    """
    logger.info(f"[GUEST CHECKIN] Processando {checkin.guest_id}")
    
    # 1. Salvar Foto
    imagem_path = save_photo(checkin.guest_id, checkin.foto_base64)
    if not imagem_path:
        raise HTTPException(status_code=400, detail="Erro ao processar foto facial.")
    
    # 2. Buscar dados do convidado no banco
    # Precisamos do nome para enviar ao hardware
    db_guest = None
    # Como o mapping_service não tem um get_guest direto ainda, vamos usar uma busca simples
    # (ou melhor, adicionar no mapping_service para manter o padrão)
    # Por enquanto, vamos assumir que o update_guest_checkin faz o trabalho de DB
    
    # Precisamos do nome agora para o hardware!
    # Vou buscar na lista de pendentes rapidamente
    pending = mapping_service.get_pending_guests()
    db_guest = next((g for g in pending if g.guest_id == checkin.guest_id), None)
    
    if not db_guest:
        raise HTTPException(status_code=404, detail="Convidado não encontrado ou já processado.")

    # 3. Gerar ID fresco e único para o hardware (evita erro 4200 por conflito de ID)
    fresh_hw_id = generate_fresh_hw_id()
    logger.info(f"[GUEST CHECKIN] Usando hw_id fresco: {fresh_hw_id} para {db_guest.nome}")

    # 4. Atualizar Hardware (Grupo 2 - Branco)
    success = push_face_to_hardware(
        external_id=checkin.guest_id,
        nome=db_guest.nome,
        photo_path=imagem_path,
        is_allowed=True,
        hw_id_override=fresh_hw_id  # ID único por sessão
    )
    
    if not success:
        raise HTTPException(status_code=503, detail="Falha ao comunicar com as catracas. Tente novamente.")

    # 5. Atualizar Banco Local (salva o hw_id para rastreabilidade)
    mapping_service.update_guest_checkin(
        guest_id=checkin.guest_id,
        documento=checkin.documento,
        imagem_path=imagem_path,
        hw_numeric_id=fresh_hw_id
    )
    
    return {"status": "success", "message": f"Check-in concluído para {db_guest.nome}"}

@app.post("/v1/admin/hardware/wipe-group/{group_id}")
async def manual_wipe_group(group_id: int):
    """Executa a limpeza absoluta MANUAL de um grupo específico em todas as catracas."""
    logger.warning(f"[ADMIN] Requisição de limpeza MANUAL absoluta para Grupo {group_id}")
    success = await wipe_hardware_group(group_id)
    if not success:
        raise HTTPException(status_code=503, detail="Falha ao limpar algumas ou todas as catracas. Verifique os logs.")
    return {"status": "success", "message": f"Comando de limpeza absoluta enviado para o Grupo {group_id}"}

@app.post("/debug/sync-guest")
async def debug_sync_guest(payload: GuestDebugPayload):
    """
    ROTA DE DEBUG: Permite injetar um convidado manualmente no hardware.
    Útil para testes de campo quando a API do ASC está fora do ar.
    
    O fluxo simula o comportamento real do Bridge:
    1. Recebe Nome, ID Alfanumérico e Foto (Base64).
    2. Salva a foto localmente.
    3. Persiste no banco SQLite com tempo de expiração customizado.
    4. Envia imediatamente para as catracas AlphaDigi.
    """
    from datetime import datetime, timedelta
    import os
    
    logger.info(f"--- DEBUG SYNC INITIATED ---")
    logger.info(f"[DEBUG] Nome: {payload.nome} | UniqueID (External): {payload.external_id}")
    
    # 1. Preparar IDs e Datas
    # Usamos um prefixo para não confundir com convites reais
    guest_id = f"DEBUG_{payload.external_id}"
    dt_ini = datetime.now()
    dt_fim = dt_ini + timedelta(seconds=payload.segundos_validos)
    
    # 2. Salvar Imagem localmente (como se tivesse vindo da API)
    photo_path = save_photo(guest_id, payload.foto_base64)
    if not photo_path:
        raise HTTPException(status_code=500, detail="Falha ao salvar foto no Bridge")
        
    # 3. Persistir no banco local
    # Isso permite que o Zelador encontre o registro para expirar depois
    try:
        mapping_service.upsert_guest_record(
            guest_id=guest_id,
            nome=payload.nome,
            num_conv="DEBUG",
            dt_ini=dt_ini,
            dt_fim=dt_fim,
            external_id=payload.external_id
        )
    except Exception as e:
        logger.error(f"[DEBUG] Erro ao salvar registro no banco: {e}")
        raise HTTPException(status_code=500, detail=f"Erro no banco: {str(e)}")

    # 4. Enviar para o Hardware
    # Geramos um hw_id_override para evitar conflito 4200
    fresh_hw_id = generate_fresh_hw_id()
    
    try:
        success = push_face_to_hardware(
            external_id=guest_id, 
            nome=payload.nome,
            photo_path=photo_path,
            is_allowed=True,
            hw_id_override=fresh_hw_id
        )
        
        if success:
            logger.info(f"[DEBUG] ✅ Registro enviado para hardware com sucesso! (HW_ID: {fresh_hw_id})")
            # Atualiza status para Check-in OK e salva o hw_id
            mapping_service.update_guest_status(guest_id, 2)
            mapping_service.update_guest_checkin(
                guest_id=guest_id,
                documento="DEBUG",
                imagem_path=photo_path,
                hw_numeric_id=fresh_hw_id
            )
            return {
                "success": True, 
                "message": f"Convidado {payload.nome} sincronizado. Expira em {payload.segundos_validos}s.",
                "guest_id": guest_id,
                "hw_id": fresh_hw_id,
                "expires_at": dt_fim.isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail="Falha na sincronização com hardware")
            
    except Exception as e:
        logger.error(f"[DEBUG] Erro na sincronização: {e}")
        raise HTTPException(status_code=500, detail=f"Erro Sync: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
