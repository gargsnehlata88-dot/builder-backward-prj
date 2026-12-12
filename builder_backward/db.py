"""MariaDB access for step 2.

The tool only runs the one query it reads from the "Nearby Lock" tab. It never
writes to the database, and it never logs the query result.
"""

from __future__ import annotations

from typing import Any

import pymysql

from .config import DatabaseConfig

CONNECT_TIMEOUT = 15
READ_TIMEOUT = 300  # a big query may need minutes


class DatabaseError(Exception):
    """The database step failed. The text says what to do."""


def run_query(cfg: DatabaseConfig, sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Run one SELECT query. Returns (column names, rows)."""
    statement = (sql or "").strip().rstrip(";").strip()
    if not statement:
        raise DatabaseError(
            "the query cell D1 on the 'Nearby Lock' tab is empty.\n"
            "  Put your SQL query there, then run the tool again."
        )

    try:
        connection = pymysql.connect(
            host=cfg.host,
            port=int(cfg.port),
            user=cfg.user,
            password=cfg.password,
            database=cfg.database,
            charset="utf8mb4",
            connect_timeout=CONNECT_TIMEOUT,
            read_timeout=READ_TIMEOUT,
            autocommit=True,
        )
    except pymysql.err.MySQLError as exc:
        code = exc.args[0] if exc.args else None
        if code == 1045:
            raise DatabaseError(
                f"MariaDB refused the login for user '{cfg.user}'.\n"
                "  Check database.user and the password (environment variable "
                f"{cfg.password_env})."
            ) from exc
        if code == 1049:
            raise DatabaseError(
                f"MariaDB has no database named '{cfg.database}'.\n"
                "  Check database.database in config.toml."
            ) from exc
        raise DatabaseError(
            f"cannot connect to MariaDB at {cfg.host}:{cfg.port}.\n"
            f"  Is the server running and reachable from this computer?\n  Detail: {exc}"
        ) from exc
    except OSError as exc:
        raise DatabaseError(
            f"cannot reach MariaDB at {cfg.host}:{cfg.port}.\n"
            "  Check database.host and database.port in config.toml.\n"
            f"  Detail: {exc}"
        ) from exc

    try:
        with connection:
            with connection.cursor() as cursor:
                cursor.execute(statement)
                rows = list(cursor.fetchall() or [])
                columns = [item[0] for item in (cursor.description or [])]
    except pymysql.err.MySQLError as exc:
        raise DatabaseError(
            "MariaDB did not accept the query.\n"
            "  Fix the SQL in cell D1 on the 'Nearby Lock' tab.\n"
            f"  Detail: {exc}"
        ) from exc
    finally:
        try:
            connection.close()
        except Exception:  # noqa: BLE001
            pass

    return columns, rows


def to_text(value: Any) -> str:
    """Turn one database value into text for the sheet."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", "replace")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)
