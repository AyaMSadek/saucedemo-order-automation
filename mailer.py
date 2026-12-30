"""
mailer.py
=========
Builds the email message and sends it with the PDF attached, over SMTP.
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from config import Settings

EMAIL_BODY = """Hello,

Please find attached the order confirmation PDF that the SauceDemo application
generated at the end of the automated purchase.

The file was downloaded directly from the application by the Playwright
automation and attached here without any modification.

Regards,
SauceDemo order automation (Prefect + Playwright)
"""


def build_message(settings: Settings, pdf_path: Path) -> EmailMessage:
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = settings.email_to
    message["Subject"] = settings.email_subject
    message["Date"] = formatdate(localtime=True)
    sender_domain = settings.email_from.split("@")[-1] or "saucedemo-automation.local"
    message["Message-ID"] = make_msgid(domain=sender_domain)
    message.set_content(EMAIL_BODY)
    message.add_attachment(
        pdf_path.read_bytes(),
        maintype="application",
        subtype="pdf",
        filename=pdf_path.name,
    )
    return message


def send_order_email(settings: Settings, pdf_path: Path) -> str:
    """
    Sends the email and returns the Message-ID.
    If SMTP rejects it or the network drops, the error propagates so the task fails and is retried.
    """
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")
    if pdf_path.stat().st_size == 0:
        raise ValueError(f"PDF file is empty: {pdf_path}")

    message = build_message(settings, pdf_path)

    if settings.smtp_security == "ssl":
        server = smtplib.SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            timeout=60,
            context=ssl.create_default_context(),
        )
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=60)

    with server:
        server.ehlo()
        if settings.smtp_security == "starttls":
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(message)

    return message["Message-ID"] or ""
