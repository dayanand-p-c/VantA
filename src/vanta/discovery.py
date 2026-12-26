"""Resolve an SEC-listed company and locate its annual filings."""

import json
import re
from dataclasses import dataclass
from datetime import date

import httpx

from vanta import sec

DIRECTORY = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS = "https://data.sec.gov/submissions/"


@dataclass(frozen=True)
class Company:
    # One issuer can have several tickers. The CIK identifies the legal entity.
    cik: int
    ticker: str
    name: str

    def __str__(self) -> str:
        return f"{self.name} ({self.ticker}, CIK {self.cik:010d})"


def directory(client: httpx.Client) -> list[Company]:
    # Fetch the SEC directory once per comparison. Search terms stay local.
    records = json.loads(sec.get(client, DIRECTORY))
    if not isinstance(records, dict) or not records:
        raise ValueError("The SEC company directory is unavailable.")
    return [Company(int(r["cik_str"]), r["ticker"], r["title"]) for r in records.values()]


def words(name: str) -> str:
    # Treat punctuation, hyphens and the word 'and' consistently in company names.
    return " ".join(re.findall(r"\w+", name.casefold().replace("&", " and ")))


def resolve(companies: list[Company], query: str) -> Company:
    # Prefer an exact ticker, then an exact name, then whole words within a name.
    ticker = query.strip().upper().replace(".", "-")
    term = words(query)
    if not term:
        raise ValueError("Enter a company name or ticker.")
    matches = [c for c in companies if c.ticker == ticker]
    if not matches:
        matches = [c for c in companies if words(c.name) == term]
    if not matches:
        matches = [c for c in companies if f" {term} " in f" {words(c.name)} "]

    # Multiple share classes count once. Never guess between different issuers.
    unique = {c.cik: c for c in reversed(matches)}
    if not unique:
        raise ValueError(f"No SEC directory match for {query!r}. Check the name or ticker.")
    if len(unique) > 1:
        options = "\n".join(f"  {c}" for c in list(unique.values())[:10])
        raise ValueError(
            f"{query!r} matches {len(unique)} issuers. Retry with a ticker or more words.\n"
            f"{options}"
        )
    return next(iter(unique.values()))


@dataclass(frozen=True)
class Report:
    # Join the SEC filing index to tagged amounts by accession and period end.
    accession: str
    end: str
    filed: str
    document: str
    form: str


def annual_reports(table: dict) -> list[Report]:
    # SEC submission history stores each field in a separate, parallel array.
    columns = ("accessionNumber", "reportDate", "filingDate", "primaryDocument", "form")
    reports = []
    for fields in zip(*(table[key] for key in columns), strict=True):
        row = Report(*fields)
        if row.form not in {"10-K", "10-K/A", "20-F", "40-F"}:
            continue
        if not row.end and row.form in {"20-F", "40-F"}:
            continue
        date.fromisoformat(row.end)
        date.fromisoformat(row.filed)
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", row.accession) or not re.fullmatch(
            r"[\w-][\w.-]*", row.document
        ):
            raise ValueError("Invalid SEC annual filing reference.")
        reports.append(row)
    return reports


def history(client: httpx.Client, company: Company, year: int | None) -> list[Report]:
    # Recheck the current issuer before trusting a directory entry or an old snapshot.
    key = f"CIK{company.cik:010d}"
    data = json.loads(sec.get(client, f"{SUBMISSIONS}{key}.json"))
    if int(data["cik"]) != company.cik or company.ticker not in data["tickers"]:
        raise ValueError(f"SEC issuer details disagree with the directory for {company}.")
    print(f"{data['name']} | {company.ticker} | {key}")
    filings = data["filings"]
    reports = annual_reports(filings["recent"])

    # A labelled fiscal year can end in the following calendar year.
    if year is not None:
        for page in filings.get("files", []):
            first = date.fromisoformat(page["filingFrom"]).year
            last = date.fromisoformat(page["filingTo"]).year
            if first <= year + 1 and last >= year:
                name = page["name"]
                if not re.fullmatch(rf"{key}-submissions-\d+\.json", name):
                    raise ValueError("Invalid SEC filing history page.")
                reports.extend(annual_reports(json.loads(sec.get(client, SUBMISSIONS + name))))

    # Keep amendments visible, even when the original report is still available.
    reports.sort(key=lambda report: (report.end, report.filed), reverse=True)
    if year is None and reports and reports[0].form in {"20-F", "40-F"}:
        raise ValueError(f"{company.ticker} reports on {reports[0].form}. Only 10-K is supported.")
    candidates = [
        r
        for r in reports
        if r.form in {"10-K", "10-K/A"}
        and (year is None or abs(date.fromisoformat(r.end).year - year) <= 1)
    ]
    if not candidates:
        period = f" for FY{year}" if year else ""
        raise ValueError(f"No supported 10-K found for {company.ticker}{period}.")
    return candidates
