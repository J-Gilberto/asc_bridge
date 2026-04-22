import httpx
import time
from typing import Optional, Dict, Any
from app.core.config import settings

class ASCClubClient:
    def __init__(self):
        self.base_url = settings.asc_club_base_url.rstrip("/")
        self.client_id = settings.asc_club_client_id
        self.client_secret = settings.asc_club_client_secret
        self._token: Optional[str] = None
        self._token_expires_at: float = 0

    async def _get_token(self) -> str:
        """Requests or renews JWT access token."""
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/auth/token",
                json={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret
                },
                timeout=10.0
            )
            response.raise_for_status()
            data = response.json()
            
            self._token = data["access_token"]
            self._token_expires_at = time.time() + 3600 
            return self._token

    async def validate_identifier(self, identifier: str) -> Dict[str, Any]:
        """Validates a face identifier (ASC Club ID) using v1."""
        async with httpx.AsyncClient() as client:
            token = await self._get_token()
            response = await client.post(
                f"{self.base_url}/v1/access/validate-identifier",
                headers={"Authorization": f"Bearer {token}"},
                json={"valor": identifier, "tipoValor": "Facial"},
                timeout=3.0
            )
            return response.json()

    async def validate_plate(self, plate: str, local_id: Optional[int] = None) -> Dict[str, Any]:
        """Validates a vehicle plate (LPR) using v1."""
        async with httpx.AsyncClient() as client:
            token = await self._get_token()
            payload = {"placa": plate}
            if local_id:
                payload["local_id"] = local_id

            response = await client.post(
                f"{self.base_url}/v1/access/validate-plate",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
                timeout=3.0
            )
            return response.json()

    async def sync_faces(self, desde: Optional[str] = None, ate: Optional[str] = None) -> Dict[str, Any]:
        """Fetches synchronized face records using v1 POST."""
        if settings.mock_api_mode:
            import json, logging
            from pathlib import Path
            log = logging.getLogger(__name__)
            log.info("[MOCK] Retornando dados falsos para faces.")
            mock_path = Path("test_data/mock_faces.json")
            if mock_path.exists():
                with open(mock_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            return {"success": True, "data": {"registros": [], "totalRegistros": 0}}

        import logging as _logging
        _log = _logging.getLogger("asc-bridge")

        token = await self._get_token()
        payload = {}
        if desde:
            payload["desde"] = desde
        else:
            # Ponto de partida: 2 anos atras (nao 1970 que retorna GB de dados e trava)
            from datetime import datetime, timedelta
            dois_anos = (datetime.utcnow() - timedelta(days=730)).strftime("%Y-%m-%dT%H:%M:%S")
            payload["desde"] = dois_anos
            _log.info(f"[FACES] Primeiro sync - buscando desde {dois_anos} (2 anos atras)")

        if ate:
            payload["ate"] = ate

        _log.info(f"[FACES] Enviando request com desde={payload.get('desde')} ...")

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/sync/faces",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
                timeout=120.0
            )
            _log.info(f"[FACES] Resposta: HTTP {response.status_code}, {len(response.content)} bytes")
            response.raise_for_status()

            try:
                data = response.json()
                _log.info("[FACES] JSON decodificado OK.")
                return data
            except Exception as e:
                _log.error(f"[FACES] ERRO JSON: {e}")
                return {"success": False, "message": f"JSON decode error: {e}", "data": {"registros": [], "totalRegistros": 0}}

    async def sync_lpr(self, desde: Optional[str] = None) -> Dict[str, Any]:
        """Fetches synchronized plate (LPR) records using v1 POST."""
        if settings.mock_api_mode:
            import json, pathlib
            mock_file = pathlib.Path(settings.mock_data_path) / "mock_plates.json"
            if mock_file.exists():
                with open(mock_file, "r") as f:
                    return json.load(f)
            return {"success": True, "data": {"registros": [], "totalRegistros": 0}}

        token = await self._get_token()
        payload = {}
        if desde: payload["desde"] = desde

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/sync/lpr",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()

    async def get_convites(self, dia: Optional[str] = None) -> Dict[str, Any]:
        """Busca a lista de convidados pré-cadastrados para o dia."""
        token = await self._get_token()
        params = {}
        if dia:
            params["dia"] = dia
        else:
            from datetime import datetime
            params["dia"] = datetime.now().strftime("%Y-%m-%d")

        async with httpx.AsyncClient() as client:
            # Revertido para GET pois POST retornou 405 (Não Permitido)
            response = await client.get(
                f"{self.base_url}/v1/access/convites",
                headers={"Authorization": f"Bearer {token}"},
                params=params,
                timeout=30.0
            )
            # Se der erro 500 aqui, o problema está no servidor 192.168.10.8
            response.raise_for_status()
            return response.json()

asc_client = ASCClubClient()
