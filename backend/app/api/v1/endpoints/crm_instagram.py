
from html import escape

import httpx
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse
from sqlmodel import Session

from app.database.connection import engine
from app.models.user import User
from app.core.auth_security import decode_access_token

from app.services.meta_oauth import meta_oauth_service
from app.services.instagram_oauth_state import (
    instagram_oauth_state_service,
)
from app.services.meta_instagram_accounts import (
    meta_instagram_accounts_service,
)
from app.services.instagram_connection_service import (
    instagram_connection_service,
)


router = APIRouter()


def result_page(
    title: str,
    message: str,
    status_code: int = 200,
):
    return HTMLResponse(
        content=f"""
        <html>
            <body>
                <h2>{escape(title)}</h2>
                <p>{escape(message)}</p>
            </body>
        </html>
        """,
        status_code=status_code,
    )


def get_company_meta_login_url(company_id: int, state: str) -> str:
    if company_id == 1:
        return meta_oauth_service.get_crm_lite_login_url(state)

    if company_id == 2:
        return meta_oauth_service.get_kiruba_login_url(state)

    raise ValueError("Instagram Meta app is not configured for this company.")


async def exchange_company_meta_code(
    company_id: int,
    code: str,
) -> dict:
    if company_id == 1:
        return await meta_oauth_service.exchange_crm_lite_code(code)

    if company_id == 2:
        return await meta_oauth_service.exchange_kiruba_code(code)

    raise ValueError("Instagram Meta app is not configured for this company.")


# --------------------------------------------------
# 1. Generate authenticated Instagram OAuth login URL
# --------------------------------------------------

@router.post("/login-url")
def crm_instagram_login_url(
    authorization: str | None = Header(default=None),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Not authenticated.",
        )

    payload = decode_access_token(
        authorization[7:].strip()
    )

    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=401,
            detail="Invalid session.",
        )

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable.",
        )

    try:
        with Session(engine) as session:
            user = session.get(User, int(payload["sub"]))

            if not user or not user.is_active:
                raise HTTPException(
                    status_code=401,
                    detail="Invalid user.",
                )

            company_id = user.company_id

            if not company_id:
                raise HTTPException(
                    status_code=403,
                    detail="User is not assigned to a company.",
                )

        state = instagram_oauth_state_service.create_state(
            int(company_id)
        )

        login_url = get_company_meta_login_url(
            int(company_id),
            state,
        )

        return {
            "status": "success",
            "login_url": login_url,
        }

    except HTTPException:
        raise

    except (ValueError, RuntimeError):
        raise HTTPException(
            status_code=500,
            detail="Could not start Instagram authorization.",
        )


# --------------------------------------------------
# 2. Company-aware Meta OAuth callback
# --------------------------------------------------

@router.get("/callback", response_class=HTMLResponse)
async def crm_instagram_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
):
    try:
        company_id = instagram_oauth_state_service.consume_state(
            state or ""
        )

        if not company_id:
            return result_page(
                "Instagram connection failed",
                "Invalid, expired or already-used authorization state.",
                400,
            )

        if error:
            return result_page(
                "Authorization cancelled",
                "Instagram authorization was not completed.",
                400,
            )

        if not code:
            return result_page(
                "Authorization failed",
                "Meta did not return an authorization code.",
                400,
            )

        # Exchange code using the Meta app belonging to this company.
        token_data = await exchange_company_meta_code(
            company_id,
            code,
        )

        access_token = token_data.get("access_token")

        if not access_token:
            return result_page(
                "Connection failed",
                "Meta did not provide an access token.",
                502,
            )

        # Discover Instagram accounts granted by this company's Meta app.
        accounts = (
            await meta_instagram_accounts_service.get_assigned_accounts(
                access_token
            )
        )

        if not accounts:
            return result_page(
                "No Instagram accounts found",
                "No accessible Instagram accounts were returned by Meta.",
                404,
            )

        expires_in = token_data.get("expires_in")

        try:
            expires_in = (
                int(expires_in)
                if expires_in is not None
                else None
            )
        except (ValueError, TypeError):
            expires_in = None

        raw_scopes = token_data.get("scope") or []

        if isinstance(raw_scopes, str):
            scopes = [
                item.strip()
                for item in raw_scopes.replace(",", " ").split()
                if item.strip()
            ]
        elif isinstance(raw_scopes, list):
            scopes = raw_scopes
        else:
            scopes = []

        connected_accounts = []
        skipped_accounts = []

        for account in accounts:
            try:
                connection = (
                    instagram_connection_service.save_connection(
                        company_id=company_id,
                        instagram_account_id=str(
                            account["instagram_account_id"]
                        ),
                        instagram_username=account.get(
                            "instagram_username"
                        ),
                        access_token=access_token,
                        meta_user_id=(
                            str(token_data["user_id"])
                            if token_data.get("user_id")
                            else None
                        ),
                        facebook_page_id=account.get(
                            "facebook_page_id"
                        ),
                        expires_in=expires_in,
                        scopes=scopes,
                    )
                )

                connected_accounts.append(
                    connection.instagram_username
                    or connection.instagram_account_id
                )

            except ValueError:
                skipped_accounts.append(
                    account.get("instagram_username")
                    or account.get("instagram_account_id")
                )

        if not connected_accounts:
            return result_page(
                "No accounts connected",
                "The discovered accounts could not be connected to this company.",
                409,
            )

        account_names = ", ".join(connected_accounts)

        message = (
            f"Successfully connected {len(connected_accounts)} "
            f"Instagram account(s): {account_names}."
        )

        if skipped_accounts:
            message += (
                f" {len(skipped_accounts)} account(s) were skipped "
                "because they are already connected to another company."
            )

        return result_page(
            "CRM Instagram connected",
            message,
        )

    except httpx.HTTPStatusError:
        return result_page(
            "Meta API error",
            "Meta rejected the authorization or account request. "
            "Check permissions and account access.",
            502,
        )

    except httpx.RequestError:
        return result_page(
            "Connection error",
            "Could not communicate with Meta.",
            503,
        )

    except (ValueError, RuntimeError):
        return result_page(
            "Instagram connection failed",
            "The connection could not be completed. Please try again.",
            500,
        )

    except Exception:
        return result_page(
            "Instagram connection failed",
            "An unexpected error occurred. Check server logs.",
            500,
        )
