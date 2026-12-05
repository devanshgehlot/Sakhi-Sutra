from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    api_key: str = "dev-sakhi-key-change-me"
    database_url: str = "sqlite:///./sakhi_sutra.db"
    cors_origins: str = "http://localhost:3000"

    model_config = SettingsConfigDict(env_prefix="SAKHI_", env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
