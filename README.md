# VantA

*Perspective is ad'VantA'ge.*

VantA is a corporate performance and competitive intelligence project. It uses public
financial statements to compare companies and explain what drove changes in profitability.

## Why did operating margin change?

In FY2025, Coca-Cola and PepsiCo both grew revenue, yet their operating margins
moved in opposite directions.

| Company | FY2025 revenue growth | FY2024 operating margin | FY2025 operating margin |
| --- | ---: | ---: | ---: |
| [Coca-Cola](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/R3.htm) | +1.87% | 21.23% | 28.71% |
| [PepsiCo](https://www.sec.gov/Archives/edgar/data/77476/000007747626000007/R3.htm) | +2.25% | 14.03% | 12.24% |
| [Keurig Dr Pepper](https://www.sec.gov/Archives/edgar/data/1418135/000141813526000016/R2.htm) | +8.16% | 16.88% | 21.53% |

Lower operating charges accounted for **77% of Coca-Cola’s increase in operating
income**. At PepsiCo, higher impairment charges more than offset the increase in
gross profit. The [filing analysis](docs/phase-0.1/reference-review.md) shows how
those changes add up and what they mean for comparisons across companies.

## Project status

**Phase 1 is complete for the three-company pilot.** VantA retrieves SEC Company
Facts, selects revenue and operating income for FY2023–FY2025 and checks each
amount against the manual study. All 18 amounts matched. The
[Phase 1 journal](docs/blog/phase-1.md) traces one margin back to its filing
and explains how to reproduce all nine results.

**Phase 1.1 is complete.** [Compare two companies](docs/setup/README.md#compare-two-companies-online)
by name or stock ticker. VantA finds supported US annual filings, shows revenue
and operating income, and flags different reporting periods. The
[Colgate-Palmolive and P&G example](docs/blog/phase-1.1.md) shows why that matters.

**Next up** is Phase 2, storing the figures and their filing history in PostgreSQL.

[Reference data](docs/phase-0.1/annual_statements_usd_millions.csv) ·
[Architecture and roadmap](docs/phase-0.2/architecture.md) ·
[Development setup](docs/setup/README.md)
