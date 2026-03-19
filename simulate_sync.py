import base64
import os
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("simulation")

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

# Simulação: Uma imagem 1x1 preta em Base64
TEST_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
MEMBER_ID = "SIMULADO_001"

print(f"--- Iniciando Simulação de Conversão ---")
path = save_base64_image(TEST_B64, MEMBER_ID)

if path and os.path.exists(path):
    size = os.path.getsize(path)
    print(f"SUCESSO: Imagem salva em: {path}")
    print(f"Tamanho do arquivo: {size} bytes")
else:
    print("FALHA: Arquivo não foi criado.")
