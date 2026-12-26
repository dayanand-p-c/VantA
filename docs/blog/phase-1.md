# How VantA found Coca-Cola’s 28.71% operating margin

*By Dayanand P C · VantA development journal · Phase 1 · 26 December 2026*

I knew the answer before I wrote the first line of the extractor. In Phase 0, I had opened Coca-Cola’s [2025 income statement](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/R3.htm) and copied two numbers into a spreadsheet-style file. Revenue was $47,941 million. Operating income was $13,762 million.

My test for Phase 1 was simple. Could Python find both figures independently, show me which filing they came from and repeat the exercise for two other companies?

**The result was 18 matching amounts across nine company-years.** The hardest part was deciding which observations belonged together.

## 1. Ask the SEC for one company

EDGAR is the US Securities and Exchange Commission’s public filing system. A company submits its annual report on Form 10-K. Within that report, electronic labels called XBRL tags identify figures such as revenue.

The [Company Facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) lets a program request those figures. The SEC identifies each company with a number called a CIK. For Coca-Cola, Python requested [CIK 0000021344](https://data.sec.gov/api/xbrl/companyfacts/CIK0000021344.json) and received a JSON file. JSON groups information under names, much like the labels on folders.

The [downloader](../../src/vanta/sec.py) saves the complete response. A separate receipt records the company ID, source URL, retrieval time in UTC and a SHA-256 checksum. On replay, VantA recalculates the checksum to detect changes to the saved file. The SEC contact stays out of the receipt.

## 2. Find the right year inside the right filing

I found three different annual revenue amounts in Coca-Cola’s 2025 report. All three observations carried the fiscal-year label `fy = 2025`. The filing included two earlier years for comparison.

| Fiscal year on the filing | Start of observation | End of observation | Revenue in USD millions |
| --- | --- | --- | ---: |
| 2025 | 2023-01-01 | 2023-12-31 | 45,754 |
| 2025 | 2024-01-01 | 2024-12-31 | 47,061 |
| 2025 | 2025-01-01 | 2025-12-31 | 47,941 |

The [selection code](../../src/vanta/annual.py) uses the filing’s unique identifier, called an accession number, and both dates. For the final row, the accession is `0001628280-26-010047`. A quarter ending December 31 has a different start date. An earlier annual filing has a different accession.

For this pilot I deliberately chose the three columns presented together in each FY2025 filing. An earlier report may show a different amount for the same year. The complete downloads preserve those other observations.

## 3. Follow one calculation back to the source

In the [Coca-Cola excerpt](../../tests/fixtures/KO.json), open `facts`, then `us-gaap`, the accounting vocabulary used by these companies. Under each tag, look in `units` → `USD` for the observation covering January 1 through December 31, 2025.

| Statement line | Tag | API value in dollars | Statement in USD millions |
| --- | --- | ---: | ---: |
| Net operating revenues | `Revenues` | 47,941,000,000 | 47,941 |
| Operating income | `OperatingIncomeLoss` | 13,762,000,000 | 13,762 |

**Operating margin = 100 × 13,762,000,000 ÷ 47,941,000,000 = 28.71%**, rounded to two decimal places. Coca-Cola earned about 29 cents in operating income for each dollar of revenue.

I could accidentally divide both inputs by a million and still get 28.71%. That would leave a large error hiding behind a correct percentage. So the program selects the SEC amounts first, then opens the [manual benchmark](../phase-0.1/annual_statements_usd_millions.csv), converts the expected millions to dollars and checks each amount exactly.

## 4. Try two companies that break the first assumptions

[PepsiCo](../../tests/fixtures/PEP.json) reported a 2025 fiscal year running from December 29, 2024 through December 27, 2025. A rule that required December 31 would miss it.

[Keurig Dr Pepper](../../tests/fixtures/KDP.json) used `RevenueFromContractWithCustomerExcludingAssessedTax` for net sales. VantA checks a small list of revenue tags. If two candidates agree, the report keeps the labels and match count. If they disagree, the run stops and displays the competing values. Missing annual facts, inconsistent filing dates and nonpositive revenue also stop the calculation.

## 5. Compare the results

The links open the original SEC income statements. Both amount columns are in **USD millions**. Each margin uses unrounded dollar amounts.

| Company | Period end | Revenue | Operating income | Operating margin |
| --- | --- | ---: | ---: | ---: |
| [Coca-Cola](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/R3.htm) | 2023-12-31 | 45,754 | 11,311 | 24.72% |
| Coca-Cola | 2024-12-31 | 47,061 | 9,992 | 21.23% |
| Coca-Cola | 2025-12-31 | 47,941 | 13,762 | 28.71% |
| [PepsiCo](https://www.sec.gov/Archives/edgar/data/77476/000007747626000007/R3.htm) | 2023-12-30 | 91,471 | 11,986 | 13.10% |
| PepsiCo | 2024-12-28 | 91,854 | 12,887 | 14.03% |
| PepsiCo | 2025-12-27 | 93,925 | 11,498 | 12.24% |
| [Keurig Dr Pepper](https://www.sec.gov/Archives/edgar/data/1418135/000141813526000016/R2.htm) | 2023-12-31 | 14,814 | 3,192 | 21.55% |
| Keurig Dr Pepper | 2024-12-31 | 15,351 | 2,591 | 16.88% |
| Keurig Dr Pepper | 2025-12-31 | 16,603 | 3,575 | 21.53% |

Coca-Cola’s margin rose in 2025 while PepsiCo’s fell. The extraction establishes the size and direction of the changes. Explaining them still requires the expense lines and management commentary examined in the [original study](../phase-0.1/reference-review.md).

## 6. Reproduce the run

After [setting up Python and the SEC contact](../setup/README.md#sec-contact), open a terminal in the VantA project folder.

```powershell
# Download one Company Facts file per issuer and check all nine rows.
uv run vanta extract --refresh

# Repeat the calculation from the latest saved files without calling EDGAR.
uv run vanta extract

# Inspect just the three Coca-Cola rows.
uv run vanta extract --ticker KO

# Run the offline tests with small excerpts of the public responses.
uv run pytest -q
```

The [command line](../../src/vanta/cli.py) prints each web request, the local files it reads and the report location. Open `data/reports/all-annual.csv` to trace a row through `statement_url` to the statement or through `source_receipt` to the downloaded file beside the receipt. Full downloads and generated reports stay on the local machine.

On December 26, the live run and offline replay produced byte-for-byte identical reports. The [extraction tests](../../tests/test_extraction.py) also cover quarterly figures, competing tags, incorrect units, changed downloads and the scale error that leaves a margin unchanged.

## What comes next

This pilot covers three reviewed filings, two financial inputs and nine fiscal periods. Adding another company still requires reviewing its filing, fiscal calendar and tags. In [Phase 1.1](../phase-0.2/architecture.md#phase-11-on-demand-company-discovery-and-automated-onboarding), I’ll test whether VantA can do that work on demand when someone enters a company name or ticker.

Phase 2 will store the observations in PostgreSQL and record why VantA chose each one. That will make it possible to compare an originally reported figure with a later comparative and see what changed.
