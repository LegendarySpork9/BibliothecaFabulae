# Load libraries
import asyncio
import json
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

import httpx
import msal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.encryption import decrypt
from backend.models.settings import Settings

logger = logging.getLogger(__name__)

GRAPH_SEND_URL = "https://graph.microsoft.com/v1.0/users/{sender}/sendMail"
GRAPH_SCOPES = ["https://graph.microsoft.com/.default"]


def _get_vault_smtp_secrets() -> dict | None:
    from backend.core.vault import get_vault_secrets
    return get_vault_secrets("bibliotheca-fabulae/smtp")


def _decrypt_smtp_password(settings_row) -> str | None:
    vault = _get_vault_smtp_secrets()

    if vault and vault.get("password"):
        return vault["password"]

    if settings_row.smtp_password_encrypted:
        return decrypt(
            settings_row.smtp_password_encrypted,
            settings.ENCRYPTION_KEY,
            settings.ENCRYPTION_KEY_PREVIOUS or None,
        )

    return None


def _decrypt_graph_client_secret(settings_row) -> str | None:
    vault = _get_vault_smtp_secrets()

    if vault and vault.get("graph_client_secret"):
        return vault["graph_client_secret"]

    if settings_row.graph_client_secret_encrypted:
        return decrypt(
            settings_row.graph_client_secret_encrypted,
            settings.ENCRYPTION_KEY,
            settings.ENCRYPTION_KEY_PREVIOUS or None,
        )

    return None


# Sends an email, preferring Graph API over SMTP when configured
async def send_email(
    db: AsyncSession,
    subject: str,
    body: str,
    html_body: str | None = None,
) -> bool:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None:
        logger.warning("Cannot send email: settings not configured", extra={"event_type": "email"})
        return False

    has_graph_secret = settings_row.graph_client_secret_encrypted or (_get_vault_smtp_secrets() or {}).get("graph_client_secret")

    if settings_row.graph_tenant_id and settings_row.graph_client_id and has_graph_secret:
        return await _send_via_graph(db, settings_row, subject, body, html_body)

    if settings_row.smtp_host:
        return await _send_via_smtp(db, settings_row, subject, body, html_body)

    logger.warning("Cannot send email: neither Graph API nor SMTP configured", extra={"event_type": "email"})
    return False


# Sends an email using the Microsoft Graph API with OAuth2 client credentials
async def _send_via_graph(
    db: AsyncSession,
    settings_row: Settings,
    subject: str,
    body: str,
    html_body: str | None,
) -> bool:
    logger.info("Sending email via Graph API: %s", subject, extra={"event_type": "email"})

    try:
        client_secret = _decrypt_graph_client_secret(settings_row)

        if not client_secret:
            logger.warning("Graph API email failed: no client secret available", extra={"event_type": "email"})
            return False

        token = await asyncio.to_thread(
            _acquire_graph_token,
            settings_row.graph_tenant_id,
            settings_row.graph_client_id,
            client_secret,
        )

        if token is None:
            logger.error("Graph API email failed: token acquisition failed", extra={"event_type": "email"})
            return False

        sender = settings_row.graph_sender_address or settings_row.smtp_from_address

        if not sender:
            logger.error("Graph API email failed: no sender address configured", extra={"event_type": "email"})
            return False

        content = html_body or body
        content_type = "HTML" if html_body else "Text"

        payload = {
            "message": {
                "subject": subject,
                "body": {
                    "contentType": content_type,
                    "content": content,
                },
                "toRecipients": [
                    {
                        "emailAddress": {
                            "address": settings_row.smtp_to_address,
                        }
                    }
                ],
            },
            "saveToSentItems": False,
        }

        url = GRAPH_SEND_URL.format(sender=sender)

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

        if resp.status_code == 202:
            logger.info("Email sent via Graph API: %s", subject, extra={"event_type": "email"})
            return True

        logger.error("Graph API email failed (HTTP %d): %s", resp.status_code, subject, extra={"event_type": "email"})
        return False

    except Exception:
        logger.error("Graph API email failed: %s", subject, extra={"event_type": "email"})
        return False


# Acquires an OAuth2 access token using MSAL client credentials flow
def _acquire_graph_token(tenant_id: str, client_id: str, client_secret: str) -> str | None:
    authority = f"https://login.microsoftonline.com/{tenant_id}"

    app = msal.ConfidentialClientApplication(
        client_id,
        authority=authority,
        client_credential=client_secret,
    )

    result = app.acquire_token_for_client(scopes=GRAPH_SCOPES)

    if "access_token" in result:
        logger.debug("Graph API token acquired")
        return result["access_token"]

    logger.error(
        "Graph API token acquisition failed",
        extra={"event_type": "email", "details": json.dumps({"error": result.get("error", "unknown"), "description": result.get("error_description", "no description")})},
    )
    return None


# Sends an email using SMTP with basic authentication
async def _send_via_smtp(
    db: AsyncSession,
    settings_row: Settings,
    subject: str,
    body: str,
    html_body: str | None,
) -> bool:
    logger.info("Sending email via SMTP: %s", subject, extra={"event_type": "email"})

    try:
        smtp_password = _decrypt_smtp_password(settings_row)

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = formataddr(("Bibliotheca Fabulae", settings_row.smtp_from_address))
        msg["To"] = settings_row.smtp_to_address

        msg.attach(MIMEText(body, "plain"))

        if html_body:
            msg.attach(MIMEText(html_body, "html"))

        if settings_row.smtp_use_tls:
            server = smtplib.SMTP(settings_row.smtp_host, settings_row.smtp_port, timeout=10)
            server.starttls()
        else:
            server = smtplib.SMTP(settings_row.smtp_host, settings_row.smtp_port, timeout=10)

        if settings_row.smtp_username and smtp_password:
            server.login(settings_row.smtp_username, smtp_password)

        server.sendmail(
            settings_row.smtp_from_address,
            settings_row.smtp_to_address,
            msg.as_string(),
        )
        server.quit()

        logger.info("Email sent via SMTP: %s", subject, extra={"event_type": "email"})
        return True

    except Exception:
        logger.error("SMTP email failed: %s", subject, extra={"event_type": "email"})
        return False


# Tests the Graph API connection by acquiring a token
async def test_graph_connection(db: AsyncSession) -> dict:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None or not settings_row.graph_tenant_id or not settings_row.graph_client_id:
        return {"success": False, "message": "Graph API not configured"}

    logger.info("Testing Graph API connection", extra={"event_type": "email", "details": json.dumps({"tenant_id": settings_row.graph_tenant_id})})

    try:
        client_secret = _decrypt_graph_client_secret(settings_row)

        if not client_secret:
            return {"success": False, "message": "Graph API client secret not available"}

        token = await asyncio.to_thread(
            _acquire_graph_token,
            settings_row.graph_tenant_id,
            settings_row.graph_client_id,
            client_secret,
        )

        if token is None:
            return {"success": False, "message": "Token acquisition failed — check tenant ID, client ID and secret"}

        logger.info("Graph API connection test successful", extra={"event_type": "email"})
        return {"success": True, "message": "Token acquired successfully"}

    except Exception as e:
        logger.exception("Graph API connection test failed", extra={"event_type": "email"})
        return {"success": False, "message": str(e)}


# Tests an SMTP connection using the provided credentials
def test_smtp_with_values(
    host: str,
    port: int,
    username: str,
    password: str,
    use_tls: bool,
) -> dict:
    try:
        if use_tls:
            server = smtplib.SMTP(host, port, timeout=10)
            server.starttls()

        else:
            server = smtplib.SMTP(host, port, timeout=10)

        if username and password:
            server.login(username, password)

        server.quit()

        logger.info("SMTP connection test successful", extra={"event_type": "email"})
        return {"success": True, "message": "Connection successful"}

    except smtplib.SMTPAuthenticationError:
        return {"success": False, "message": "Authentication failed"}

    except smtplib.SMTPConnectError:
        return {"success": False, "message": "Connection refused"}

    except TimeoutError:
        return {"success": False, "message": "Connection timed out"}

    except Exception as e:
        logger.exception("SMTP connection test failed", extra={"event_type": "email"})
        return {"success": False, "message": str(e)}


# Tests the SMTP connection using the saved database configuration
async def test_smtp_connection(db: AsyncSession) -> dict:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None or not settings_row.smtp_host:
        return {"success": False, "message": "SMTP not configured"}

    logger.info("Testing SMTP connection", extra={"event_type": "email", "details": json.dumps({"host": settings_row.smtp_host, "port": settings_row.smtp_port})})

    try:
        smtp_password = _decrypt_smtp_password(settings_row)

        if settings_row.smtp_use_tls:
            server = smtplib.SMTP(settings_row.smtp_host, settings_row.smtp_port, timeout=10)
            server.starttls()
            
        else:
            server = smtplib.SMTP(settings_row.smtp_host, settings_row.smtp_port, timeout=10)

        if settings_row.smtp_username and smtp_password:
            server.login(settings_row.smtp_username, smtp_password)

        server.quit()

        logger.info("SMTP connection test successful", extra={"event_type": "email"})
        return {"success": True, "message": "Connection successful"}

    except smtplib.SMTPAuthenticationError:
        logger.warning("SMTP authentication failed", extra={"event_type": "email"})
        return {"success": False, "message": "Authentication failed"}

    except smtplib.SMTPConnectError:
        logger.warning("SMTP connection refused", extra={"event_type": "email"})
        return {"success": False, "message": "Connection refused"}

    except TimeoutError:
        logger.warning("SMTP connection timed out", extra={"event_type": "email"})
        return {"success": False, "message": "Connection timed out"}

    except Exception as e:
        logger.exception("SMTP connection test failed", extra={"event_type": "email"})
        return {"success": False, "message": str(e)}
