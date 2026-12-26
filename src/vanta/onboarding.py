"""Build a two-company comparison using SEC history and local Company Facts snapshots."""

import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import httpx

from vanta import annual, discovery, sec
from vanta.discovery import Company, Report


@dataclass(frozen=True)
class Result:
    # Keep an audit trail for each side, even when they use different fiscal calendars.
    company: Company
    fiscal_year: int
    figures: annual.Annual
    source_receipt: str
    source: str


def period(reports: list[Report], concepts: dict, year: int | None) -> tuple[Report, int, str]:
    # Default to the latest report even if only an older one has usable numbers.
    if year is None:
        reports = [r for r in reports if r.end == reports[0].end]
    originals = {r.accession: r for r in reports if r.form == "10-K"}
    if not originals:
        raise ValueError("An amended 10-K needs review before comparison.")

    # Match the filing's own period end. Exclude comparative columns and quarters.
    matches = set()
    for tag in (*annual.REVENUE_TAGS, "OperatingIncomeLoss"):
        for row in annual.usd_rows(concepts, tag):
            report = originals.get(row.get("accn"))
            if not report or row.get("form") != "10-K" or row.get("end") != report.end:
                continue
            start = row.get("start")
            if not isinstance(start, str):
                continue
            days = (date.fromisoformat(report.end) - date.fromisoformat(start)).days + 1
            if days not in (364, 365, 366, 371):
                continue
            # Use the issuer's labelled fiscal year, which can end the next January.
            fy = row.get("fy")
            if row.get("fp") != "FY" or type(fy) is not int or row.get("filed") != report.filed:
                raise ValueError(f"Inconsistent fiscal or filing details for {report.accession}.")
            matches.add((report, fy, start))

    # Fail closed on competing annual contexts or amendments for the chosen period.
    selected = [item for item in matches if year is None or item[1] == year]
    if not selected:
        label = f"FY{year}" if year else reports[0].end
        raise annual.MissingFact(f"No supported annual USD facts for {label}. Check the 10-K.")
    report, fy, start = selected[0]
    if len(selected) != 1 or any(r.end == report.end and r != report for r in reports):
        raise ValueError(f"Multiple or amended annual filings for {report.end} need review.")
    if any(r == report and other_fy != fy for r, other_fy, _ in matches):
        raise ValueError(f"Conflicting fiscal years for {report.accession}.")
    return report, fy, start


def select(
    company: Company, reports: list[Report], data: dict, year: int | None
) -> tuple[int, annual.Annual]:
    # Build the filing directly from SEC metadata, without consulting the pilot CSV.
    concepts = data["facts"]["us-gaap"]
    report, fy, start = period(reports, concepts, year)
    filing = annual.Filing(company.cik, report.accession, report.document, ((start, report.end),))
    (figures,) = annual.extract(company.ticker, data, filing=filing)
    return fy, figures


def onboard(client: httpx.Client, company: Company, year: int | None, refresh: bool) -> Result:
    # Recheck filing history on every search so an old file can't hide a new annual report.
    reports = discovery.history(client, company, year)
    root = Path("data/raw")
    folder = None if refresh else sec.latest(root, company.cik)
    if folder:
        data = sec.replay(folder, company.cik)
        try:
            fy, figures = select(company, reports, data, year)
        except annual.MissingFact:
            print(f"{company.ticker} | Saved data lacks coverage. Checking for newer facts.")
        else:
            return Result(company, fy, figures, (folder / "source.json").as_posix(), "reused")

    # Download once if coverage is missing. Never overwrite an earlier response.
    folder = sec.capture(client, root, company.cik)
    fy, figures = select(company, reports, sec.replay(folder, company.cik), year)
    return Result(company, fy, figures, (folder / "source.json").as_posix(), "downloaded")


def compare(client: httpx.Client, left: str, right: str, year: int | None, refresh: bool) -> None:
    # Resolve both names before spending requests on company-specific data.
    companies = discovery.directory(client)
    pair = [discovery.resolve(companies, query) for query in (left, right)]
    if pair[0].cik == pair[1].cik:
        raise ValueError("Both searches identify the same company. Choose two distinct issuers.")

    # Only publish a comparison once both companies pass the same checks.
    results = []
    for company in pair:
        try:
            results.append(onboard(client, company, year, refresh))
        except ValueError as error:
            raise ValueError(f"{company.ticker} | {error}") from error

    # Save the complete provenance beside a concise, exact-dollar terminal summary.
    output = Path("data/reports") / f"{pair[0].cik}-{pair[1].cik}-{year or 'latest'}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps([asdict(r) for r in results], indent=2) + "\n", encoding="utf-8")
    print("\nAnnual comparison | USD")
    for result in results:
        row = result.figures
        print(f"{row.ticker} FY{result.fiscal_year} | {row.start} to {row.end} | {result.source}")
        print(f"  Revenue {row.revenue_usd:,} | Operating income {row.operating_income_usd:,}")
        print(f"  10-K {row.statement_url}")
    if len({(r.figures.start, r.figures.end) for r in results}) > 1:
        print("Different reporting periods. Check the dates before comparing these figures.")
    print(f"Saved {output}")
