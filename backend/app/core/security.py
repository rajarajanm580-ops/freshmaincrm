
import hashlib
import hmac

from app.core.config import settings


def verify_meta_signature(
    payload: bytes,
    signature: str | None
) -> bool:

    if not signature:
        return False

    app_secrets = [
        settings.META_APP_SECRET,
        settings.KIRUBA_META_APP_SECRET,
    ]

    for app_secret in app_secrets:
        if not app_secret:
            continue

        expected_signature = "sha256=" + hmac.new(
            app_secret.encode("utf-8"),
            payload,
            hashlib.sha256
        ).hexdigest()

        if hmac.compare_digest(expected_signature, signature):
            return True

    return False
