"""
config.py
=========
All settings come from the .env file: login details, email settings and file paths.
No secret value and no path is hard-coded inside the code itself.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Where the project lives on disk. We use it so that relative paths in .env
# resolve from inside the project folder, wherever you run the command from.
PROJECT_ROOT = Path(__file__).resolve().parent

SMTP_SECURITY_OPTIONS = ("starttls", "ssl", "none")


class ConfigError(RuntimeError):
    """A setting is missing or invalid in the .env file."""


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(f"The variable {name} is missing from the .env file, check .env.example")
    return value


# something@something.tld: no spaces, exactly one @, and at least one dot in the domain.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")


def _email(name: str) -> str:
    """Read a required value and check that it looks like an email address."""
    value = _required(name)
    if not EMAIL_PATTERN.match(value):
        raise ConfigError(
            f"The variable {name} does not look like a valid email address: {value!r}"
        )
    return value


def _optional(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _integer(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ConfigError(f"The variable {name} must be a whole number, but its value is {raw!r}") from None


def _boolean(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def _path(name: str, default: str) -> Path:
    raw = os.getenv(name, "").strip() or default
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


@dataclass(frozen=True)
class Settings:
    """All settings in one place; the code takes only the ones it needs."""

    # The application
    base_url: str
    username: str
    password: str

    # Customer details typed into the checkout page
    customer_first_name: str
    customer_last_name: str
    customer_postal_code: str

    # The browser
    headless: bool
    slow_mo_ms: int
    action_timeout_ms: int

    # Files
    pdf_output_dir: Path
    screenshot_dir: Path

    # Email
    smtp_host: str
    smtp_port: int
    smtp_security: str
    smtp_username: str
    smtp_password: str
    email_from: str
    email_to: str
    email_subject: str


@lru_cache(maxsize=1)
def load_settings() -> Settings:
    """
    Reads .env once and returns the same settings on every call.
    If something is missing it raises ConfigError with a clear message instead of failing later.
    """
    load_dotenv(PROJECT_ROOT / ".env")

    security = (_optional("SMTP_SECURITY", "starttls") or "starttls").lower()
    if security not in SMTP_SECURITY_OPTIONS:
        raise ConfigError(
            f"SMTP_SECURITY must be one of {SMTP_SECURITY_OPTIONS}, but its value is {security!r}"
        )

    settings = Settings(
        base_url=_optional("SAUCEDEMO_BASE_URL", "https://www.saucedemo.com/"),
        username=_required("SAUCEDEMO_USERNAME"),
        password=_required("SAUCEDEMO_PASSWORD"),
        customer_first_name=_required("CUSTOMER_FIRST_NAME"),
        customer_last_name=_required("CUSTOMER_LAST_NAME"),
        customer_postal_code=_required("CUSTOMER_POSTAL_CODE"),
        headless=_boolean("HEADLESS", True),
        slow_mo_ms=_integer("SLOW_MO_MS", 0),
        action_timeout_ms=_integer("ACTION_TIMEOUT_MS", 20000),
        pdf_output_dir=_path("PDF_OUTPUT_DIR", "output/order_pdfs"),
        screenshot_dir=_path("SCREENSHOT_DIR", "output/screenshots"),
        smtp_host=_required("SMTP_HOST"),
        smtp_port=_integer("SMTP_PORT", 587),
        smtp_security=security,
        smtp_username=_optional("SMTP_USERNAME"),
        smtp_password=_optional("SMTP_PASSWORD"),
        email_from=_email("EMAIL_FROM"),
        email_to=_email("EMAIL_TO"),
        email_subject=_optional(
            "EMAIL_SUBJECT", "SauceDemo order confirmation - automated test run"
        ),
    )
    return settings
