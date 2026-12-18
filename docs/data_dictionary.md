# Data dictionary

Rows in the source file: 541,909
Date range: 2010-12-01 to 2011-12-09. December 2011 stops on 9 December, so it is not a full month.

| Column | Type | Meaning | Blank cells |
|---|---|---|---:|
| InvoiceNo | text | Invoice identifier. A leading C marks a cancellation. | 0 |
| StockCode | text | Product code. | 0 |
| Description | text | Product name. | 1454 |
| Quantity | integer | Units on the line. Negative values are returns. | 0 |
| InvoiceDate | datetime | Invoice timestamp. | 0 |
| UnitPrice | number | Price per unit in sterling. | 0 |
| CustomerID | number | Customer identifier. Blank when the ledger has no customer. | 135080 |
| Country | text | Delivery country. | 0 |
| line_value | number | Quantity multiplied by unit price. | 0 |
| month | text | Invoice month, YYYY-MM. | 0 |
| known_customer | text | known when CustomerID is present. | 0 |
