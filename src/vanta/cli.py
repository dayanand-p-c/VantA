"""Environment checks. No SEC requests or database writes."""

import argparse
import os
import re
import sys
from importlib.metadata import version
from pathlib import Path

import psycopg
from dotenv import dotenv_values


def settings(root: Path) -> dict:
    return {
        **dotenv_values(root / ".local" / "database.env", interpolate=False),
        **dotenv_values(root / ".env", interpolate=False),
        **os.environ,
    }


def check_database(url: str) -> None:
    if not url:
        raise ValueError("Start the local database or set VANTA_DATABASE_URL.")
    try:
        with psycopg.connect(url, connect_timeout=5) as conn:
            conn.read_only = True
            database, server = conn.execute(
                "SELECT current_database(), current_setting('server_version')"
            ).fetchone()
    except psycopg.Error as error:
        # Connection errors may contain credentials or connection strings.
        raise ValueError(
            f"PostgreSQL check failed ({type(error).__name__}). Check server and URL."
        ) from None
    print(f"PostgreSQL {server} connected to {database}")


def check_sec(user_agent: str) -> None:
    if (
        not user_agent.isascii()
        or not user_agent.isprintable()
        or not re.fullmatch(r"\S(?:.*\S)? [^\s@]+@[^\s@]+\.[^\s@]+", user_agent)
    ):
        raise ValueError("Set VANTA_SEC_USER_AGENT to a name and contact email in .env.")
    print("SEC contact format checked locally")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vanta")
    commands = parser.add_subparsers(required=True)
    check = commands.add_parser("check", help="Verify the development environment")
    check.add_argument("--database", action="store_true", help="Open a read-only connection")
    check.add_argument("--sec", action="store_true", help="Check SEC contact format offline")
    args = parser.parse_args(argv)
    config = settings(Path.cwd())
    print(f"VantA {version('vanta')} on Python {sys.version.split()[0]}")
    failures = []
    for enabled, verify, key in (
        (args.database, check_database, "VANTA_DATABASE_URL"),
        (args.sec, check_sec, "VANTA_SEC_USER_AGENT"),
    ):
        if enabled:
            try:
                verify(config.get(key) or "")
            except ValueError as error:
                failures.append(str(error))
    for failure in failures:
        print(failure, file=sys.stderr)
    return int(bool(failures))
