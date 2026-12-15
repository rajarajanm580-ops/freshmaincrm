
import html
import httpx

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from app.services.instagram import instagram_service
from app.services.meta_oauth import meta_oauth_service
from app.services.token_store import token_store


router = APIRouter()


def result_page(title: str, message: str, status_code: int = 200):
    return HTMLResponse(
        content=f"""
        <html>
        <body>
            <h2>{html.escape(title)}</h2>
            <p>{html.escape(message)}</p>
        </body>
        </html>
        """,
        status_code=status_code,
    )


# --------------------------------------------------
# 1. Instagram Integration Status
# --------------------------------------------------

@router.get("/status")
def instagram_status():

    configured = token_store.is_configured()

    return {
        "service": "Instagram",
        "status": (
            "configured"
            if configured
            else "waiting_for_meta_setup"
        ),
        "message": (
            "Instagram credentials are stored"
            if configured
            else "Instagram integration service is ready"
        ),
    }


# --------------------------------------------------
# 2. Get Connected Instagram Accounts
# --------------------------------------------------

@router.get("/accounts")
async def get_instagram_accounts():

    try:
        accounts = (
            await instagram_service
            .get_assigned_instagram_accounts()
        )

        return {
            "service": "Instagram",
            "status": "success",
            "count": len(accounts),
            "accounts": accounts,
        }

    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="Meta rejected the account request. "
                   "Check token validity and permissions.",
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Could not connect to Meta API.",
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )


# --------------------------------------------------
# 3. Check Comment Keywords
# --------------------------------------------------

@router.post("/check-keyword")
def check_keyword(
    comment_text: str,
    keyword: str,
):

    matched = instagram_service.contains_keyword(
        comment_text,
        keyword,
    )

    return {
        "comment": comment_text,
        "keyword": keyword,
        "matched": matched,
    }


# --------------------------------------------------
# 4. Existing SocialFlow Login
# --------------------------------------------------

@router.get("/login")
def instagram_login():

    try:
        state = meta_oauth_service.generate_state("legacy")

        login_url = meta_oauth_service.get_login_url(state)

        return RedirectResponse(
            url=login_url,
            status_code=302,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# --------------------------------------------------
# 5. New Kiruba Unified Login
# --------------------------------------------------

@router.get("/kiruba/login")
def kiruba_instagram_login():

    try:
        state = meta_oauth_service.generate_state("kiruba")

        login_url = meta_oauth_service.get_kiruba_login_url(
            state
        )

        return RedirectResponse(
            url=login_url,
            status_code=302,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# --------------------------------------------------
# 6. Meta OAuth Callback
# --------------------------------------------------

@router.get("/callback", response_class=HTMLResponse)
async def instagram_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
):

    flow = meta_oauth_service.consume_state(state or "")

    if not flow:
        return result_page(
            "Invalid Login",
            "Invalid, expired or already-used login state.",
            400,
        )

    if error:
        return result_page(
            "Authorization Cancelled",
            "Meta authorization was not completed.",
            400,
        )

    if not code:
        return result_page(
            "Authorization Failed",
            "Meta did not return an authorization code.",
            400,
        )

    try:

        if flow == "kiruba":
            token_data = (
                await meta_oauth_service.exchange_kiruba_code(
                    code
                )
            )

            return result_page(
                "Kiruba SocialFlow",
                "Kiruba Meta authorization completed "
                "and an access token was received. "
                "Account discovery and token storage "
                "must be completed separately.",
            )

        if flow == "legacy":
            token_data = (
                await meta_oauth_service.exchange_code(code)
            )

            return result_page(
                "SocialFlow Automation",
                "Existing Meta authorization completed.",
            )

        return result_page(
            "Authorization Failed",
            "Unknown OAuth application flow.",
            400,
        )

    except httpx.HTTPStatusError:
        return result_page(
            "Meta API Error",
            "Meta rejected the authorization code. "
            "Check app credentials, redirect URI and permissions.",
            502,
        )

    except httpx.RequestError:
        return result_page(
            "Connection Error",
            "Could not communicate with Meta.",
            503,
        )

    except ValueError as exc:
        return result_page(
            "Configuration Error",
            str(exc),
            500,
        )

    except Exception:
        return result_page(
            "Authorization Failed",
            "Unexpected error. Check backend logs.",
            500,
        )
