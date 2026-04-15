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

    def get_cameras_list(self) -> list[str]:
        return [ip.strip() for ip in self.cameras_ips.split(",") if ip.strip()]

    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

settings = Settings()
