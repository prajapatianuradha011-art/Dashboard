from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Export Intelligence"
    secret_key: str = "change-me"
    database_url: str = "sqlite:///./export_intelligence.db"
    cors_origins: str = "http://localhost:8000"
    google_cse_api_key: str = ""
    google_cse_engine_id: str = ""
    brave_search_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/integrations/gmail/callback"
    gmail_token_file: str = "./gmail_token.json"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
