import asyncio
import logging
import base64
import os
from asc_api import asc_client
from mapping import mapping_service
from config import settings

logger = logging.getLogger("asc-bridge-sync")

# Pasta para armazenar as fotos convertidas
FACES_DIR = "faces_cache"
if not os.path.exists(FACES_DIR):
    os.makedirs(FACES_DIR)

def save_base64_image(b64_string: str, member_id: str) -> str:
    """Converte Base64 para JPEG e salva localmente."""
    try:
        # Remover cabeçalho se houver (ex: data:image/jpeg;base64,)
        if "," in b64_string:
            b64_string = b64_string.split(",")[1]
            
        img_data = base64.b64decode(b64_string)
        file_path = os.path.join(FACES_DIR, f"{member_id}.jpg")
        
        with open(file_path, "wb") as f:
            f.write(img_data)
        
        return file_path
    except Exception as e:
        logger.error(f"Erro ao converter imagem para {member_id}: {str(e)}")
        return ""

async def run_sync_faces():
    """
    Periodically fetches faces from ASC Club to ensure mapping/info is up to date.
    """
    logger.info("Starting background sync for faces...")
    while True:
        try:
            page = 1
            while True:
                data = await asc_client.sync_faces(page=page)
                faces = data.get("faces", [])
                if not faces:
                    break
                
                for user in faces:
                    member_id = user.get("id")
                    b64_photo = user.get("photoBase64")
                    
                    if b64_photo:
                        path = save_base64_image(b64_photo, member_id)
                        if path:
                            logger.info(f"Foto salva para {member_id}: {path}")
                    
                logger.info(f"Synced page {page}: {len(faces)} users processed.")
                
                if page >= data.get("pages", 1):
                    break
                page += 1
            
            logger.info("Sync completed. Sleeping.")
        except Exception as e:
            logger.error(f"Sync failed: {str(e)}")
        
        await asyncio.sleep(settings.sync_interval_minutes * 60)

async def start_background_tasks():
    loop = asyncio.get_event_loop()
    loop.create_task(run_sync_faces())
