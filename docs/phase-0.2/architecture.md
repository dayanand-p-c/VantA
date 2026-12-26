# VantA development architecture

Our first question is **why did operating margin change?** A reader needs to be
able to move from the change to the calculation, then to the two reported amounts
and their filing. The operating income bridge and management's explanation add
context after those inputs have been verified.

## What runs today

| Location | Responsibility |
| --- | --- |
| `docs/phase-0.1/` | Nine annual statements and the independent offline checker |
| `src/vanta/cli.py` | Run environment checks, download SEC data or replay saved files |
| `src/vanta/sec.py` and `src/vanta/annual.py` | Save SEC responses and verify annual figures for the three pilot companies |
| `src/vanta/discovery.py` | Resolve company names and tickers and find annual reports in SEC filing history |
| `src/vanta/onboarding.py` | Select an annual period, reuse or download facts and report both companies with filing links |
| `scripts/` | Install and manage an isolated Windows development database |
| `tests/` | Protect the reference results and environment checks |
| `.local/` and `.env` | Keep generated database files, credentials and contact information on this machine |

The Python package and command line provide one place to exercise each new
capability before adding a dashboard. PostgreSQL starts with an empty application
database. A successful connection check says nothing about filing coverage.

## Roadmap

1. **Phase 1, source capture (pilot complete).** Fetch [SEC Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
   with HTTPX and the configured contact. Save the original response under
   `data/raw/` with its retrieval time, URL and CIK. Reuse a saved response for
   repeatable tests. Keep each fact's taxonomy, tag, value, unit, start and end
   dates, form, filing date and accession.
2. **Phase 1.1, company discovery and onboarding (complete).** Find companies by
   name or ticker and prepare annual figures on demand using local files.
3. **Phase 2, validation and storage (next).** Save companies by SEC identifier (CIK)
   and reuse their records on later searches. Store original observations separately
   from selections in PostgreSQL. Match consolidated annual USD facts by issuer,
   exact duration and filing. Preserve earlier reports and later comparatives.
   Record the selection reason and distinguish missing facts, matching duplicates
   and conflicts. Keep a link to the source statement for each input.
4. **Phase 3, analysis.** Validate issuer, period, accession, currency and scale
   before dividing operating income by revenue. Suppress the ratio for missing
   or nonpositive revenue. Compute changes with unrounded amounts and round at
   display time. Keep the issuer-specific cost groupings out of peer rankings.
5. **Phase 4, presentation.** Let users search for companies and change peers
   in the dashboard. Streamlit and Plotly will display peer trends, calculations
   and filing links. Keep narrative explanations distinct from
   reported amounts. Add UI dependencies when the interface is built.

## Phase 1.1 On-demand company discovery and automated onboarding

**Available now.** [Enter two companies at the command line](../setup/README.md#compare-two-companies-online)
to get annual revenue and operating income for both. Coverage is limited to
SEC filers reporting supported figures in USD under US GAAP on Form 10-K.

1. **Identify each company.** Search SEC records by company name or ticker.
   Show the legal name, ticker and CIK. If several issuers match, let the user
   choose. Explain when no match is found.
2. **Find the annual filing.** Check the issuer’s filing history for the
   requested fiscal year. Use the latest annual report by default. Reuse a
   saved response when it covers that filing. Fetch missing or updated data
   and preserve earlier snapshots.
3. **Check the figures.** Determine the fiscal dates and reporting tags from
   the filing. Match both amounts to the same issuer, filing, period and unit.
   Keep the source link for each amount. Flag conflicting values, missing
   periods and unsupported filings so users can see why a comparison is incomplete.
4. **Show the result.** Display each company’s actual fiscal dates, amounts,
   filing links and whether VantA downloaded or reused the data.

### How to verify Phase 1.1

The [live example](../blog/phase-1.1.md) used Colgate-Palmolive and P&G.
The [offline tests](../../tests/test_onboarding.py) simulate new and incomplete
filings without sending requests to the SEC.

- Start with an empty local cache. Find two supported companies outside KO,
  PEP and KDP, one by name and one by ticker. Check both against their filings
  without editing Python, adding benchmark CSV rows or entering database records.
- Repeat the search and confirm that unchanged filings reuse saved data.
  Simulate a newer filing and verify that the previous snapshot remains available.
- Test ambiguous names, unknown tickers and unsupported reports. Confirm that
  VantA explains the issue and never substitutes another company or a quarter.
- Rerun the original pilot and confirm all 18 amounts still match.

## First live-data acceptance test

For Coca-Cola, retrieve [CIK 0000021344](https://data.sec.gov/api/xbrl/companyfacts/CIK0000021344.json).
Match the 2025 calendar year in 10-K accession `0001628280-26-010047`.
After converting USD to USD millions, compare the inputs to the
[income statement](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/R3.htm).

| Metric | Expected US GAAP concept | Expected result |
| --- | --- | ---: |
| Revenue | `Revenues` | $47,941 million |
| Operating income | `OperatingIncomeLoss` | $13,762 million |
| Operating margin | 100 × operating income / revenue | 28.71% |

The reference CSV supplies expected values only. A live acceptance test must
independently select both facts and expose their source links. Then expand to all
18 inputs, including PepsiCo's non-calendar year ends and KDP's different revenue
tag. Test a repeated period, competing tags, quarterly data, mismatched scales
and absent revenue.

## Development workflow

Work directly on `main` and push verified changes to `origin/main` unless a
separate branch is requested. For each change, write down the
question it answers, implement the smallest testable step and run the
[checks](../setup/README.md#run-the-development-checks). For database changes,
also run the database check. Review the diff and staged paths for local files
before committing. Update `pyproject.toml` and `uv.lock` together when changing
dependencies.
