import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")


class Settings:
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))
    model_primary: str = os.getenv("MODEL_PRIMARY", "openai/gpt-oss-120b")
    model_rewrite: str = os.getenv("MODEL_REWRITE", "llama-3.3-70b-versatile")


settings = Settings()
