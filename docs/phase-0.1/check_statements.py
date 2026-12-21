"""Phase 0.1 research check. Run with Python 3.12+ from any working directory."""
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

SOURCE = Path(__file__).with_name("annual_statements_usd_millions.csv")
YEARS = (2023, 2024, 2025)
ENDS = {"KO": (31, 31, 31), "PEP": (30, 28, 27), "KDP": (31, 31, 31)}
FIELDS = ("revenue", "cost_of_sales", "gross_profit", "sga",
          "other_net_expenses", "operating_income")


def validate(rows):
    """Check the nine specific annual observations in this research sample."""
    expected = {(ticker, date(year, 12, day))
                for ticker, days in ENDS.items() for year, day in zip(YEARS, days)}
    data = {}
    for row in rows:
        ticker, end = row["ticker"], date.fromisoformat(row["period_end"])
        key = ticker, end.year
        if (ticker, end) not in expected or key in data:
            raise ValueError(f"Unexpected period or duplicate: {ticker} {end}")
        acc = row["accession"].replace("-", "")
        if not acc or f"/{acc}/" not in row["statement_url"] or not row["revenue_tag"]:
            raise ValueError(f"Missing or inconsistent source: {key}")
        values = [int(row[f]) for f in FIELDS]
        rev, cost, gross, sga, other, income = values
        if rev <= 0 or rev - cost != gross or gross - sga - other != income:
            raise ValueError(f"Check the income statement: {key}")
        data[key] = values
    if len(data) != len(expected):
        raise ValueError("Incomplete peer sample")
    return data


def report(data):
    print("Annual consolidated figures in USD millions | changes in percentage points")
    print("Peer   Year    Revenue   Op. income   Op. margin   Sales YoY   Margin change")
    for ticker in ENDS:
        for year in YEARS:
            rev, _, gross, sga, other, income = data[ticker, year]
            margin = Decimal(income) * 100 / rev
            growth = change = "n/a"
            if year > YEARS[0]:
                r0, _, g0, s0, o0, i0 = data[ticker, year - 1]
                growth = f"{Decimal(rev - r0) * 100 / r0:+.2f}%"
                change = f"{margin - Decimal(i0) * 100 / r0:+.2f} pp"
            print(f"{ticker:5} {year} {rev:10,} {income:12,} {margin:11.2f}% "
                  f"{growth:>11} {change:>15}")
            if year == YEARS[-1]:
                print(f"  Change in income = gross profit change {gross-g0:+,} "
                      f"+ SG&A effect {s0-sga:+,} + other expense effect {o0-other:+,} "
                      f"= {income-i0:+,}")


if __name__ == "__main__":
    with SOURCE.open(encoding="utf-8", newline="") as source:
        report(validate(csv.DictReader(source)))
