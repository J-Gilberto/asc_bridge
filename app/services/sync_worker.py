import asyncio
import logging
import base64
import os
import requests
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any
from app.services.asc_client import asc_client
from app.services.mapping_manager import mapping_service
from app.core.config import settings

logger = logging.getLogger("asc-bridge")

def get_image_hash(b64_data: str) -> str:
    """Calcula o MD5 do conteúdo base64 para detectar mudanças."""
    if not b64_data: return ""
    return hashlib.md5(b64_data.encode()).hexdigest()

def save_photo(external_id: str, b64_data: str) -> Optional[str]:
    """Decodes base64, converte para JPEG real com Pillow e salva em disco.
    
    AlphaDigi retorna erro 4203 (face extraction failed) quando recebe
    imagens em formato incorreto (ex: PNG salvo com extensão .jpeg).
    Pillow garante que o arquivo de saída seja um JPEG válido.
    """
    if not b64_data:
        return None
    try:
        from PIL import Image
        import io

        os.makedirs(settings.faces_cache_path, exist_ok=True)
        filepath = os.path.join(settings.faces_cache_path, f"{external_id}.jpeg")

        # Strip data URI prefix se existir (ex: "data:image/png;base64,...")
        if "," in b64_data:
            b64_data = b64_data.split(",")[1]

        raw_bytes = base64.b64decode(b64_data)

        # Pillow detecta o formato real (PNG, BMP, WEBP, JPEG, etc.)
        # e converte para JPEG puro que a AlphaDigi consegue processar
        img = Image.open(io.BytesIO(raw_bytes))

        # Converter para RGB (remove canal alpha de PNGs, por exemplo)
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        elif img.mode != "RGB":
            img = img.convert("RGB")

        # Salvar como JPEG com qualidade alta
        img.save(filepath, format="JPEG", quality=90)
        logger.debug(f"Foto salva: {filepath} (formato original: {img.format or 'desconhecido'}, modo: {img.mode})")
        return filepath

    except Exception as e:
        logger.error(f"Erro ao salvar foto de {external_id}: {e}")
        return None

def push_face_to_hardware(external_id: str, nome: str, photo_path: str, is_allowed: bool) -> bool:
    """Sends face to AlphaDigi hardware using multipart/form-data.
    
    Campos corretos descobertos via test_turnstile.py:
    - Arquivo: chave 'file' (nao 'FaceImage')
    - Grupo: campo 'GroupID' (nao 'GroupType')
    - Obrigatorio: 'UniqueID' e 'PassPermissionEnable'
    - Endpoints: AddPersonInfoAndFaceImage (novo) / UpdatePersonInfoAndFaceImage (existente)
    """
    if not photo_path or not os.path.exists(photo_path):
        logger.error(f"[HARDWARE] Arquivo de foto não encontrado para {nome}")
        return False

    import re
    group_id = 2 if is_allowed else 3
    success_any = False

    numeric_id = re.sub(r'[^0-9]', '', str(external_id))
    if not numeric_id:
        numeric_id = str(abs(hash(external_id)) % 100000)

    with open(photo_path, "rb") as img:
        img_bytes = img.read()

    logger.info(f"Foto length: {len(img_bytes)}")

    # Campos corretos conforme test_turnstile.py
    data = {
        'UniqueID':             numeric_id,
        'PersonID':             numeric_id,
        'Name':                 nome,
        'PassPermissionEnable': 'true',
        'GroupID':              str(group_id),  # GroupID, nao GroupType!
    }
    # Chave do arquivo e 'file', nao 'FaceImage'!
    files = {'file': (f'{external_id}.jpeg', img_bytes, 'image/jpeg')}

    for ip in settings.get_cameras_list():
        try:
            logger.info(f"[HARDWARE] Enviando {nome} ({external_id}) para {ip} (Grupo: {group_id})")
            auth = (settings.device_user, settings.device_pass)

            # --- Tentativa 1: ADD (pessoa nova) ---
            url_add = f"http://{ip}/FaceGroup/AddPersonInfoAndFaceImage"
            resp = requests.post(url_add, data=data, files=files, auth=auth, timeout=15)

            if resp.status_code == 200 and "<statusCode>0</statusCode>" in resp.text:
                logger.info(f"[HARDWARE] ✅ Add OK {ip} ({nome})")
                success_any = True
                continue

            # --- Tentativa 2: UPDATE (pessoa ja existe no dispositivo) ---
            logger.warning(f"[HARDWARE] Add => {resp.text[:200]}. Tentando Update...")
            url_upd = f"http://{ip}/FaceGroup/UpdatePersonInfoAndFaceImage"
            resp2 = requests.post(url_upd, data=data, files=files, auth=auth, timeout=15)

            if resp2.status_code == 200 and "<statusCode>0</statusCode>" in resp2.text:
                logger.info(f"[HARDWARE] ✅ Update OK {ip} ({nome})")
                success_any = True
            else:
                logger.error(f"[HARDWARE] ❌ Add+Update falhou {ip} ({nome}): {resp2.text[:300]}")

        except requests.exceptions.ConnectionError:
            logger.error(f"[HARDWARE] Conexao recusada com {ip}: catraca offline?")
        except Exception as e:
            logger.error(f"[HARDWARE] Erro inesperado com {ip}: {e}")

    return success_any


async def process_member_delta(reg: Dict[str, Any]) -> bool:
    """Processa um único registro de alteração de sócio."""
    external_id = reg.get("externalId") or reg.get("internalId")
    nome = reg.get("nome")
    
    # Lógica de Status v1: Ativo + Acesso + Adimplente
    ativo_face = reg.get("ativo_face", True)
    ativo_acesso = reg.get("ativo_acesso", True)
    adimplente = reg.get("adimplente", True)
    
    # Sócio só está liberado (Grupo 2) se todos os critérios forem True
    is_allowed = bool(ativo_face and ativo_acesso and adimplente)
    b64_photo = reg.get("imagemBase64")
    
    # 1. Verificar estado local
    local_record = mapping_service.get_face(external_id)
    new_hash = get_image_hash(b64_photo) if b64_photo else None
    
    needs_hardware_push = False
    
    if not local_record:
        # Novo Sócio
        logger.info(f"[NEW] Registrando novo sócio: {nome} ({external_id})")
        needs_hardware_push = True
    else:
        # Sócio existente - verificar se status ou foto mudaram
        if local_record.ativo != is_allowed:
            logger.info(f"[STATUS] Mudança de status para {nome}: {'LIBERADO' if is_allowed else 'BLOQUEADO'}")
            needs_hardware_push = True
        
        if new_hash and local_record.foto_hash != new_hash:
            logger.info(f"[PHOTO] Nova foto detectada para {nome}")
            needs_hardware_push = True

    if needs_hardware_push:
        photo_path = None
        if b64_photo:
            photo_path = save_photo(external_id, b64_photo)
        elif local_record:
            photo_path = local_record.imagem_path

        # Tentar empurrar para o hardware
        success = push_face_to_hardware(external_id, nome, photo_path, is_allowed)
        
        # CORREÇÃO: Só salva no banco local se o hardware aceitou.
        # Se falhar (catraca offline), NÃO registra como "feito" — 
        # assim o próximo ciclo vai tentar novamente.
        if success:
            mapping_service.update_face_record(
                external_id=external_id,
                nome=nome,
                ativo=is_allowed,
                foto_hash=new_hash or (local_record.foto_hash if local_record else None),
                imagem_path=photo_path
            )
            logger.info(f"[DB] ✅ Sócio {nome} ({external_id}) salvo no banco local.")
        else:
            logger.warning(f"[DB] ⚠️ Hardware falhou para {nome} ({external_id}). Não salvo no banco — será retentado no próximo ciclo.")
        return success
    
    return False


async def run_sync_faces():
    """Background loop for incremental face sync."""
    logger.info(f"Starting INCREMENTAL FACES sync loop ({settings.sync_interval_seconds}s)")
    while True:
        try:
            # 1. Obter último timestamp de sucesso
            last_sync_dt = mapping_service.get_last_sync("faces")
            desde = last_sync_dt.strftime("%Y-%m-%dT%H:%M:%S") if last_sync_dt else None
            
            # 2. Chamar API v1 (POST)
            logger.info(f"Chamando API de faces com desde={desde}")
            response_data = await asc_client.sync_faces(desde=desde)
            logger.info(f"Resposta da API Faces: success={response_data.get('success')}, total={response_data.get('data', {}).get('totalRegistros', 0)}, ate={response_data.get('data', {}).get('ate')}")
            
            if not response_data.get("success"):
                logger.error(f"API returned success=false: {response_data.get('message')}")
                continue
                
            data = response_data.get("data", {})
            registros = data.get("registros", [])
            total = data.get("totalRegistros", 0)
            proximo_desde = data.get("ate") # API nos diz até onde sincronizou
            
            if total > 0:
                logger.info(f"[SYNC] Recebidos {total} registros de alteração.")
                updated = 0
                for reg in registros:
                    if await process_member_delta(reg):
                        updated += 1
                logger.info(f"[SYNC] Hardware atualizado para {updated} pessoas.")
            
            # 3. Salvar checkpoint
            if proximo_desde:
                # O formato da API é ISO, vamos converter para datetime
                try:
                    # Remove fuso se necessário para simplicidade do SQLite
                    clean_ts = proximo_desde.split(".")[0].replace("Z", "")
                    new_sync_dt = datetime.strptime(clean_ts, "%Y-%m-%dT%H:%M:%S")
                    mapping_service.update_last_sync("faces", new_sync_dt)
                except Exception as ex:
                    logger.warning(f"Erro ao salvar checkpoint de tempo: {ex}")

        except Exception as e:
            logger.error(f"Critical error in sync faces loop: {e}")
        
        await asyncio.sleep(settings.sync_interval_seconds)

async def run_sync_plates():
    """Background loop for incremental plate (LPR) sync."""
    logger.info(f"Starting INCREMENTAL PLATES sync loop ({settings.sync_interval_seconds * 2}s)")
    while True:
        try:
            # 1. Obter último timestamp
            last_sync_dt = mapping_service.get_last_sync("plates")
            desde = last_sync_dt.strftime("%Y-%m-%dT%H:%M:%S") if last_sync_dt else None

            # 2. Chamar API v1 (POST)
            response_data = await asc_client.sync_lpr(desde=desde)
            
            if not response_data.get("success"):
                logger.error(f"LPR API returned success=false: {response_data.get('message')}")
                continue
                
            data = response_data.get("data", {})
            registros = data.get("registros", [])
            total = data.get("totalRegistros", 0)
            proximo_desde = data.get("ate")
            
            if total > 0:
                logger.info(f"[LPR] Recebidas {total} placas novas/alteradas.")
                updated_count = 0
                for item in registros:
                    placa = item.get("placa")
                    nome = item.get("nome") or "Proprietario Desconhecido"
                    ativo = item.get("ativo", True)
                    
                    if not placa: continue
                    
                    if mapping_service.update_plate_record(plate=placa, nome=nome, ativo=ativo):
                        updated_count += 1
                
                if updated_count > 0:
                    logger.info(f"[LPR] Sincronia de placas finalizada: {updated_count} atualizadas.")

            # 3. Salvar checkpoint
            if proximo_desde:
                try:
                    clean_ts = proximo_desde.split(".")[0].replace("Z", "")
                    new_sync_dt = datetime.strptime(clean_ts, "%Y-%m-%dT%H:%M:%S")
                    mapping_service.update_last_sync("plates", new_sync_dt)
                except Exception:
                    pass

        except Exception as e:
            logger.error(f"Critical error in sync plates loop: {e}")
        
        await asyncio.sleep(settings.sync_interval_seconds * 2)
