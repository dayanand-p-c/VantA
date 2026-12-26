"""Exercise the pipeline offline with small excerpts from the three SEC responses."""

import csv
import json
from pathlib import Path
from shutil import copyfile

import httpx
import pytest

from vanta import annual, cli, sec

FIXTURES = Path(__file__).parent / "fixtures"
REFERENCE = Path("docs/phase-0.1/annual_statements_usd_millions.csv")


@pytest.fixture
def cola():
    # Return a fresh set of observations so each test can change one detail.
    return json.loads((FIXTURES / "KO.json").read_bytes())


def test_full_run_and_replay(tmp_path, monkeypatch, capsys):
    # Supply the public excerpts through HTTPX without making real network requests.
    responses = {
        sec.company_url(filing.cik): (FIXTURES / f"{ticker}.json").read_bytes()
        for ticker, filing in annual.FILINGS.items()
    }
    agent = "VantA test research@example.org"
    requests = []

    def respond(client, request):
        # Check identification and ensure only the reviewed SEC endpoints are used.
        assert request.headers["User-Agent"] == agent
        requests.append(str(request.url))
        return httpx.Response(200, content=responses[str(request.url)], request=request)

    (tmp_path / REFERENCE).parent.mkdir(parents=True)
    copyfile(REFERENCE, tmp_path / REFERENCE)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VANTA_SEC_USER_AGENT", agent)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    assert cli.main(["extract", "--refresh"]) == 0

    # Inspect the saved raw bytes, private metadata and all nine output records.
    report = Path("data/reports/all-annual.csv")
    original = report.read_bytes()
    with report.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 9
    assert [r["margin_pct"] for r in rows] == [
        "24.72",
        "21.23",
        "28.71",
        "13.10",
        "14.03",
        "12.24",
        "21.55",
        "16.88",
        "21.53",
    ]
    assert rows[5]["end"] == "2025-12-27"
    assert rows[8]["revenue_tags"] == annual.REVENUE_TAGS[1]
    for row in rows:
        receipt = json.loads(Path(row["source_receipt"]).read_bytes())
        assert receipt["cik"] == int(row["cik"])
    for receipt in Path("data/raw").rglob("source.json"):
        metadata = json.loads(receipt.read_bytes())
        assert receipt.with_name("companyfacts.json").read_bytes() == responses[metadata["url"]]
        assert agent not in receipt.read_text(encoding="utf-8")

    # Replay must work with no contact, no new requests and byte-identical results.
    monkeypatch.delenv("VANTA_SEC_USER_AGENT")
    assert cli.main(["extract"]) == 0
    assert report.read_bytes() == original
    assert requests == list(responses)
    output = capsys.readouterr()
    assert "Verified 18 inputs" in output.out
    assert agent not in output.out + output.err

    # Reject a changed source file even when it still parses as valid JSON.
    next(Path("data/raw").rglob("companyfacts.json")).write_bytes(b"{}")
    assert cli.main(["extract"]) == 1
    assert "checksum" in capsys.readouterr().err


def test_no_cache_never_fetches(tmp_path, monkeypatch, capsys):
    # Offline mode must explain the missing download.
    monkeypatch.chdir(tmp_path)
    assert cli.main(["extract", "--ticker", "KO"]) == 1
    assert "--refresh" in capsys.readouterr().err


def test_http_failure(tmp_path, monkeypatch, capsys):
    # Rate limits must not produce an empty snapshot or print contact details.
    agent = "VantA test research@example.org"
    monkeypatch.setenv("VANTA_SEC_USER_AGENT", agent)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda self, req: httpx.Response(429)
    )
    assert cli.main(["extract", "--refresh", "--ticker", "KO"]) == 1
    output = capsys.readouterr()
    assert "429" in output.err
    assert agent not in output.out + output.err
    assert not Path("data").exists()


@pytest.mark.parametrize("body", [b"<html>", b'{"cik":77476}', b'{"cik":21344,"facts":{}}'])
def test_bad_response(body):
    # A successful HTTP status alone cannot establish a valid company response.
    with pytest.raises(ValueError):
        sec.decode_facts(body, 21344)


@pytest.mark.parametrize(
    "change",
    [{"start": "2025-10-01"}, {"end": "2025-12-30"}, {"accn": "earlier"}, {"form": "10-Q"}],
)
def test_other_observations_cannot_replace_annual(cola, change):
    # A quarter or earlier filing may repeat a date and disagree with the annual total.
    rows = cola["facts"]["us-gaap"]["Revenues"]["units"]["USD"]
    rows.append({**rows[-1], **change, "val": 1})
    assert annual.extract("KO", cola)[-1].revenue_usd == 47_941_000_000
    rows.pop(-2)
    with pytest.raises(ValueError, match="Missing"):
        annual.extract("KO", cola)


def test_duplicates_and_conflicts(cola):
    # Retain matching labels but surface both competing values if one changes.
    concepts = cola["facts"]["us-gaap"]
    duplicate = concepts["Revenues"]["units"]["USD"][-1].copy()
    concepts["SalesRevenueNet"] = {"units": {"USD": [duplicate]}}
    result = annual.extract("KO", cola)[-1]
    assert result.revenue_matches == 2
    assert result.revenue_tags == "Revenues|SalesRevenueNet"
    duplicate["val"] += 1
    with pytest.raises(ValueError, match="47941000000.*47941000001"):
        annual.extract("KO", cola)


@pytest.mark.parametrize("value", [0, -1, None, "47941", True])
def test_invalid_revenue(cola, value):
    # Reject invalid denominators before producing a margin.
    cola["facts"]["us-gaap"]["Revenues"]["units"]["USD"][-1]["val"] = value
    with pytest.raises(ValueError):
        annual.extract("KO", cola)


def test_currency_and_filing_date(cola):
    # The two operands must belong to the same filing and share a currency.
    units = cola["facts"]["us-gaap"]["OperatingIncomeLoss"]["units"]
    units["EUR"] = units.pop("USD")
    with pytest.raises(ValueError, match="Missing"):
        annual.extract("KO", cola)
    units["USD"] = units.pop("EUR")
    units["USD"][-1]["filed"] = "2026-02-19"
    with pytest.raises(ValueError, match="filing dates"):
        annual.extract("KO", cola)


def test_wrong_scale_detected_after_selection(cola):
    # A million-fold error on both sides would leave the ratio unchanged.
    for concept in cola["facts"]["us-gaap"].values():
        concept["units"]["USD"][-1]["val"] //= 1_000_000
    rows = annual.extract("KO", cola)
    assert f"{rows[-1].margin_pct:.2f}" == "28.71"
    with pytest.raises(ValueError, match="expected 47941000000"):
        annual.verify(rows, REFERENCE)
