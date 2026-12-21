# VantA
Perspective is ad'VantA'ge. Corporate performance and competitive intelligence platform for evidence-driven financial diagnostics, strategic benchmarking and scenario modelling using real-world corporate disclosures.

## Run the development checks

From the project root, use [uv](https://docs.astral.sh/uv/) and Python 3.12.
The first sync creates a private environment in `.venv` and installs the versions in `uv.lock`.

```powershell
uv sync --locked
uv run vanta check
uv run python docs/phase-0.1/check_statements.py
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

The [reference sample](docs/phase-0.1/reference-review.md) is a manual transcription.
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

See the [architecture and development workflow](docs/phase-0.2/architecture.md)
for the first live-data acceptance test.
