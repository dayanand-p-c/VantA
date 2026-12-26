# How VantA learned to look up a new company

*Dayanand P C · VantA development journal · Phase 1.1 · 26 December 2026*

## The short interview answer

> I built a tool that helps an analyst compare two companies using their published annual reports. The first version knew three companies. Now an analyst can enter two supported company names or stock symbols, and VantA finds their sales and operating profit, shows the dates those numbers cover and links back to the reports. I tested it with two companies that weren’t in the original project. All four figures matched their annual reports.

## Why that matters

Imagine a manager asks for a comparison of Colgate-Palmolive and Procter & Gamble for 2025. An analyst could open both reports and copy the figures by hand. There’s an easy detail to miss. **The two companies mean different things by “2025.”**

I entered `Colgate-Palmolive` and `PG`, Procter & Gamble’s stock symbol. There were no saved financial files for either company. I didn’t enter their figures or put them on a company list first.

| Company and original report | Months covered by FY2025 | Sales | Operating profit |
| --- | --- | ---: | ---: |
| [Colgate-Palmolive](https://www.sec.gov/Archives/edgar/data/21665/000002166526000006/cl-20251231.htm) | Jan–Dec 2025 | $20.382 billion | $3.306 billion |
| [Procter & Gamble](https://www.sec.gov/Archives/edgar/data/80424/000008042425000076/pg-20250630.htm) | Jul 2024–Jun 2025 | $84.284 billion | $20.451 billion |

Sales show how much customers bought. Operating profit is what remained after the costs of running the business. VantA flagged the difference in dates. Only six months overlapped, so an analyst should take care when discussing how the same event affected both companies.

## How I checked the work

1. **Find the right company.** VantA looks up the name or stock symbol in the [SEC directory](https://www.sec.gov/os/accessing-edgar-data). If several companies match, it lists choices and asks for a more specific search.
2. **Find the right report.** VantA checks the company’s [public filing history](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). I chose a specific year for this example. When I asked for the latest reports, it found Colgate’s FY2025 and [P&G’s FY2026](https://www.sec.gov/Archives/edgar/data/80424/000008042426000103/pg-20260630.htm).
3. **Check both figures.** VantA requires a full year of dollar amounts from the same company and filing. I checked the four results above against the published reports. If the program finds conflicting amounts or only a quarter’s figures, it stops and explains the problem.
4. **Repeat the search.** VantA checked for new filings and reused both saved financial files. In a separate simulation, one company released a new report. VantA downloaded the update for that company and preserved its previous file.

The automated tests covered 49 cases across the project. The original three-company study also passed all 18 checks against its [manually collected figures](../phase-0.1/annual_statements_usd_millions.csv).

## Where I paused

Today the tool runs from a [command line](../setup/README.md#compare-two-companies-online). It supports companies in the SEC directory with suitable US annual reports, standard accounting labels and figures in US dollars. It handles two companies at a time. Wider international coverage and a point-and-click dashboard are still ahead.

**Phase 2 will organize the records.** For example, if a company later revises last year’s sales, I want an analyst to be able to see the original figure, the revision and the report behind each one. That’s the reason to build a searchable database next.
