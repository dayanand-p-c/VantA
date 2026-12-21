"""Manage only the Windows development cluster in this checkout."""

import argparse
import secrets
import subprocess
from pathlib import Path

import psycopg
from psycopg import sql

LOCAL = Path(__file__).resolve().parents[1] / ".local"
BIN = LOCAL / "pgsql" / "bin"
DATA = LOCAL / "pgdata"
LOG = LOCAL / "postgres.log"
HOST = "127.0.0.1"
PORT = 55432


def control(*args: str, check: bool = True) -> int:
    return subprocess.run([BIN / "pg_ctl.exe", "-D", DATA, *args], check=check).returncode


def start() -> None:
    admin = LOCAL / "admin-password"
    if not (DATA / "PG_VERSION").exists():
        if not admin.exists():
            with admin.open("x", encoding="ascii") as password:
                password.write(secrets.token_hex(32))
        subprocess.run(
            [
                BIN / "initdb.exe",
                "-D",
                DATA,
                "-U",
                "postgres",
                "--auth=scram-sha-256",
                "--encoding=UTF8",
                "--locale=C",
                f"--pwfile={admin}",
            ],
            check=True,
        )
    if control("status", "-s", check=False) == 3:
        control("start", "-w", "-l", str(LOG), "-o", f"-h {HOST} -p {PORT}")

    # Bootstrap only the dedicated local server. Never use the application's URL here.
    with psycopg.connect(
        host=HOST,
        port=PORT,
        dbname="postgres",
        user="postgres",
        password=admin.read_text(encoding="ascii"),
        connect_timeout=5,
        autocommit=True,
    ) as conn:
        if not Path(conn.execute("SHOW data_directory").fetchone()[0]).samefile(DATA):
            raise SystemExit("Unexpected PostgreSQL data directory. Check port 55432.")
        config = LOCAL / "database.env"
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'vanta'").fetchone():
            password = secrets.token_hex(32)
            with config.open("x", encoding="ascii") as env:
                env.write(f"VANTA_DATABASE_URL=postgresql://vanta:{password}@{HOST}:{PORT}/vanta\n")
            conn.execute(
                sql.SQL("CREATE ROLE vanta LOGIN PASSWORD {}").format(sql.Literal(password))
            )
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'vanta'").fetchone():
            conn.execute("CREATE DATABASE vanta OWNER vanta")
    print(f"VantA development database running on {HOST}:{PORT}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "status"])
    args = parser.parse_args()
    if not (BIN / "pg_ctl.exe").exists():
        raise SystemExit("Install the Windows PostgreSQL binaries using docs/setup/README.md.")
    if args.action == "start":
        start()
    elif args.action == "stop":
        control("stop", "-m", "fast", "-w")
    else:
        raise SystemExit(control("status", check=False))


if __name__ == "__main__":
    main()
