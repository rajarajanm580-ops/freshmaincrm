from fastapi.middleware.cors import CORSMiddleware
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # Application
    APP_NAME: str = "SocialFlow Automation"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Messaging Safety
    PRIVATE_REPLY_ENABLED: bool = False
    PUBLIC_COMMENT_REPLY_ENABLED: bool = False

    # Database
    DATABASE_URL: str = ""

    # Existing Rajan / CRM Admin Meta Application
    META_APP_ID: str = ""
    META_APP_SECRET: str = ""
    META_CONFIG_ID: str = ""
    META_REDIRECT_URI: str = ""
    META_GRAPH_API_VERSION: str = "v27.0"

    # New Kiruba Meta Application
    KIRUBA_META_APP_ID: str = "961041126943267"
    KIRUBA_META_APP_SECRET: str = ""
    KIRUBA_META_ACCESS_TOKEN: str = ""
    KIRUBA_META_CONFIG_ID: str = "1465296059105758"
    KIRUBA_META_REDIRECT_URI: str = (
        "https://bunch-girdle-passport.ngrok-free.dev"
        "/api/v1/instagram/callback"
    )

    # Meta Webhook Configuration
    META_VERIFY_TOKEN: str = ""
    KIRUBA_META_VERIFY_TOKEN: str = ""

    # Existing Instagram Account
    INSTAGRAM_ACCESS_TOKEN: str = ""
    INSTAGRAM_ACCOUNT_ID: str = ""
    INSTAGRAM_TOKEN_ENCRYPTION_KEY: str = ""

    # Kiruba Instagram Account
    KIRUBA_INSTAGRAM_ACCOUNT_ID: str = ""

    # Groq AI Configuration
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Authentication / JWT
    CRM_LITE_SERVICE_SECRET: str = ""
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # WhatsApp
WHATSAPP_TOKEN_ENCRYPTION_KEY: str = ""
WHATSAPP_VERIFY_TOKEN: str = ""
WHATSAPP_APP_SECRET: str = ""
WHATSAPP_GRAPH_API_VERSION: str = "v27.0"

# Facebook Messenger
FACEBOOK_TOKEN_ENCRYPTION_KEY: str = ""
FACEBOOK_VERIFY_TOKEN: str = ""
FACEBOOK_APP_SECRET: str = ""
FACEBOOK_GRAPH_API_VERSION: str = "v27.0"
settings = Settings()
