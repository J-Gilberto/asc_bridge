from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from typing import List, Dict
from app.models.schemas import ReaderEvent, PlateEvent, AccessResponse
from app.services.mapping_manager import mapping_service
from app.db.local_db import init_db
from app.services.asc_client import asc_client
from app.services.sync_worker import run_sync_faces, run_sync_plates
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
    asyncio.create_task(run_sync_faces())
    asyncio.create_task(run_sync_plates())
    logger.info("Bridge started, DB initialized, and sync tasks scheduled.")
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
