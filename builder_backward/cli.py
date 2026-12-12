"""Command line entry point.

    python -m builder_backward --config config.toml
    python -m builder_backward --dry-run --verbose
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .auth import AuthError, build_sheets_service, service_account_email
from .config import ConfigError, load_config
from .db import DatabaseError
from .sheets import SheetError
from .steps import Pipeline, StepError

log = logging.getLogger("builder_backward")

PROBLEMS = (ConfigError, AuthError, SheetError, DatabaseError, StepError)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="builder-backward",
        description="Run the 6 Builder Backward steps on your two Google Sheets.",
    )
    parser.add_argument(
        "--config",
        default="config.toml",
        help="path to config.toml (default: config.toml in this folder)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="read only: show what would change, write nothing",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="show more detail about every API call",
    )
    parser.add_argument("--version", action="version", version=f"builder-backward {__version__}")
    return parser


def setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(message)s",
        stream=sys.stdout,
        force=True,
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(args.verbose)

    try:
        cfg = load_config(args.config, dry_run=args.dry_run)
        log.info("Using config: %s", Path(cfg.config_path or args.config))
        email = service_account_email(cfg.key_file)
        if email:
            log.info("Google account used by the tool: %s", email)
        service = build_sheets_service(cfg.key_file, cfg.token_file)
        Pipeline(cfg, service, account_email=email, verbose=args.verbose).run()
    except PROBLEMS as exc:
        log.error("")
        log.error("PROBLEM: %s", exc)
        if args.verbose:
            log.debug("detail:", exc_info=True)
        return 1
    except KeyboardInterrupt:
        log.error("Stopped by the user. Nothing else was done.")
        return 130
    except Exception as exc:  # noqa: BLE001 - last resort, keep it readable
        log.error("")
        log.error(
            "PROBLEM: something unexpected went wrong: %s: %s",
            type(exc).__name__, exc,
        )
        log.error("Run again with --verbose to see where it stopped.")
        if args.verbose:
            log.debug("detail:", exc_info=True)
        return 1
    return 0
