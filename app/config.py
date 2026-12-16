from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    api_key: str = Field(default="dev-sakhi-key-change-me", validation_alias="SAKHI_API_KEY")
    database_url: str = Field(default="sqlite:///./sakhi_sutra.db",
                              validation_alias=AliasChoices("SAKHI_DATABASE_URL", "DATABASE_URL"))
    cors_origins: str = Field(default="http://localhost:3000",
                              validation_alias=AliasChoices("SAKHI_CORS_ORIGINS", "CORS_ORIGINS"))
    public_base_url: str = Field(default="https://sakhi-sutra-api.onrender.com",
                                 validation_alias="SAKHI_PUBLIC_BASE_URL")
    buyer_order_intake_tokens: str = Field(default="{}",
        validation_alias="SAKHI_BUYER_ORDER_INTAKE_TOKENS")
    leader_username: str | None = Field(default=None, validation_alias="SAKHI_LEADER_USERNAME")
    leader_password: str | None = Field(default=None, validation_alias="SAKHI_LEADER_PASSWORD")
    voice_session_minutes: int = 30
    lyzr_api_key: str | None = Field(default=None, validation_alias="LYZR_API_KEY")
    lyzr_agent_id: str | None = Field(default=None, validation_alias="LYZR_AGENT_ID")
    lyzr_user_id: str = Field(default="sakhi-sutra-recovery", validation_alias="LYZR_USER_ID")
    lyzr_api_base_url: str = Field(default="https://agent-prod.studio.lyzr.ai",
                                   validation_alias="LYZR_API_BASE_URL")
    # Keep the conversational voice agent separate from the Recovery Agent above.
    lyzr_voice_api_key: str | None = Field(default=None, validation_alias="LYZR_VOICE_API_KEY")
    lyzr_voice_agent_id: str | None = Field(default=None, validation_alias="LYZR_VOICE_AGENT_ID")
    lyzr_voice_api_base_url: str = Field(default="https://voice-livekit.studio.lyzr.ai/v1",
                                         validation_alias="LYZR_VOICE_API_BASE_URL")
    lyzr_voice_end_signing_secret: str | None = Field(default=None,
        validation_alias="LYZR_VOICE_END_SIGNING_SECRET")

    model_config = SettingsConfigDict(env_prefix="SAKHI_", env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def buyer_order_intake_buyers(self) -> dict[str, str]:
        """Capability tokens mapped to buyer display names; never expose this mapping."""
        import json
        try:
            value = json.loads(self.buyer_order_intake_tokens)
        except (TypeError, json.JSONDecodeError):
            return {}
        if not isinstance(value, dict):
            return {}
        return {str(token): str(name) for token, name in value.items()
                if isinstance(token, str) and token and isinstance(name, str) and name.strip()}


settings = Settings()
