import json
from pathlib import Path
import base64

def patch_mock_data():
    mock_path = Path("test_data/mock_faces.json")
    if not mock_path.exists():
        print("Arquivo mock_faces.json não encontrado!")
        return

    try:
        with open(mock_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        registros = data.get("data", {}).get("registros", [])
        if not registros:
            print("Nenhum registro encontrado no mock.")
            return

        print(f"Lendo {len(registros)} registros...")
        
        # We will keep only 3 users to test, saving time and memory, but we will duplicate the base64?
        # Actually, let's just create 3 different records using 3 known different faces, or just connect to the real api.
        print("Para o hardware AlphaDigi, não podemos usar a mesma face repetida.")

    except Exception as e:
        print(f"Erro: {e}")

if __name__ == "__main__":
    patch_mock_data()
