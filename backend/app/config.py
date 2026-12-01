from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "AERIS API"
    app_version: str = "0.1.0"
    allowed_local_origin: str = "http://localhost:5173"
    ai_execution_mode: str = "offline"
    session_secret: str = "aeris-local-session-secret"

    @property
    def allowed_origins(self) -> list[str]:
        return [self.allowed_local_origin]


settings = Settings()