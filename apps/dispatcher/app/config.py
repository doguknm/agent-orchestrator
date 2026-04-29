from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://orchestrator:orchestrator@localhost:5432/orchestrator"
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    ollama_cloud_api_key: str = ""
    ollama_cloud_base_url: str = "https://ollama.com/v1"
    chroma_persist_dir: str = "/data/chroma"
    agents_dir: str = "packages/agents"
    scheduler_interval_seconds: float = 2.0
    max_concurrent_jobs: int = 5
    context_summarizer_threshold_kb: int = 15
    max_job_duration_seconds: int = 1800  # hard-stop safety net; raised from 300s now that alert-only warnings are the first line
    job_timeout_warning_seconds: int = 300  # per-role alert threshold fallback; override via AppSetting timeout_warning_seconds_<role>
    tokeninspector_url: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
