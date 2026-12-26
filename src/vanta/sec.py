"""Capture SEC Company Facts and replay the same bytes offline."""

import json
import time
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

import httpx


def get(client: httpx.Client, url: str) -> bytes:
    # Pace all directory, filing and facts requests. Keep private headers out of the log.
    time.sleep(0.25)
    print(f"GET {url}", flush=True)
    response = client.get(url)
    response.raise_for_status()
    return response.content


def latest(root: Path, cik: int) -> Path | None:
    # Only completed downloads have a receipt. UTC folder names sort chronologically.
    receipt = max((root / f"CIK{cik:010d}").glob("*/source.json"), default=None)
    return receipt.parent if receipt else None


def company_url(cik: int) -> str:
    # EDGAR uses a ten-digit company identifier even for short CIKs.
    return f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"


def decode_facts(body: bytes, cik: int) -> dict:
    # Reject error pages and responses for the wrong issuer before saving.
    data = json.loads(body)
    if not isinstance(data, dict) or data.get("cik") != cik:
        raise ValueError(f"Expected Company Facts for CIK {cik}.")
    facts = data.get("facts")
    concepts = facts.get("us-gaap") if isinstance(facts, dict) else None
    if not concepts or not isinstance(concepts, dict):
        raise ValueError(f"Missing US GAAP facts for CIK {cik}.")
    return data


def capture(client: httpx.Client, root: Path, cik: int) -> Path:
    # Keep the original JSON intact so future selections can be audited.
    url = company_url(cik)
    body = get(client, url)
    retrieved = datetime.now(UTC)
    decode_facts(body, cik)

    # Give every download a separate directory to preserve earlier reports.
    folder = root / f"CIK{cik:010d}" / retrieved.strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)
    (folder / "companyfacts.json").write_bytes(body)
    metadata = {
        "cik": cik,
        "url": url,
        "retrieved_at": retrieved.isoformat(),
        "sha256": sha256(body).hexdigest(),
    }
    (folder / "source.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return folder


def replay(folder: Path, cik: int) -> dict:
    # Check the local copy against its receipt before using any numbers.
    print(f"Read {folder / 'companyfacts.json'}")
    metadata = json.loads((folder / "source.json").read_text(encoding="utf-8"))
    body = (folder / "companyfacts.json").read_bytes()
    if (
        not isinstance(metadata, dict)
        or not metadata.get("retrieved_at")
        or metadata.get("cik") != cik
        or metadata.get("url") != company_url(cik)
        or metadata.get("sha256") != sha256(body).hexdigest()
    ):
        raise ValueError(f"Source metadata or checksum mismatch in {folder}.")
    return decode_facts(body, cik)
