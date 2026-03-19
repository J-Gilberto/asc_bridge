from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    asc_club_base_url: str = "https://api.asc-club.com.br"
    asc_club_client_id: str
    asc_club_client_secret: str
    mapping_db_path: str = "mappings.db"
    sync_interval_minutes: int = 15

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
