# VantA development architecture

Our first question is **why did operating margin change?** A reader needs to be
able to move from the change to the calculation, then to the two reported amounts
and their filing. The operating income bridge and management's explanation add
context after those inputs have been verified.

## What runs today

| Location | Responsibility |
| --- | --- |
| `docs/phase-0.1/` | Nine annual statements and the independent offline checker |
| `src/vanta/cli.py` | Check the Python package, database connection and SEC contact format |
| `scripts/` | Install and manage an isolated Windows development database |
| `tests/` | Protect the reference results and environment checks |
| `.local/` and `.env` | Keep generated database files, credentials and contact information on this machine |

The Python package and command line provide one place to exercise each new
capability before adding a dashboard. PostgreSQL starts with an empty application
database. A successful connection check says nothing about filing coverage.

## Planned data flow

1. **Phase 1, source capture.** Fetch [SEC Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
   with HTTPX and the configured contact. Save the original response under
   `data/raw/` with its retrieval time, URL and CIK. Reuse a saved response for
   repeatable tests. Keep each fact's taxonomy, tag, value, unit, start and end
   dates, form, filing date and accession.
2. **Phase 2, validation and storage.** Store original observations separately
   from selections in PostgreSQL. Match consolidated annual USD facts by issuer,
   exact duration and filing. Preserve earlier reports and later comparatives.
   Record the selection reason and distinguish missing facts, matching duplicates
   and conflicts. Keep a link to the source statement for each input.
3. **Phase 3, analysis.** Validate issuer, period, accession, currency and scale
   before dividing operating income by revenue. Suppress the ratio for missing
   or nonpositive revenue. Compute changes with unrounded amounts and round at
   display time. Keep the issuer-specific cost groupings out of peer rankings.
4. **Phase 4, presentation.** Streamlit and Plotly will display peer trends,
   calculations and filing links. Keep narrative explanations distinct from
   reported amounts. Add UI dependencies when the interface is built.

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
