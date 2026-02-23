from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Auto Shopping Agent API"
    environment: str = "dev"
    database_url: str = "sqlite:///./auto_shopping.db"

    llm_api_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_sender: str = "noreply@autoshopping.local"

    jwt_secret: str = "dev-secret"
    jwt_algorithm: str = "HS256"
    jwt_exp_minutes: int = 60 * 24 * 7

    ncf_model_path: str = "./artifacts/ncf_model.pt"
    ncf_epochs: int = 8
    ncf_batch_size: int = 256
    ncf_negative_ratio: int = 2

    scheduler_enabled: bool = True
    recommendation_refresh_interval_minutes: int = 30
    email_flush_interval_minutes: int = 2
    ncf_train_interval_minutes: int = 180

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
