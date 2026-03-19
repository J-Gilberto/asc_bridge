import httpx
import time
from typing import Optional, Dict, Any
from config import settings

# Cliente para conversar com a API do ASC Club via Internet
class ASCClubClient:
    def __init__(self):
        # Pega as URLs e chaves das configurações
        self.base_url = settings.asc_club_base_url.rstrip("/")
        self.client_id = settings.asc_club_client_id
        self.client_secret = settings.asc_club_client_secret
        # Variáveis internas para controlar o "Token" (senha temporária)
        self._token: Optional[str] = None
        self._token_expires_at: float = 0

    async def _get_token(self) -> str:
        """Pede ou renova a 'chave de acesso' (Token JWT) para a API."""
        # Se eu já tenho um token e ele ainda é válido, uso o mesmo
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token

        # Caso contrário, faço o login na API do ASC Club
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/auth/token",
                json={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret
                },
                timeout=10.0
            )
            response.raise_for_status()
            data = response.json()
            
            self._token = data["access_token"]
            # Definimos que o login vale por 1 hora (3600 segundos)
            self._token_expires_at = time.time() + 3600 
            return self._token

    async def validate_identifier(self, identifier: str) -> Dict[str, Any]:
        """Calls POST /v1/access/validate-identifier"""
        # MOCK PARA TESTE LOCAL (João Gilberto)
        if identifier == "JOAO_GILBERTO_ASC":
            return {
                "liberado": True,
                "mensagem": "Bem-vindo de volta!",
                "nome": "João Gilberto",
                "fotoUrl": None
            }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/access/validate-identifier",
                headers={"Authorization": f"Bearer {token}"},
                json={"valor": identifier},
                timeout=3.0
            )
            # We don't raise_for_status here as 400/403 might contain business logic denial reasons
            return response.json()

    async def sync_faces(self, page: int = 1, page_size: int = 100) -> Dict[str, Any]:
        """Calls POST /v1/sync/faces"""
        token = await self._get_token()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v1/sync/faces",
                headers={"Authorization": f"Bearer {token}"},
                json={"page": page, "pageSize": page_size},
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()

asc_client = ASCClubClient()
