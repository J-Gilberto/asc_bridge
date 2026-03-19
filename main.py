from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from models import ReaderEvent, AccessResponse
from mapping import mapping_service, init_db
from asc_api import asc_client
from sync_service import start_background_tasks
import logging
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("asc-bridge")

app = FastAPI(title="ASC Club Bridge API")

@app.on_event("startup")
async def startup():
    init_db()
    await start_background_tasks()
    logger.info("Bridge started, DB initialized, and Sync task scheduled.")

# Ponto de entrada que recebe os eventos da câmera quando alguém é identificado
@app.post("/v1/access/validate", response_model=AccessResponse)
async def validate_access(event: ReaderEvent, request: Request):
    """
    Este endpoint recebe o evento da câmera Alphadigi ARF2003.
    """
    client_ip = request.client.host
    # Tenta descobrir qual câmera enviou o alerta pelo IP dela
    device = mapping_service.get_device_by_ip(client_ip)
    device_label = device.name if device else f"Desconhecido ({client_ip})"
    
    # LOG NO TERMINAL: O que está acontecendo agora
    logger.info(f"--- NOVA IDENTIFICAÇÃO EM [{device_label}] ---")
    logger.info(f"[HARDWARE] ID Interno da Câmera: {event.internal_id}")
    
    # 1. Busca no Banco Local qual é o ID do Sócio para este ID da câmera
    equipment_id = event.device_id or (device.equipment_id if device else "generic")
    asc_id = mapping_service.get_asc_id(event.internal_id, equipment_id)
    
    if not asc_id:
        logger.warning(f"Aviso: Não encontrei mapeamento para o ID {event.internal_id} nesta câmera.")
        return AccessResponse(
            liberado=False,
            mensagem="ID não cadastrado no bridge local."
        )

    # 2. Pergunta para a API do ASC Club se esse sócio pode entrar
    try:
        result = await asc_client.validate_identifier(asc_id)
        status = "LIBERADO" if result.get("liberado") else "NEGADO"
        nome = result.get("nome", "Nome não identificado")
        
        # LOG DETALHADO NO TERMINAL
        logger.info(f"[SISTEMA CLUBE] Sócio: {nome} (ID Global: {asc_id})")
        logger.info(f"[VEREDITO] {status} - {result.get('mensagem', '')}")
        logger.info(f"------------------------------------------------")
        
        # Retorna a resposta para o Bridge saber se abre ou não o portão (futuro)
        return AccessResponse(
            liberado=result.get("liberado", False),
            mensagem=result.get("mensagem", "Acesso Negado"),
            nome=result.get("nome"),
            foto_url=result.get("fotoUrl")
        )
    except Exception as e:
        logger.error(f"Erro ao conversar com a API do Clube: {str(e)}")
        # Se der erro de internet, por segurança, não deixa entrar
        return AccessResponse(liberado=False, mensagem="Erro de conexão com o servidor central.")

@app.post("/v1/access/discovery")
async def discovery(request: Request):
    """
    Catch-all endpoint to discover the exact JSON format sent by the Alphadigi ARF2003.
    Use this to verify 'internal_id' and 'device_id' field names.
    """
    body = await request.body()
    try:
        raw_json = await request.json()
        logger.info(f"DISCOVERY: Received JSON from {request.client.host}: {json.dumps(raw_json)}")
        return {"status": "received", "data": raw_json}
    except Exception:
        logger.error(f"DISCOVERY: Received Non-JSON body from {request.client.host}: {body.decode()}")
        return {"status": "error", "message": "Expected JSON"}

@app.post("/v1/admin/mappings")
async def bulk_mappings(mappings: list[dict]):
    """
    Cadastra múltiplos mapeamentos de uma vez.
    Formato: [{"internal_id": "101", "equipment_id": "192.168.10.200", "asc_id": "S123"}]
    """
    count = 0
    for item in mappings:
        mapping_service.update_mapping(
            item["internal_id"], 
            item["equipment_id"], 
            item["asc_id"]
        )
        count += 1
    return {"status": "success", "inserted": count}

@app.delete("/v1/admin/mappings")
async def delete_mapping(internal_id: str, equipment_id: str):
    """
    Remove um mapeamento específico.
    """
    mapping_service.delete_mapping(internal_id, equipment_id)
    return {"status": "success", "message": f"Mapeamento {internal_id} @ {equipment_id} removido."}

@app.delete("/v1/admin/mappings/clear")
async def clear_mappings():
    """
    CUIDADO: Limpa TODOS os mapeamentos do sistema local.
    """
    mapping_service.clear_all_mappings()
    return {"status": "success", "message": "Todos os mapeamentos foram removidos."}

@app.get("/health")
def health():
    return {"status": "ok"}
