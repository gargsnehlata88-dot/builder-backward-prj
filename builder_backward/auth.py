"""Google login for Sheets.

Default path: a service account key file (JSON).
Fallback: a user OAuth token file (authorized_user JSON) if it exists.

The key file contents are never printed and never logged. Only the service
account email is shown, because the user must share the workbooks with it.
"""

from __future__ import annotations

import json
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class AuthError(Exception):
    """The login could not be made. The text says what to do."""


def _read_json(path: Path, label: str) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AuthError(
            f"cannot find the {label} at {path}.\n"
            "  Check the path in config.toml and put the file there."
        ) from exc
    except OSError as exc:
        raise AuthError(f"cannot read the {label} at {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise AuthError(
            f"the {label} at {path} is not valid JSON.\n"
            "  Download the key file again from Google Cloud and replace it."
        ) from exc


def service_account_email(key_file: Path) -> str:
    """Return client_email from the key file, or '' if it cannot be read."""
    try:
        data = _read_json(key_file, "service account key file")
    except AuthError:
        return ""
    return str(data.get("client_email", ""))


def credentials_from_service_account(key_file: Path):
    from google.oauth2 import service_account

    data = _read_json(key_file, "service account key file")
    if data.get("type") != "service_account" or "client_email" not in data:
        raise AuthError(
            f"{key_file} is not a service account key file.\n"
            "  It must be the JSON file you download for a service account, not an OAuth client file."
        )
    try:
        return service_account.Credentials.from_service_account_file(str(key_file), scopes=SCOPES)
    except Exception as exc:  # noqa: BLE001 - google-auth raises many types
        raise AuthError(
            f"Google did not accept the service account key at {key_file}.\n"
            "  Create a new key for the service account and replace the file."
        ) from exc


def credentials_from_token(token_file: Path):
    from google.oauth2.credentials import Credentials

    data = _read_json(token_file, "user token file")
    try:
        return Credentials.from_authorized_user_info(data, scopes=SCOPES)
    except Exception as exc:  # noqa: BLE001
        raise AuthError(
            f"the user token file at {token_file} is not usable: {exc}\n"
            "  Remove google.user_token_file from config.toml to use the service account instead."
        ) from exc


def build_credentials(key_file: Path, token_file: Path | None = None):
    """Service account first; user token only when it exists and no key is set."""
    has_key = bool(key_file and str(key_file) and key_file.is_file())
    has_token = bool(token_file and token_file.is_file())

    if has_key:
        return credentials_from_service_account(key_file)
    if has_token:
        return credentials_from_token(token_file)
    raise AuthError(
        f"cannot find the service account key file at {key_file}.\n"
        "  Put the JSON key there, or change google.service_account_file in config.toml.\n"
        "  See README.md, section 'Make the service account'."
    )


def build_sheets_service(key_file: Path, token_file: Path | None = None):
    from googleapiclient.discovery import build

    creds = build_credentials(key_file, token_file)
    return build("sheets", "v4", credentials=creds, cache_discovery=False)
