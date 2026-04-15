from pydantic import BaseModel
from typing import Optional, List

# Format expected from Alphadigi ARF2003
class ReaderEvent(BaseModel):
    internal_id: str
    device_id: str
    timestamp: Optional[str] = None

class PlateEvent(BaseModel):
    plate: str
    device_id: Optional[str] = None
    timestamp: Optional[str] = None

class AccessResponse(BaseModel):
    liberado: bool
    mensagem: str
    nome: Optional[str] = None
    foto_url: Optional[str] = None
    # Compatibility fields for Alphadigi/Rockchip firmware
    status: Optional[int] = None
    info: Optional[str] = None
    detail: Optional[str] = None
