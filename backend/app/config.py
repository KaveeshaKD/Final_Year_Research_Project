from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]          # .../Viduni's product


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[1] / ".env", extra="ignore")

    mongo_uri: str = "mongodb://127.0.0.1:27017"
    mongo_db: str = "ceylongo_demand"
    api_key: str | None = None                   # if set, write endpoints need header X-API-Key
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_dist: Path = ROOT / "frontend" / "dist"
    sample_data_dir: Path = ROOT / "data"
    auto_seed: bool = True                       # load the bundled datasets on first start if DB is empty


settings = Settings()
