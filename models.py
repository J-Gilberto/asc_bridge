from pydantic import BaseModel
from typing import Optional, List

# Format expected from Alphadigi ARF2003 (placeholder until confirmed)
class ReaderEvent(BaseModel):
    internal_id: str
    device_id: str
    timestamp: Optional[str] = None

class AccessResponse(BaseModel):
    liberado: bool
    mensagem: str
    nome: Optional[str] = None
    foto_url: Optional[str] = None
