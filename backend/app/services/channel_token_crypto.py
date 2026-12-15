
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class ChannelTokenCrypto:

    def _get_fernet(self, channel: str):
        channel = channel.lower()

        if channel == "whatsapp":
            key = settings.WHATSAPP_TOKEN_ENCRYPTION_KEY
        elif channel == "facebook":
            key = settings.FACEBOOK_TOKEN_ENCRYPTION_KEY
        else:
            raise ValueError("Unsupported channel.")

        if not key:
            raise RuntimeError(
                f"{channel.title()} encryption key is not configured."
            )

        try:
            return Fernet(key.encode("utf-8"))
        except (ValueError, TypeError):
            raise RuntimeError(
                f"{channel.title()} encryption key is invalid."
            )

    def encrypt(self, channel: str, token: str) -> str:
        if not token or not token.strip():
            raise ValueError("Access token cannot be empty.")

        fernet = self._get_fernet(channel)

        return fernet.encrypt(
            token.encode("utf-8")
        ).decode("utf-8")

    def decrypt(self, channel: str, encrypted_token: str) -> str:
        if not encrypted_token:
            raise ValueError("Encrypted token cannot be empty.")

        fernet = self._get_fernet(channel)

        try:
            return fernet.decrypt(
                encrypted_token.encode("utf-8")
            ).decode("utf-8")
        except InvalidToken:
            raise ValueError(
                f"{channel.title()} token could not be decrypted."
            )


channel_token_crypto = ChannelTokenCrypto()
