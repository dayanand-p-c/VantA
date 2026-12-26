"""Offline examples of two companies that are absent from the original pilot."""

import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from vanta import annual, cli, discovery, onboarding, sec
from vanta.discovery import Company, Report

# Different calendars and share classes make the matching rules observable.
NORTH = Company(101, "NT", "North & West Co")
SOUTH = Company(202, "ST", "South Group")
OLD = Report("0000000101-25-000001", "2024-12-31", "2025-02-01", "north.htm", "10-K")
NEW = Report("0000000101-26-000001", "2025-12-31", "2026-02-01", "north.htm", "10-K")
RETAIL = Report("0000000202-25-000002", "2025-02-01", "2025-03-01", "south.htm", "10-K")


def history(company, *reports):
    # Mirror the parallel columns in an SEC submissions response.
    columns = {
        "accessionNumber": [r.accession for r in reports],
        "reportDate": [r.end for r in reports],
        "filingDate": [r.filed for r in reports],
        "primaryDocument": [r.document for r in reports],
        "form": [r.form for r in reports],
    }
    return {
        "cik": f"{company.cik:010d}",
        "name": company.name,
        "tickers": [company.ticker],
        "filings": {"recent": columns, "files": []},
    }


def facts(company, report, start, fy, revenue=500):
    # The retail issuer's FY2024 ends in February 2025 and runs for 52 weeks.
    fields = {
        "accn": report.accession,
        "filed": report.filed,
        "form": "10-K",
        "fp": "FY",
        "fy": fy,
        "start": start,
        "end": report.end,
    }
    tag = "Revenues" if company == NORTH else "SalesRevenueNet"
    return {
        "cik": company.cik,
        "facts": {
            "us-gaap": {
                tag: {"units": {"USD": [{**fields, "val": revenue}]}},
                "OperatingIncomeLoss": {"units": {"USD": [{**fields, "val": 80}]}},
            }
        },
    }


@pytest.fixture
def edgar(tmp_path, monkeypatch):
    # Run from an empty directory with no database, reference CSV or external service.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VANTA_SEC_USER_AGENT", "VantA tests test@example.org")
    monkeypatch.setattr(sec.time, "sleep", lambda _: None)
    routes = {
        discovery.DIRECTORY: {
            str(c.cik): {"cik_str": c.cik, "ticker": c.ticker, "title": c.name}
            for c in (NORTH, SOUTH)
        },
        discovery.SUBMISSIONS + "CIK0000000101.json": history(NORTH, OLD),
        discovery.SUBMISSIONS + "CIK0000000202.json": history(SOUTH, RETAIL),
        sec.company_url(101): facts(NORTH, OLD, "2024-01-01", 2024),
        sec.company_url(202): facts(SOUTH, RETAIL, "2024-02-04", 2024),
    }
    calls = []

    def respond(transport, request):
        # Every URL must be known. No user-entered name is sent to the server.
        url = str(request.url)
        calls.append(url)
        return httpx.Response(200, json=routes[url])

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    return routes, calls


def test_discover_reuse_and_new_report(edgar, capsys):
    # Pick an issuer by name and another by ticker. Preserve the actual fiscal dates.
    routes, calls = edgar
    args = ["compare", "North and West", "st"]
    assert cli.main(args) == 0
    output = Path("data/reports/101-202-latest.json")
    first, second = json.loads(output.read_bytes())
    assert first["source"] == second["source"] == "downloaded"
    assert second["figures"]["end"] == "2025-02-01"
    assert second["figures"]["revenue_tags"] == "SalesRevenueNet"
    assert second["fiscal_year"] == 2024
    assert "Different reporting periods" in capsys.readouterr().out

    # A second search still checks history but avoids both large facts requests.
    calls.clear()
    assert cli.main([*args, "--year", "2024"]) == 0
    assert len(calls) == 3 and not any("companyfacts" in url for url in calls)
    assert capsys.readouterr().out.count("reused") == 2

    # Only one issuer files again. Verify the replacement and the untouched old file.
    receipt = Path(first["source_receipt"])
    earlier = receipt.with_name("companyfacts.json").read_bytes()
    routes[discovery.SUBMISSIONS + "CIK0000000101.json"] = history(NORTH, OLD, NEW)
    routes[sec.company_url(101)] = facts(NORTH, NEW, "2025-01-01", 2025, revenue=750)
    assert cli.main(args) == 0
    updated, other = json.loads(output.read_bytes())
    assert updated["figures"]["revenue_usd"] == 750
    assert updated["figures"]["statement_url"].endswith("/101/000000010126000001/north.htm")
    assert updated["source_receipt"] != first["source_receipt"]
    assert receipt.with_name("companyfacts.json").read_bytes() == earlier
    assert updated["source"] == "downloaded" and other["source"] == "reused"


def test_directory_does_not_guess():
    # A share class is not another company. Similar issuer names need a choice.
    companies = [NORTH, SOUTH, Company(101, "NT-A", NORTH.name)]
    assert discovery.resolve(companies, "north & west") == NORTH
    assert discovery.resolve(companies, "nt.a").cik == NORTH.cik
    companies.append(Company(303, "NW", "North Foods"))
    with pytest.raises(ValueError, match="matches 2 issuers") as error:
        discovery.resolve(companies, "North")
    assert "NT" in str(error.value) and "NW" in str(error.value)


@pytest.mark.parametrize("query", ["Unknownzz", "NT", " ", "North & West"])
def test_no_facts_for_unknown_or_same_company(edgar, query):
    # Reject bad pairs before contacting any issuer-specific endpoint.
    _, calls = edgar
    assert cli.main(["compare", query, "NT"]) == 1
    assert calls == [discovery.DIRECTORY]


@pytest.mark.parametrize("form", ["20-F", "40-F", "10-Q", "10-K/A"])
def test_unsupported_or_amended_report(edgar, form, capsys):
    # Do not fall back to a quarterly report or publish unreviewed amendments.
    routes, _ = edgar
    routes[discovery.SUBMISSIONS + "CIK0000000101.json"] = history(NORTH, replace(OLD, form=form))
    assert cli.main(["compare", "NT", "ST"]) == 1
    assert "10-K" in capsys.readouterr().err
    assert not Path("data/reports").exists()


@pytest.mark.parametrize(
    "change",
    [
        {"start": "2024-10-01"},
        {"end": "2024-12-30"},
        {"fp": "Q4"},
        {"filed": "2025-02-02"},
        {"accn": "unrelated"},
        {"fy": 2023},
    ],
)
def test_do_not_mix_observations(change):
    # Correct numbers with the wrong period or source would still be misleading.
    data = facts(NORTH, OLD, "2024-01-01", 2024)
    data["facts"]["us-gaap"]["Revenues"]["units"]["USD"][0].update(change)
    with pytest.raises(ValueError):
        onboarding.select(NORTH, [OLD], data, 2024)


def test_partial_cache_and_conflict(edgar, capsys):
    # A missing observation can arrive later. A genuine disagreement needs review.
    routes, calls = edgar
    data = routes[sec.company_url(101)]
    concepts = data["facts"]["us-gaap"]
    missing = concepts.pop("OperatingIncomeLoss")
    assert cli.main(["compare", "NT", "ST"]) == 1
    assert "Missing annual" in capsys.readouterr().err
    concepts["OperatingIncomeLoss"] = missing
    assert cli.main(["compare", "NT", "ST"]) == 0
    assert calls.count(sec.company_url(101)) == 2
    revenue = concepts["Revenues"]["units"]["USD"][0]
    concepts["SalesRevenueNet"] = {"units": {"USD": [{**revenue, "val": 123}]}}
    assert cli.main(["compare", "NT", "ST", "--refresh"]) == 1
    assert "Conflicting facts" in capsys.readouterr().err


def test_latest_is_not_an_older_year():
    # If the SEC has yet to tag the latest 10-K, the last year's values cannot fill in.
    data = facts(NORTH, OLD, "2024-01-01", 2024)
    with pytest.raises(annual.MissingFact):
        onboarding.select(NORTH, [NEW, OLD], data, None)
    fy, row = onboarding.select(NORTH, [NEW, OLD], data, 2024)
    assert fy == 2024 and row.accession == OLD.accession


def test_lookup_archived_history(edgar):
    # An older FY can reside on an extra SEC submissions page.
    routes, calls = edgar
    key = discovery.SUBMISSIONS + "CIK0000000101.json"
    routes[key] = history(NORTH, NEW)
    name = "CIK0000000101-submissions-001.json"
    routes[key]["filings"]["files"] = [
        {"name": name, "filingFrom": "2023-01-01", "filingTo": "2025-04-01"}
    ]
    routes[discovery.SUBMISSIONS + name] = history(NORTH, OLD)["filings"]["recent"]
    assert cli.main(["compare", "NT", "ST", "--year", "2024"]) == 0
    assert discovery.SUBMISSIONS + name in calls


def test_new_identity_conflicts_with_directory(edgar):
    # Check for a reassigned ticker before loading a company's financial data.
    routes, calls = edgar
    routes[discovery.SUBMISSIONS + "CIK0000000101.json"]["tickers"] = ["CHANGED"]
    assert cli.main(["compare", "NT", "ST"]) == 1
    assert sec.company_url(101) not in calls
