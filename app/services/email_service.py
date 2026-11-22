import logging
import smtplib
from email.message import EmailMessage

import boto3

from app.core.config import AWS_REGION, EMAIL_PROVIDER, FRONTEND_URL, SES_FROM_EMAIL

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    pass


class EmailService:
    async def send_invitation(self, email: str, raw_token: str) -> None:
        url = f"{FRONTEND_URL}/accept-invitation?token={raw_token}"
        subject = "You have been invited"
        body = f"You have been invited to join an organization.\n\nAccept invitation: {url}\n"

        if EMAIL_PROVIDER == "console":
            logger.info("Invitation email accepted for delivery (provider=console)")
            return
        if EMAIL_PROVIDER == "ses":
            await self._send_ses(email, subject, body)
            return
        if EMAIL_PROVIDER == "smtp":
            await self._send_smtp(email, subject, body)
            return
        raise EmailDeliveryError("Email delivery is not configured")

    async def send_verification(self, email: str) -> None:
        if EMAIL_PROVIDER == "console":
            logger.info("Verification email requested (provider=console)")
            return
        if EMAIL_PROVIDER == "ses" and SES_FROM_EMAIL:
            await self._send_ses(email, "Verify your email", "Please verify your email address.")
        elif EMAIL_PROVIDER == "smtp":
            await self._send_smtp(email, "Verify your email", "Please verify your email address.")

    async def _send_ses(self, email: str, subject: str, body: str) -> None:
        if not SES_FROM_EMAIL:
            raise EmailDeliveryError("SES_FROM_EMAIL is not configured")
        try:
            boto3.client("ses", region_name=AWS_REGION).send_email(
                Source=SES_FROM_EMAIL,
                Destination={"ToAddresses": [email]},
                Message={
                    "Subject": {"Data": subject},
                    "Body": {"Text": {"Data": body}},
                },
            )
        except Exception as exc:
            logger.error("Invitation email delivery failed")
            raise EmailDeliveryError("Email delivery failed") from exc

    async def _send_smtp(self, email: str, subject: str, body: str) -> None:
        import os

        host = os.getenv("SMTP_HOST", "")
        port = int(os.getenv("SMTP_PORT", "587"))
        username = os.getenv("SMTP_USERNAME", "")
        password = os.getenv("SMTP_PASSWORD", "")
        from_email = os.getenv("SMTP_FROM_EMAIL", "")
        if not host or not from_email:
            raise EmailDeliveryError("SMTP is not configured")

        message = EmailMessage()
        message["From"] = from_email
        message["To"] = email
        message["Subject"] = subject
        message.set_content(body)

        try:
            with smtplib.SMTP(host, port, timeout=10) as client:
                client.starttls()
                if username:
                    client.login(username, password)
                client.send_message(message)
        except Exception as exc:
            logger.error("Invitation email delivery failed")
            raise EmailDeliveryError("Email delivery failed") from exc
