from pydantic_settings import BaseSettings, SettingsConfigDict
import pathlib

# Resolve the project root (asc_bridge/)
BASE_DIR = pathlib.Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    asc_club_base_url: str = "http://192.168.10.8:8000"
    asc_club_client_id: str
    asc_club_client_secret: str
    
    # Paths relative to BASE_DIR
    mapping_db_path: str = str(BASE_DIR / "mappings.db")
    faces_cache_path: str = str(BASE_DIR / "faces_cache")
    
    sync_interval_minutes: int = 15
    sync_interval_seconds: int = 60
    
    # Hardware Config (AlphaDigi/Sunell)
    device_user: str = "admin"
    device_pass: str = "admin"
    cameras_ips: str = "" # Set in .env (comma separated)

    # Mock Settings for Testing
    mock_api_mode: bool = False
    mock_data_path: str = str(BASE_DIR / "test_data")
    debug_single_ip: str = "" # Se definido no .env, a ponte so fala com este IP
    debug_cleanup_interval: int = 0 # Em minutos. Se > 0, roda a limpeza master neste intervalo.

    # Feature Toggles (Controle de Sincronia)
    sync_faces_enabled: bool = True
    sync_plates_enabled: bool = True
    sync_guests_enabled: bool = True

    def get_cameras_list(self) -> list[str]:
        if self.debug_single_ip and self.debug_single_ip.strip():
            return [self.debug_single_ip.strip()]
        return [ip.strip() for ip in self.cameras_ips.split(",") if ip.strip()]

    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

settings = Settings()
