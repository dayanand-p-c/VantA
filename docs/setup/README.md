# VantA development setup

[Project overview](../../README.md) · [Architecture](../phase-0.2/architecture.md)

Run all commands from the repository root. The offline checks work without
PostgreSQL or an SEC contact.

## Run the development checks

Use [uv](https://docs.astral.sh/uv/) and Python 3.12.
The first sync creates a private environment in `.venv` and installs the versions in `uv.lock`.

```powershell
uv sync --locked
uv run vanta check
uv run python docs/phase-0.1/check_statements.py
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The [reference sample](../phase-0.1/reference-review.md) is a manual transcription.
The tests compare it with nine expected operating margins and check local configuration.
They work offline after installation.

## Local PostgreSQL on Windows x64

Run the installer once on a new checkout. It downloads the
[EDB Windows archive](https://www.enterprisedb.com/download-postgresql-binaries)
for PostgreSQL 17.12, checks its SHA-256 and extracts the server under `.local`.
It does not register a Windows service.

```powershell
.\scripts\install_postgres.ps1
```

For each development session that needs PostgreSQL, run

```powershell
uv run python scripts/local_db.py start
uv run vanta check --database
```

The first start initializes a cluster on `127.0.0.1:55432`, generates separate passwords
for administration and the application, and creates the `vanta` database and role.
Keep `.local` private. It contains the cluster, credentials and server log.
Use `uv run python scripts/local_db.py status` to inspect it and
`uv run python scripts/local_db.py stop` to shut it down.

To use an existing server, skip both scripts and supply `VANTA_DATABASE_URL` in `.env`.
The check runs a read-only query. The scripts always manage the project-local server.

## SEC contact

On a new checkout, copy `.env.example` to `.env` if no local file exists.
Set `VANTA_SEC_USER_AGENT` to the organization name followed by a space and a monitored
contact email, following the [SEC access guidance](https://www.sec.gov/os/accessing-edgar-data).
Run `uv run vanta check --sec` to check the format locally. No request is sent.
Shell variables override `.env`, which overrides `.local/database.env`.
Keep credentials and personal contact details out of tracked files.

## Run the Phase 1 pilot

Run these commands from the repository root in PowerShell or the VS Code terminal.
Only the commands with `--refresh` query EDGAR. PostgreSQL is optional for this phase.

```powershell
# Validate the local contact before making any requests.
uv run vanta check --sec

# Download Coca-Cola alone and check its three fiscal years.
uv run vanta extract --ticker KO --refresh

# Download all three issuers and verify all 18 amounts.
uv run vanta extract --refresh

# Replay the latest saved response per issuer without contacting the SEC.
uv run vanta extract
```

Use `--ticker KO`, `--ticker PEP` or `--ticker KDP` to limit either mode to one
company. Each download has its own directory under `data/raw/`, containing
`companyfacts.json` and `source.json`. Each successful run writes
`data/reports/all-annual.csv` or the corresponding ticker file, such as
`data/reports/KO-annual.csv`. The receipt paths in the CSV are relative to the
repository root. Both generated directories are excluded from Git.

If the command fails, check its error before using an older report. A missing
snapshot needs an initial download. A checksum mismatch means the local copy
has changed. Preserve it for inspection and run `--refresh` to save a new copy.
For conflicting values, inspect the reported tags and the linked statement.
See the [walkthrough](../blog/phase-1.md) for the selection rules and results.
