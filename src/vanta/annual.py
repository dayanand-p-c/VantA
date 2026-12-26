"""Select annual USD amounts for discovered filings and the fixed FY2025 pilot."""

import csv
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

# Limit the pilot to reviewed revenue concepts and the actual fiscal calendars.
REVENUE_TAGS = (
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "SalesRevenueNet",
)
CALENDAR = tuple((f"{year}-01-01", f"{year}-12-31") for year in range(2023, 2026))
PEPSI_CALENDAR = (
    ("2023-01-01", "2023-12-30"),
    ("2023-12-31", "2024-12-28"),
    ("2024-12-29", "2025-12-27"),
)


@dataclass(frozen=True)
class Filing:
    # Pin the report, including its comparative columns, independently of the amounts.
    cik: int
    accession: str
    statement: str
    periods: tuple[tuple[str, str], ...] = CALENDAR

    @property
    def url(self) -> str:
        # SEC archive paths use an unpadded CIK and a dash-free accession.
        folder = self.accession.replace("-", "")
        return f"https://www.sec.gov/Archives/edgar/data/{self.cik}/{folder}/{self.statement}"


FILINGS = {
    "KO": Filing(21344, "0001628280-26-010047", "R3.htm"),
    "PEP": Filing(77476, "0000077476-26-000007", "R3.htm", PEPSI_CALENDAR),
    "KDP": Filing(1418135, "0001418135-26-000016", "R2.htm"),
}


@dataclass(frozen=True)
class Amount:
    # Keep the supporting labels even when several candidates agree.
    usd: int
    tags: str
    filed: str
    matches: int


class MissingFact(ValueError):
    """A newer SEC snapshot may cover an absent annual observation."""


def usd_rows(concepts: dict, tag: str) -> list[dict]:
    # Both the pilot and discovery must reject malformed data and non-USD units.
    concept = concepts.get(tag, {})
    units = concept.get("units", {}) if isinstance(concept, dict) else None
    rows = units.get("USD", []) if isinstance(units, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f"Malformed USD observations for {tag}.")
    return rows


def select_amount(
    concepts: dict, filing: Filing, start: str, end: str, tags: tuple[str, ...]
) -> Amount:
    # A later filing can repeat an earlier year. Match the report and both dates.
    matches = []
    for tag in tags:
        for row in usd_rows(concepts, tag):
            if (
                row.get("accn") == filing.accession
                and row.get("form") == "10-K"
                and row.get("start") == start
                and row.get("end") == end
            ):
                value = row.get("val")
                filed = row.get("filed")
                if type(value) is not int or not isinstance(filed, str):
                    raise ValueError(f"Invalid USD value or filing date for {tag} ending {end}.")
                date.fromisoformat(filed)
                matches.append((tag, value, filed))

    # Never choose a winner based on ordering or on the reference amounts.
    label = f"{filing.accession} {start} to {end} {tags[0]}"
    if not matches:
        raise MissingFact(f"Missing annual USD fact for {label}.")
    if len({(value, filed) for _, value, filed in matches}) != 1:
        raise ValueError(f"Conflicting facts for {label}: {matches}")
    labels = "|".join(sorted({tag for tag, _, _ in matches}))
    return Amount(matches[0][1], labels, matches[0][2], len(matches))


@dataclass(frozen=True)
class Annual:
    # Shared source fields apply to both amounts on this statement.
    ticker: str
    cik: int
    accession: str
    filed: str
    start: str
    end: str
    revenue_usd: int
    operating_income_usd: int
    revenue_tags: str
    revenue_matches: int
    income_matches: int
    statement_url: str
    form: str = "10-K"
    taxonomy: str = "us-gaap"
    unit: str = "USD"
    income_tag: str = "OperatingIncomeLoss"

    @property
    def margin_pct(self) -> Decimal:
        # Round only when displaying a validated ratio.
        return Decimal(self.operating_income_usd) * 100 / self.revenue_usd


def extract(ticker: str, data: dict, *, filing: Filing | None = None) -> list[Annual]:
    # The original benchmark uses fixed filings. Discovery provides the actual filing.
    if filing is None:
        filing = FILINGS[ticker]
    if data.get("cik") != filing.cik:
        raise ValueError(f"Wrong issuer for {ticker}.")
    concepts = data["facts"]["us-gaap"]
    results = []
    for start, end in filing.periods:
        # Use a single filing, currency and duration for both sides of the ratio.
        revenue = select_amount(concepts, filing, start, end, REVENUE_TAGS)
        income = select_amount(concepts, filing, start, end, ("OperatingIncomeLoss",))
        if revenue.usd <= 0 or revenue.filed != income.filed:
            raise ValueError(f"{ticker} {end}: nonpositive revenue or inconsistent filing dates.")
        results.append(
            Annual(
                ticker,
                filing.cik,
                filing.accession,
                revenue.filed,
                start,
                end,
                revenue.usd,
                income.usd,
                revenue.tags,
                revenue.matches,
                income.matches,
                filing.url,
            )
        )
    return results


def verify(rows: list[Annual], reference: Path) -> None:
    # Only now open the manual benchmark. Compare exact dollars before computing ratios.
    tickers = {row.ticker for row in rows}
    expected = {}
    with reference.open(encoding="utf-8", newline="") as source:
        for entry in csv.DictReader(source):
            if entry["ticker"] in tickers:
                key = (entry["ticker"], entry["period_end"])
                if key in expected:
                    raise ValueError(f"Duplicate benchmark for {key}.")
                expected[key] = entry

    # Check full coverage and provenance as well as the 18 financial inputs.
    required = {(ticker, end) for ticker in tickers for _, end in FILINGS[ticker].periods}
    if not required or set(expected) != required or len(rows) != len(required):
        raise ValueError("Incomplete or unexpected annual coverage.")
    for row in rows:
        entry = expected.pop((row.ticker, row.end), None)
        if not entry or (
            row.accession != entry["accession"]
            or row.statement_url != entry["statement_url"]
            or entry["revenue_tag"] not in row.revenue_tags.split("|")
        ):
            raise ValueError(f"{row.ticker} {row.end}: duplicate or mismatched source.")
        for name in ("revenue", "operating_income"):
            actual = getattr(row, f"{name}_usd")
            target = int(entry[name]) * 1_000_000
            if actual != target:
                raise ValueError(
                    f"{row.ticker} {row.end} {name}: got {actual}, expected {target} USD."
                )


def report(rows: list[Annual], folders: dict[str, Path], output: Path) -> None:
    # Keep the source details in the CSV and print a compact view in USD millions.
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=[*asdict(rows[0]), "margin_pct", "source_receipt"]
        )
        writer.writeheader()
        print("       Period end    Revenue ($M)    Operating income ($M)    Margin")
        for row in rows:
            margin = f"{row.margin_pct:.2f}"
            # Link every row to the exact local download that produced it.
            receipt = (folders[row.ticker] / "source.json").as_posix()
            writer.writerow({**asdict(row), "margin_pct": margin, "source_receipt": receipt})
            print(
                f"{row.ticker:<6} {row.end} {row.revenue_usd // 1_000_000:>15,}"
                f" {row.operating_income_usd // 1_000_000:>24,} {margin:>9}%"
            )
    print(f"Verified {2 * len(rows)} inputs across {len(rows)} annual records. Saved {output}")
