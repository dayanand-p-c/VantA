# VantA | Phase 0.1 · Reference review

21 December 2026  /  FMCG research sample  /  FY2023–FY2025

**Recommendation.** Start with the question “Why did operating margin change?” For one company, show the change, the income statement lines that explain it, and the filing behind each line. Then add peers. This is small enough to check by hand and demanding enough to expose bad data choices.

## 1. The first diagnostic

Coca-Cola's revenue grew 1.87% in FY2025 while operating income rose by $3,770 million. The [consolidated statement](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/R3.htm) reconciles the change as follows. All amounts are USD millions.

| Line | FY2024 | FY2025 | Effect on operating income |
|---|---:|---:|---:|
| Gross profit | 28,737 | 29,544 | +807 |
| Selling, general and administrative expenses | 14,582 | 14,521 | +61 |
| Other operating charges | 4,163 | 1,261 | +2,902 |
| **Operating income** | **9,992** | **13,762** | **+3,770** |

Lower other operating charges account for 77.0% of the increase (2,902 / 3,770). In the [FY2025 10-K, Item 7, Other Operating Charges](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/ko-20251231.htm), the fairlife acquisition liability remeasurement charge fell from $3,109 million to $47 million. A larger BodyArmor impairment partly offset that decline. The bridge explains the reported change. It does not establish that the same improvement will recur.

**Interface implication.** A user should be able to open the margin change, inspect the calculation, then follow the expense line to management's explanation. Keep reported values and commentary separate.

## 2. Three repositories worth studying

These are pinned source reviews. No third-party package was installed or executed. The links point to the specific logic reviewed.

### Primary reference · [secfacts](https://github.com/William20266666/secfacts/blob/0aef51c81792f8c842396317749428609f3c449a/secfacts/facts.py#L105-L188)

Follow the ticker lookup through the ten-digit company identifier (CIK), the company facts request and the selection of annual observations. The [concept map and duration logic](https://github.com/William20266666/secfacts/blob/0aef51c81792f8c842396317749428609f3c449a/secfacts/facts.py#L36-L102) explain why one hard-coded revenue tag fails.

- **Use** a short list of possible tags for each metric. Inspect all relevant candidates. Determine the period from the dates, since a later filing can repeat earlier years.
- **Change** the rule that retains the most recently filed observation for a duration class and end date. Two candidate tags filed on the same day can disagree. Keep the accession, original tag, start date, unit and all competing observations. Report unresolved conflicts.
- **Limit** the first pass to consolidated US annual filings. This reference's metric map does not cover operating income. Add it explicitly.

### Source tracking · [EdgarTools](https://github.com/dgunning/edgartools/blob/35d5e1227372626fbfe6c947fa08890aa54142bc/edgar/entity/parser.py#L87-L131)

The parser walks taxonomy, concept, unit and individual observation. Its [fact constructor](https://github.com/dgunning/edgartools/blob/35d5e1227372626fbfe6c947fa08890aa54142bc/edgar/entity/parser.py#L178-L244) retains period dates, filing date, accession and form. Its [revenue resolver](https://github.com/dgunning/edgartools/blob/35d5e1227372626fbfe6c947fa08890aa54142bc/edgar/entity/entity_facts.py#L1051-L1088) demonstrates how much judgment a convenient one-value lookup can hide.

- **Use** the full source record as the starting point for calculations. Keep the original report and the later comparative even when their values agree.
- **Change** the fallback for an absent annual total. In V1, show “missing” with a reason and inspect the filing. Never silently substitute a quarter or a reconstructed amount.

### Calculation design · [FinanceToolkit](https://github.com/JerBouma/FinanceToolkit/blob/2634856cdc2e49e7363d8666f6c4189ec55f9477/financetoolkit/ratios/ratios_controller.py#L9388-L9413)

The controller selects statement rows, calls a [small operating-margin function](https://github.com/JerBouma/FinanceToolkit/blob/2634856cdc2e49e7363d8666f6c4189ec55f9477/financetoolkit/ratios/profitability_model.py#L26-L40) and handles output transformations separately.

- **Use** a calculation that accepts validated amounts independent of the database and display.
- **Change** the input checks. Require the same issuer, period, accession, currency and scale. Suppress ratios with missing or nonpositive sales. Round for display only.

## 3. Test the design against filings

The sample uses comparative columns from each FY2025 filing, including the two earlier years. It answers what the FY2025 filings showed. Earlier reports may differ. These companies are proposed test cases, not a final competition ranking.

| Issuer and SEC statement | Revenue label | Operating income label | FY2025 end | Revenue tag in statement |
|---|---|---|---|---|
| [Coca-Cola](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/R3.htm) | Net Operating Revenues | Operating Income | 31 Dec | Revenues |
| [PepsiCo](https://www.sec.gov/Archives/edgar/data/77476/000007747626000007/R3.htm) | Net Revenue | Operating Profit | 27 Dec | Revenues |
| [Keurig Dr Pepper](https://www.sec.gov/Archives/edgar/data/1418135/000141813526000016/R2.htm) | Net sales | Income from operations | 31 Dec | RevenueFromContractWithCustomerExcludingAssessedTax |

All three statements include the US GAAP concept `OperatingIncomeLoss`. Confirm each tag against the raw API output before accepting it. A filter for 31 December alone loses PepsiCo. A filter for `Revenues` alone misses the KDP revenue line. Compare fiscal years side by side and retain their exact dates. Business mix and reporting calendars limit direct efficiency comparisons.

| Company | FY2023 margin | FY2024 margin | FY2025 margin | FY2025 change | FY2025 revenue growth |
|---|---:|---:|---:|---:|---:|
| Coca-Cola | 24.72% | 21.23% | 28.71% | +7.47 pp | +1.87% |
| PepsiCo | 13.10% | 14.03% | 12.24% | −1.79 pp | +2.25% |
| Keurig Dr Pepper | 21.55% | 16.88% | 21.53% | +4.65 pp | +8.16% |

Margin = 100 × operating income / revenue. Change is the difference in unrounded margins in percentage points (pp). Revenue growth = 100 × (current revenue / prior revenue − 1).

**Useful counterexample.** PepsiCo's gross profit increased $749 million, yet operating income fell $1,389 million. Higher selling, general and administrative expenses absorbed $178 million and higher intangible impairment absorbed $1,960 million. A sales chart alone would miss the reversal.

## 4. Reproduce the check

Run `python docs/phase-0.1/check_statements.py` from the project root with Python 3.12 or newer. The [checker](check_statements.py) reads the [nine-row sample](annual_statements_usd_millions.csv) offline. It checks completeness, unique peer-years, exact dates, source references and both accounting identities. It prints yearly metrics and the FY2025 changes. It cannot independently verify the original transcription.

All amounts in the sample are USD millions. The field `other_net_expenses` is a derived grouping. For KO it represents other operating charges, for PEP intangible impairment, and for KDP both impairment lines plus net other operating expense. Net income from this latter line carries a negative sign. The grouping reconciles each issuer's statement. It is unsuitable as a uniform cost category for peer rankings.

## 5. Handoff to Phase 0.2

1. Preserve the existing [initial commit](https://github.com/dayanand-p-c/VantA/commit/c4315d509721c8c1fe072dd7cad53af4f34fcb85) when connecting the local folder. Recheck package access and PostgreSQL availability.
2. Start with [SEC Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) for Coca-Cola, CIK `0000021344`. Cache the source response and retrieval time. Retain the taxonomy, tag, original value, unit, dates, form, filing date and accession. Company Facts covers standard company-wide facts. Use the filing for custom lines or narrative context.
3. Match a specific annual filing and measurement period. Select reported consolidated USD revenue and operating income. Compare in the same scale as the statement. Keep missing, duplicate and conflicting values distinguishable. Record a reason for each selection.
4. **First acceptance test** — reproduce $47,941 million revenue, $13,762 million operating income and 28.71% margin for KO FY2025 with working links to both inputs. Expand to all 18 inputs across the nine observations. Test a repeated period, competing tags, a quarterly row, a scale mismatch and missing revenue.

The research check is complete. Automated ingestion, database storage, a dashboard and remote publication remain outside this phase.
