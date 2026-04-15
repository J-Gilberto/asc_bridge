import json
from pathlib import Path

def truncate_mock():
    mock_path = Path("test_data/mock_faces.json")
    if not mock_path.exists():
        print("Arquivo mock não encontrado!")
        return

    with open(mock_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Pega apenas os 10 primeiros
    registros = data.get("data", {}).get("registros", [])
    data["data"]["registros"] = registros[:10]
    data["data"]["totalRegistros"] = len(data["data"]["registros"])

    # Salva o arquivo de volta apenas com 10
    with open(mock_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Pronto! mock_faces.json agora possui apenas {len(data['data']['registros'])} registros.")

if __name__ == "__main__":
    truncate_mock()
