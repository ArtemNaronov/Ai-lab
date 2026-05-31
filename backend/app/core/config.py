from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    # GateLLM (https://gatellm.ru) — OpenAI-compatible; key from dashboard → API keys
    openai_api_key: str = ""
    openai_base_url: str = "https://gatellm.ru/v1"
    openai_model: str = "openai/gpt-4o-mini"
    languagetool_url: str = "https://api.languagetool.org/v2"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
