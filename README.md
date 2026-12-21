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

**Phase 0.2 is complete.** The first study covers three beverage companies from
FY2023 through FY2025. An offline checker reconciles nine manually transcribed
company-year observations and calculates revenue growth and operating margins.

**Next up** is automated extraction from SEC EDGAR. The first test will reproduce
Coca-Cola’s FY2025 figures directly from the filing data. Later phases will add
validated financial records, peer benchmarking and an interactive dashboard.

[Reference data](docs/phase-0.1/annual_statements_usd_millions.csv) ·
[Architecture and roadmap](docs/phase-0.2/architecture.md) ·
[Development setup](docs/setup/README.md)
