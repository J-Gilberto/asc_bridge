from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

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

class GuestCheckin(BaseModel):
    guest_id: str
    documento: str
    foto_base64: str

class GuestSchema(BaseModel):
    guest_id: str
    nome: str
    num_conv: Optional[str] = None
    dt_ini: datetime
    dt_fim: datetime
    status_hardware: int
    imagem_path: Optional[str] = None

    class Config:
        from_attributes = True

class GuestDebugPayload(BaseModel):
    nome: str
    external_id: str
    foto_base64: str
    segundos_validos: Optional[int] = 60
