from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://orchestrator:orchestrator@localhost:5432/orchestrator"
    anthropic_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    chroma_persist_dir: str = "/data/chroma"
    agents_dir: str = "../../packages/agents"
    scheduler_interval_seconds: float = 2.0
    max_concurrent_jobs: int = 5

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
