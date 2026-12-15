
import secrets
from urllib.parse import urlencode

import httpx

from app.core.config import settings


class MetaOAuthService:

    # Existing CRM Lite configuration
    CRM_LITE_CONFIG_ID = "29774131448850846"

    CRM_LITE_REDIRECT_URI = (
        "https://bunch-girdle-passport.ngrok-free.dev"
        "/api/v1/crm/instagram/callback"
    )

    # Store state with its corresponding OAuth application.
    pending_states = {}

    def generate_state(self, flow: str = "legacy") -> str:
        state = secrets.token_urlsafe(32)
        self.pending_states[state] = flow
        return state

    def consume_state(self, state: str) -> str | None:
        if not state:
            return None

        return self.pending_states.pop(state, None)

    def validate_state(self, state: str) -> bool:
        return self.consume_state(state) == "legacy"

    def _build_login_url(
        self,
        state: str,
        app_id: str,
        config_id: str,
        redirect_uri: str,
    ) -> str:

        if not app_id:
            raise ValueError("Meta App ID is missing")

        if not config_id:
            raise ValueError("Meta configuration ID is missing")

        if not redirect_uri:
            raise ValueError("Meta redirect URI is missing")

        params = {
            "client_id": app_id,
            "config_id": config_id,
            "display": "popup",
            "override_default_response_type": "true",
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
            "prompt": "login",
        }

        return (
            "https://www.facebook.com/dialog/oauth?"
            + urlencode(params)
        )

    # Existing SocialFlow login
    def get_login_url(self, state: str) -> str:
        return self._build_login_url(
            state=state,
            app_id=settings.META_APP_ID,
            config_id=settings.META_CONFIG_ID,
            redirect_uri=settings.META_REDIRECT_URI,
        )

    # Existing CRM Lite login
    def get_crm_lite_login_url(self, state: str) -> str:
        return self._build_login_url(
            state=state,
            app_id=settings.META_APP_ID,
            config_id=self.CRM_LITE_CONFIG_ID,
            redirect_uri=self.CRM_LITE_REDIRECT_URI,
        )

    # New Kiruba Unified Login
    def get_kiruba_login_url(self, state: str) -> str:
        return self._build_login_url(
            state=state,
            app_id=settings.KIRUBA_META_APP_ID,
            config_id=settings.KIRUBA_META_CONFIG_ID,
            redirect_uri=settings.KIRUBA_META_REDIRECT_URI,
        )

    async def _exchange_code(
        self,
        code: str,
        app_id: str,
        app_secret: str,
        redirect_uri: str,
    ) -> dict:

        if not app_id:
            raise ValueError("Meta App ID is missing")

        if not app_secret:
            raise ValueError("Meta App Secret is missing")

        if not settings.META_GRAPH_API_VERSION:
            raise ValueError("Meta Graph API version is missing")

        url = (
            f"https://graph.facebook.com/"
            f"{settings.META_GRAPH_API_VERSION}/oauth/access_token"
        )

        params = {
            "client_id": app_id,
            "client_secret": app_secret,
            "redirect_uri": redirect_uri,
            "code": code,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

        if "access_token" not in data:
            raise ValueError("Meta did not return an access token")

        return data

    # Existing SocialFlow exchange
    async def exchange_code(self, code: str) -> dict:
        return await self._exchange_code(
            code=code,
            app_id=settings.META_APP_ID,
            app_secret=settings.META_APP_SECRET,
            redirect_uri=settings.META_REDIRECT_URI,
        )

    # Existing CRM Lite exchange
    async def exchange_crm_lite_code(self, code: str) -> dict:
        return await self._exchange_code(
            code=code,
            app_id=settings.META_APP_ID,
            app_secret=settings.META_APP_SECRET,
            redirect_uri=self.CRM_LITE_REDIRECT_URI,
        )

    # New Kiruba exchange
    async def exchange_kiruba_code(self, code: str) -> dict:
        return await self._exchange_code(
            code=code,
            app_id=settings.KIRUBA_META_APP_ID,
            app_secret=settings.KIRUBA_META_APP_SECRET,
            redirect_uri=settings.KIRUBA_META_REDIRECT_URI,
        )


meta_oauth_service = MetaOAuthService()
