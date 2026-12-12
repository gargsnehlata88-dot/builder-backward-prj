"""Read and check config.toml.

All values come from the file. Only the database password may come from the
environment or from a local .env file, so it never sits in a committed file.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib  # type: ignore[no-redef]

# A Google Sheets link looks like
# https://docs.google.com/spreadsheets/d/<ID>/edit#gid=0
_LINK_RE = re.compile(r"/spreadsheets/d/([a-zA-Z0-9_-]+)")
_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{20,}$")


class ConfigError(Exception):
    """Something in config.toml is missing or wrong. The text says what to do."""


def spreadsheet_id(value: str, label: str) -> str:
    """Return the id from a full Sheets link, or accept a bare id."""
    text = (value or "").strip()
    if not text or text.upper().startswith("CHANGE ME"):
        raise ConfigError(
            f"{label} is empty. Open config.toml and paste the full Google Sheets link."
        )
    match = _LINK_RE.search(text)
    if match:
        return match.group(1)
    if _ID_RE.match(text):
        return text
    raise ConfigError(
        f"{label} is not a Google Sheets link or id.\n"
        f"  Got: {text[:60]}\n"
        f"  Paste the whole link from the address bar, starting with https://docs.google.com/spreadsheets/"
    )


@dataclass
class DatabaseConfig:
    host: str = "127.0.0.1"
    port: int = 3306
    database: str = ""
    user: str = ""
    password: str = field(default="", repr=False)
    password_env: str = "BB_DB_PASSWORD"


@dataclass
class Config:
    source_id: str
    source_tab: str
    target_id: str
    tab_prj: str
    tab_nearby: str
    tab_lock: str
    key_file: Path
    token_file: Path | None
    db: DatabaseConfig
    query_output_cell: str = "AB1"
    prg_id_side: str = "first"
    dedupe: bool = True
    dry_run: bool = False
    max_cells: int = 5000
    config_path: Path | None = None


def load_env_file(path: Path, override: bool = False) -> None:
    """Small .env reader: KEY=VALUE lines, # comments. No extra package needed."""
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if override or key not in os.environ:
            os.environ[key] = value


def _section(data: dict, name: str) -> dict:
    value = data.get(name)
    if not isinstance(value, dict):
        raise ConfigError(f"config.toml has no [{name}] section. Copy config.example.toml and fill it in.")
    return value


def _text(section: dict, key: str, label: str, default: str = "") -> str:
    value = section.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise ConfigError(f"{label} must be text in config.toml.")
    return value.strip()


def load_config(path: str | Path, dry_run: bool = False) -> Config:
    """Load config.toml, check the important values, and add CLI overrides."""
    cfg_path = Path(path).expanduser()
    if not cfg_path.is_file():
        raise ConfigError(
            f"cannot find {cfg_path}.\n"
            "  Copy config.example.toml to config.toml in the same folder as run.py, then fill it in."
        )

    # .env next to config.toml, and .env in the current folder.
    load_env_file(cfg_path.parent / ".env")
    load_env_file(Path.cwd() / ".env")

    try:
        data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(
            f"{cfg_path} is not valid TOML: {exc}\n"
            "  Text values need quotes, for example: tab = \"PRJ\""
        ) from exc
    except OSError as exc:
        raise ConfigError(f"cannot read {cfg_path}: {exc}") from exc

    source = _section(data, "source")
    target = _section(data, "target")
    google = data.get("google") or {}
    database = _section(data, "database")
    run = data.get("run") or {}
    if not isinstance(google, dict) or not isinstance(run, dict):
        raise ConfigError("[google] and [run] must be sections in config.toml.")

    db = DatabaseConfig(
        host=_text(database, "host", "database.host", "127.0.0.1"),
        port=int(database.get("port", 3306)),
        database=_text(database, "database", "database.database"),
        user=_text(database, "user", "database.user"),
        password_env=_text(database, "password_env", "database.password_env", "BB_DB_PASSWORD"),
    )
    if not db.database or db.database.upper().startswith("CHANGE ME"):
        raise ConfigError("database.database is empty. Put your MariaDB database name in config.toml.")
    if not db.user or db.user.upper().startswith("CHANGE ME"):
        raise ConfigError("database.user is empty. Put your MariaDB user name in config.toml.")

    password = _text(database, "password", "database.password")
    if not password:
        password = os.environ.get(db.password_env, "")
    if not password:
        raise ConfigError(
            "no database password found.\n"
            f"  Set the environment variable {db.password_env}, or put it in a .env file,\n"
            "  or set database.password in config.toml (it will not be committed)."
        )
    db.password = password

    key_file = Path(os.path.expandvars(_text(google, "service_account_file", "google.service_account_file"))).expanduser()
    token_value = _text(google, "user_token_file", "google.user_token_file")
    token_file = Path(os.path.expandvars(token_value)).expanduser() if token_value else None

    cell = _text(run, "query_output_cell", "run.query_output_cell", "AB1").upper()
    if not re.fullmatch(r"[A-Z]{1,2}[1-9][0-9]*", cell):
        raise ConfigError(f"run.query_output_cell is '{cell}'. Use a cell like AB1.")

    side = _text(run, "prg_id_side", "run.prg_id_side", "first").lower()
    if side not in {"first", "second"}:
        raise ConfigError("run.prg_id_side must be \"first\" or \"second\".")

    return Config(
        source_id=spreadsheet_id(_text(source, "spreadsheet", "source.spreadsheet"), "source.spreadsheet"),
        source_tab=_text(source, "tab", "source.tab", "Critical"),
        target_id=spreadsheet_id(_text(target, "spreadsheet", "target.spreadsheet"), "target.spreadsheet"),
        tab_prj=_text(target, "tab_prj", "target.tab_prj", "PRJ"),
        tab_nearby=_text(target, "tab_nearby", "target.tab_nearby", "Nearby Lock"),
        tab_lock=_text(target, "tab_lock", "target.tab_lock", "PRJ Lock BB"),
        key_file=key_file,
        token_file=token_file,
        db=db,
        query_output_cell=cell,
        prg_id_side=side,
        dedupe=bool(run.get("dedupe", True)),
        dry_run=bool(run.get("dry_run", False)) or dry_run,
        config_path=cfg_path,
    )
