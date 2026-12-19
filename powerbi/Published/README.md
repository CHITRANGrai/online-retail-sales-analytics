# Retail sales | Power BI

Author: Chitrang

Open [Retail.pbix](Retail.pbix) in Power BI Desktop. The data snapshot is embedded. No refresh or sign-in is required to explore it locally.

UK gift retailer   /   Gross positive sales in GBP   /   December 2011 covers 1–9 December only

- **Executive Summary**: filter the four cards and two charts using the three dropdowns. Select a chart mark to cross-filter.
- **Deep Dive**: compare the distributions and use the segment table to inspect the underlying groups.
- **Details**: filter and sort individual records. Filters are local to each page.

## Validation

Saved with Power BI Desktop and reopened as a PBIX. Checked all three page views, the embedded model, and 12 DAX measures against independent aggregations of the analysis records, overall and in each of 4 dimension filters. Filter definitions, DAX queries and expected results are in [checks.json](checks.json). Displayed values can be rounded.

SHA-256: `fe535b41608712014495f8f9562db5977030c9caa9b96e9ef5c749047d0da612`

## Measures and full-sample values

- **Gross sales**: `SUM(Activity[Gross value])` — 10,666,684.544
- **Invoices**: `COUNTROWS(Activity)` — 19,960
- **Average invoice**: `AVERAGE(Activity[Gross value])` — 534.403033
- **Units sold**: `SUM(Activity[Items])` — 5,588,376
- **Units per invoice**: `AVERAGE(Activity[Items])` — 279.978758
- **Basket median**: `MEDIAN(Activity[Gross value])` — 303.835
- **Line count**: `SUM(Activity[Lines])` — 530,104
- **Markets**: `DISTINCTCOUNT(Activity[Market])` — 38
- **Revenue per unit**: `DIVIDE([Gross sales], [Units sold])` — 1.908727
- **Largest invoice**: `MAX(Activity[Gross value])` — 168,469.6
- **Selling days**: `DISTINCTCOUNT(Activity[Date])` — 305
- **Sales per day**: `DIVIDE([Gross sales], [Selling days])` — 34,972.73621

## Editable project

The [Retail.pbip](Retail.pbip) here is the source for this report. The original scaffold one directory up is separate. The csv folder is a snapshot. To refresh on another computer, update the local File.Contents paths in Power Query or the source TMDL tables to that folder, then use Home → Refresh. Rebuilding the repository's original analysis does not overwrite this release.
