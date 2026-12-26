"""Check setup, replay the SEC pilot or discover two companies on demand."""

import argparse
import os
import re
import sys
from importlib.metadata import version
from pathlib import Path

import httpx
import psycopg
from dotenv import dotenv_values

from vanta import annual, onboarding, sec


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


def sec_client() -> httpx.Client:
    # Validate the private contact only for online commands.
    agent = settings(Path.cwd()).get("VANTA_SEC_USER_AGENT") or ""
    check_sec(agent)
    return httpx.Client(headers={"User-Agent": agent}, timeout=45)


def extract(ticker: str | None, refresh: bool) -> None:
    # Make network access opt-in. Offline runs need no credentials or database.
    tickers = [ticker] if ticker else list(annual.FILINGS)
    root = Path("data/raw")
    folders = {}
    if refresh:
        with sec_client() as client:
            for symbol in tickers:
                folders[symbol] = sec.capture(client, root, annual.FILINGS[symbol].cik)
    else:
        # Use the latest completed snapshot for each issuer on this machine.
        for symbol in tickers:
            latest = sec.latest(root, annual.FILINGS[symbol].cik)
            if not latest:
                raise ValueError(f"No saved SEC data for {symbol}. Run with --refresh first.")
            folders[symbol] = latest

    # Follow the same path for new and saved downloads. Read the benchmark last.
    rows = []
    for symbol, folder in folders.items():
        data = sec.replay(folder, annual.FILINGS[symbol].cik)
        rows.extend(annual.extract(symbol, data))
    reference = Path("docs/phase-0.1/annual_statements_usd_millions.csv")
    print(f"Compare with {reference}")
    annual.verify(rows, reference)
    annual.report(rows, folders, Path("data/reports") / f"{ticker or 'all'}-annual.csv")


def main(argv: list[str] | None = None) -> int:
    # Keep setup checks separate from actual data retrieval.
    parser = argparse.ArgumentParser(prog="vanta")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="Verify the development environment")
    check.add_argument("--database", action="store_true", help="Open a read-only connection")
    check.add_argument("--sec", action="store_true", help="Check SEC contact format offline")
    annual_cmd = commands.add_parser("extract", help="Verify FY2023-25 from saved SEC snapshots")
    annual_cmd.add_argument("--ticker", choices=annual.FILINGS, help="Limit to one issuer")
    annual_cmd.add_argument("--refresh", action="store_true", help="Download new SEC snapshots")

    # Keep the open-ended online search separate from the fixed offline pilot.
    compare = commands.add_parser("compare", help="Look up two companies on SEC EDGAR (online)")
    compare.add_argument("left", help="First company name or ticker")
    compare.add_argument("right", help="Second company name or ticker")
    compare.add_argument("--year", type=int, help="Fiscal year, default is each latest 10-K")
    compare.add_argument("--refresh", action="store_true", help="Download fresh Company Facts")
    args = parser.parse_args(argv)
    if args.command in {"extract", "compare"}:
        # Keep HTTP headers, including the private contact, out of error output.
        try:
            if args.command == "compare":
                if args.year is not None and not 1000 <= args.year <= 9999:
                    raise ValueError("Use a four-digit fiscal year.")
                with sec_client() as client:
                    onboarding.compare(client, args.left, args.right, args.year, args.refresh)
            else:
                extract(args.ticker, args.refresh)
        except httpx.HTTPStatusError as error:
            print(f"SEC returned HTTP {error.response.status_code}.", file=sys.stderr)
            return 1
        except httpx.HTTPError as error:
            print(f"SEC request failed ({type(error).__name__}).", file=sys.stderr)
            return 1
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"Extraction failed: {error}", file=sys.stderr)
            return 1
        return 0

    # Run all requested environment checks and report each failure.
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
