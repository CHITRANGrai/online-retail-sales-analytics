"""Clean the UK online retail ledger and write the portfolio artifacts."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "Online Retail.xlsx"
INK = "7A1F2B"


def load_lines() -> pd.DataFrame:
    df = pd.read_excel(RAW)
    df["InvoiceNo"] = df["InvoiceNo"].astype(str)
    df["line_value"] = df["Quantity"] * df["UnitPrice"]
    df["is_cancel"] = df["InvoiceNo"].str.startswith("C")
    return df


def sales_lines(df: pd.DataFrame) -> pd.DataFrame:
    keep = df[(df["Quantity"] > 0) & (df["UnitPrice"] > 0) & (~df["is_cancel"])].copy()
    keep["month"] = keep["InvoiceDate"].dt.strftime("%Y-%m")
    keep["known_customer"] = keep["CustomerID"].notna()
    return keep


def invoices(lines: pd.DataFrame) -> pd.DataFrame:
    out = (
        lines.groupby("InvoiceNo", as_index=False)
        .agg(
            invoice_date=("InvoiceDate", "min"),
            country=("Country", "first"),
            customer_id=("CustomerID", "first"),
            lines=("StockCode", "count"),
            units=("Quantity", "sum"),
            revenue=("line_value", "sum"),
        )
    )
    out["month"] = out["invoice_date"].dt.strftime("%Y-%m")
    out["known_customer"] = out["customer_id"].notna().map({True: "known", False: "unknown"})
    out["invoice_date"] = out["invoice_date"].dt.strftime("%Y-%m-%d")
    return out


def repeat_model(lines: pd.DataFrame) -> dict:
    known = lines.dropna(subset=["CustomerID"]).copy()
    first = known.sort_values("InvoiceDate").groupby("CustomerID", as_index=False).first()
    orders = known.groupby("CustomerID")["InvoiceNo"].nunique()
    first["repeat"] = first["CustomerID"].map(orders).gt(1).astype(int)
    first["uk"] = (first["Country"] == "United Kingdom").astype(int)
    first["month_num"] = first["InvoiceDate"].dt.month
    x = first[["line_value", "Quantity", "uk", "month_num"]]
    y = first["repeat"]
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.25, random_state=42, stratify=y)
    scaler = StandardScaler()
    model = LogisticRegression(max_iter=400)
    model.fit(scaler.fit_transform(x_train), y_train)
    auc = float(roc_auc_score(y_test, model.predict_proba(scaler.transform(x_test))[:, 1]))
    return {"model_auc": auc, "model_holdout_rows": int(len(y_test)), "model_customers": int(len(first))}


def insights(lines: pd.DataFrame, bills: pd.DataFrame, raw: pd.DataFrame) -> dict:
    known = lines.dropna(subset=["CustomerID"])
    orders = known.groupby("CustomerID")["InvoiceNo"].nunique()
    by_month = lines.groupby("month")["line_value"].sum().round(2).to_dict()
    by_country = (
        lines.groupby("Country")["line_value"].sum().sort_values(ascending=False).head(8).round(2).to_dict()
    )
    info = {
        "line_rows": int(len(raw)),
        "sales_lines": int(len(lines)),
        "revenue": float(lines["line_value"].sum()),
        "invoices": int(lines["InvoiceNo"].nunique()),
        "uk_share": float(lines.loc[lines["Country"] == "United Kingdom", "line_value"].sum() / lines["line_value"].sum()),
        "known_revenue_share": float(known["line_value"].sum() / lines["line_value"].sum()),
        "customers": int(known["CustomerID"].nunique()),
        "repeat_customers": int((orders > 1).sum()),
        "repeat_share": float((orders > 1).mean()),
        "return_lines": int((raw["Quantity"] < 0).sum()),
        "return_value": float(raw.loc[raw["Quantity"] < 0, "line_value"].sum()),
        "oct_2011": float(by_month.get("2011-10", 0)),
        "nov_2011": float(by_month.get("2011-11", 0)),
        "dec_2011": float(by_month.get("2011-12", 0)),
        "by_country": by_country,
        "description_missing": int(raw["Description"].isna().sum()),
        "customer_missing": int(raw["CustomerID"].isna().sum()),
    }
    nov = info["nov_2011"]
    oct_ = info["oct_2011"]
    info["nov_vs_oct"] = nov / oct_ - 1 if oct_ else 0
    info.update(repeat_model(lines))
    info["aov"] = info["revenue"] / info["invoices"]
    return info


def write_dictionary(raw: pd.DataFrame) -> None:
    text = f"""# Data dictionary

Rows in the source file: {len(raw):,}
Date range: 2010-12-01 to 2011-12-09. December 2011 stops on 9 December, so it is not a full month.

| Column | Type | Meaning | Blank cells |
|---|---|---|---:|
| InvoiceNo | text | Invoice identifier. A leading C marks a cancellation. | {int(raw['InvoiceNo'].isna().sum())} |
| StockCode | text | Product code. | {int(raw['StockCode'].isna().sum())} |
| Description | text | Product name. | {int(raw['Description'].isna().sum())} |
| Quantity | integer | Units on the line. Negative values are returns. | {int(raw['Quantity'].isna().sum())} |
| InvoiceDate | datetime | Invoice timestamp. | {int(raw['InvoiceDate'].isna().sum())} |
| UnitPrice | number | Price per unit in sterling. | {int(raw['UnitPrice'].isna().sum())} |
| CustomerID | number | Customer identifier. Blank when the ledger has no customer. | {int(raw['CustomerID'].isna().sum())} |
| Country | text | Delivery country. | {int(raw['Country'].isna().sum())} |
| line_value | number | Quantity multiplied by unit price. | 0 |
| month | text | Invoice month, YYYY-MM. | 0 |
| known_customer | text | known when CustomerID is present. | 0 |
"""
    (ROOT / "docs" / "data_dictionary.md").write_text(text, encoding="utf-8")


def style_header(ws, cols):
    for col in range(1, cols + 1):
        cell = ws.cell(1, col)
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=INK)
        cell.alignment = Alignment(vertical="center")


def write_excel(bills: pd.DataFrame) -> None:
    wb = Workbook()
    wb.properties.creator = "Chitrang"
    wb.properties.lastModifiedBy = "Chitrang"
    wb.properties.title = "Online retail sales analytics"
    cover = wb.active
    cover.title = "Cover"
    cover["A1"] = "UK online retail sales"
    cover["A1"].font = Font(name="Calibri", size=22, bold=True, color=INK)
    cover["A3"] = "Author: Chitrang"
    cover["A4"] = "Each row is one paid invoice. The source line file is data/raw/Online Retail.xlsx."
    cover["A5"] = "Month and country dropdowns filter the KPI formulas."
    cover["A6"] = "Pivot tables and slicers are not created by this workbook. Add them in Excel if you want them."
    cover["A7"] = "December 2011 ends on 9 December in the source file."
    cover.column_dimensions["A"].width = 96
    view = bills[["InvoiceNo", "invoice_date", "month", "country", "known_customer", "lines", "units", "revenue"]].copy()
    raw_ws = wb.create_sheet("Raw Data")
    for row in dataframe_to_rows(view, index=False, header=True):
        raw_ws.append(row)
    style_header(raw_ws, view.shape[1])
    raw_ws.add_table(Table(displayName="RawInvoices", ref=f"A1:{get_column_letter(view.shape[1])}{len(view)+1}", tableStyleInfo=TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)))
    clean_ws = wb.create_sheet("Cleaned Data")
    for row in dataframe_to_rows(view.drop(columns=["revenue"]), index=False, header=True):
        clean_ws.append(row)
    clean_ws.cell(1, 8, "revenue")
    style_header(clean_ws, 8)
    # revenue is stored as a value because it is summed from line items in the source workbook.
    for i, value in enumerate(view["revenue"], start=2):
        clean_ws.cell(i, 8, round(float(value), 2))
    clean_ws.cell(1, 9, "is_uk")
    for i in range(2, len(view) + 2):
        clean_ws.cell(i, 9, f'=IF(D{i}="United Kingdom",1,0)')
    clean_ws.add_table(Table(displayName="CleanInvoices", ref=f"A1:I{len(view)+1}", tableStyleInfo=TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)))
    dict_ws = wb.create_sheet("Data Dictionary")
    dict_ws.append(["Column", "Meaning"])
    style_header(dict_ws, 2)
    for col, meaning in (
        ("InvoiceNo", "Invoice identifier"),
        ("invoice_date", "Invoice date"),
        ("month", "Month"),
        ("country", "Delivery country"),
        ("known_customer", "Whether a customer id was recorded"),
        ("lines", "Number of product lines"),
        ("units", "Units sold"),
        ("revenue", "Sterling value of the invoice"),
        ("is_uk", "Formula: 1 when the country is United Kingdom"),
    ):
        dict_ws.append([col, meaning])
    lists = wb.create_sheet("Lists")
    months = ["All"] + sorted(view["month"].unique())
    countries = ["All", "United Kingdom", "International"]
    for i, value in enumerate(months, start=2):
        lists.cell(i, 1, value)
    for i, value in enumerate(countries, start=2):
        lists.cell(i, 2, value)
    lists.sheet_state = "hidden"
    calc = wb.create_sheet("Calculations")
    month = 'IF(Dashboard!$B$2="All",CleanInvoices[month],Dashboard!$B$2)'
    uk_flag = 'IF(Dashboard!$B$3="All",CleanInvoices[is_uk],IF(Dashboard!$B$3="United Kingdom",1,0))'
    match = f"(CleanInvoices[month]={month})*(CleanInvoices[is_uk]={uk_flag})"
    calc["A5"] = "Invoices"
    calc["B5"] = f"=SUMPRODUCT({match})"
    calc["A6"] = "Revenue"
    calc["B6"] = f"=SUMPRODUCT((CleanInvoices[revenue])*{match})"
    calc["A7"] = "Average invoice"
    calc["B7"] = "=IF(B5=0,NA(),B6/B5)"
    calc["B6"].number_format = '#,##0'
    calc["B7"].number_format = '#,##0'
    dash = wb.create_sheet("Dashboard", 1)
    dash["A1"] = "Online retail revenue"
    dash["A1"].font = Font(name="Calibri", size=20, bold=True, color=INK)
    dash["A2"] = "Month"
    dash["B2"] = "All"
    dash["A3"] = "Market"
    dash["B3"] = "All"
    dash["A5"] = "Revenue"
    dash["B5"] = "=Calculations!B6"
    dash["A6"] = "Invoices"
    dash["B6"] = "=Calculations!B5"
    dash["A7"] = "Average invoice"
    dash["B7"] = "=Calculations!B7"
    dash["B5"].number_format = '"£"#,##0'
    dash["B7"].number_format = '"£"#,##0'
    for cell in ("B5", "B6", "B7"):
        dash[cell].font = Font(name="Calibri", size=16, bold=True)
    month_dv = DataValidation(type="list", formula1=f"=Lists!$A$2:$A${1+len(months)}", allow_blank=False)
    market_dv = DataValidation(type="list", formula1="=Lists!$B$2:$B$4", allow_blank=False)
    dash.add_data_validation(month_dv)
    dash.add_data_validation(market_dv)
    month_dv.add(dash["B2"])
    market_dv.add(dash["B3"])
    dash["A9"] = "Month"
    dash["B9"] = "Revenue"
    for i, month_name in enumerate(sorted(view["month"].unique()), start=10):
        dash.cell(i, 1, month_name)
        dash.cell(i, 2, f'=SUMIF(CleanInvoices[month],A{i},CleanInvoices[revenue])')
        dash.cell(i, 2).number_format = '#,##0'
    chart = BarChart()
    chart.title = "Revenue by month"
    data = Reference(dash, min_col=2, min_row=9, max_row=9 + len(months) - 1)
    cats = Reference(dash, min_col=1, min_row=10, max_row=9 + len(months) - 1)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.style = 10
    dash.add_chart(chart, "D9")
    dash.conditional_formatting.add(f"B10:B{9+len(months)-1}", ColorScaleRule(start_type="min", start_color="F8E8EA", mid_type="percentile", mid_value=50, mid_color="E7B7BE", end_type="max", end_color="7A1F2B"))
    dash["A26"] = "Built by Chitrang"
    dash.column_dimensions["A"].width = 24
    dash.sheet_view.showGridLines = False
    wb.save(ROOT / "excel" / "online-retail-sales-analytics.xlsx")


def write_powerbi(bills: pd.DataFrame) -> None:
    csv_dir = ROOT / "powerbi" / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    fact = bills[["InvoiceNo", "invoice_date", "month", "country", "known_customer", "lines", "units", "revenue"]].copy()
    fact.to_csv(csv_dir / "fact_invoices.csv", index=False)
    countries = pd.DataFrame({"country": sorted(fact["country"].unique())})
    countries.insert(0, "country_key", range(1, len(countries) + 1))
    countries.to_csv(csv_dir / "dim_country.csv", index=False)
    months = pd.DataFrame({"month": sorted(fact["month"].unique())})
    months.insert(0, "month_key", range(1, len(months) + 1))
    months.to_csv(csv_dir / "dim_month.csv", index=False)
    dates = pd.DataFrame({"date": pd.date_range("2010-12-01", "2011-12-09")})
    dates["month"] = dates["date"].dt.strftime("%Y-%m")
    dates.to_csv(csv_dir / "dim_date.csv", index=False)
    (ROOT / "powerbi" / "measures.dax").write_text("""# Retail measures
# Author: Chitrang

Revenue = SUM ( fact_invoices[revenue] )
Invoices = DISTINCTCOUNT ( fact_invoices[InvoiceNo] )
Units = SUM ( fact_invoices[units] )
Average Invoice = DIVIDE ( [Revenue], [Invoices] )
UK Revenue = CALCULATE ( [Revenue], fact_invoices[country] = "United Kingdom" )
UK Share = DIVIDE ( [UK Revenue], [Revenue] )
International Revenue = [Revenue] - [UK Revenue]
Revenue Prior Month = CALCULATE ( [Revenue], DATEADD ( dim_date[date], -1, MONTH ) )
Revenue MoM = DIVIDE ( [Revenue] - [Revenue Prior Month], [Revenue Prior Month] )
Running Revenue = CALCULATE ( [Revenue], FILTER ( ALLSELECTED ( dim_date ), dim_date[date] <= MAX ( dim_date[date] ) ) )
Share of Revenue = DIVIDE ( [Revenue], CALCULATE ( [Revenue], ALLSELECTED ( fact_invoices ) ) )
Country Rank = RANKX ( ALLSELECTED ( dim_country ), [Revenue], , DESC, DENSE )
Known Customer Revenue = CALCULATE ( [Revenue], fact_invoices[known_customer] = "known" )
Known Customer Share = DIVIDE ( [Known Customer Revenue], [Revenue] )
Average Units = DIVIDE ( [Units], [Invoices] )
""", encoding="utf-8")
    (ROOT / "powerbi" / "theme.json").write_text(json.dumps({"name": "Chitrang Retail", "dataColors": ["#7A1F2B", "#C2410C", "#1D4E89", "#0F6E56", "#B45309", "#5F0F40"], "background": "#F8F4F4", "foreground": "#2A1216", "tableAccent": "#7A1F2B"}, indent=2), encoding="utf-8")
    (ROOT / "powerbi" / "OnlineRetail.pbip").write_text(json.dumps({"version": "1.0", "artifacts": [{"report": {"path": "OnlineRetail.Report"}}], "settings": {}}, indent=2), encoding="utf-8")
    report = ROOT / "powerbi" / "OnlineRetail.Report"
    model = ROOT / "powerbi" / "OnlineRetail.SemanticModel"
    (report / "definition" / "pages").mkdir(parents=True, exist_ok=True)
    (model / "definition" / "tables").mkdir(parents=True, exist_ok=True)
    (report / "definition.pbir").write_text(json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0", "datasetReference": {"byPath": {"path": "../OnlineRetail.SemanticModel"}}}, indent=2), encoding="utf-8")
    (model / "definition.pbism").write_text(json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.0", "settings": {}}, indent=2), encoding="utf-8")
    (model / "definition" / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1567\n\n\tmodel Model\n\t\tculture: en-GB\n\t\tdefaultPowerBIDataSourceVersion: powerBI_V3\n", encoding="utf-8")
    (model / "definition" / "model.tmdl").write_text("model Model\n\tculture: en-GB\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\nref table fact_invoices\nref table dim_country\nref table dim_month\nref table dim_date\n", encoding="utf-8")

    def table_tmdl(name, columns, csv_name):
        lines = [f"table {name}", ""]
        for col, dtype in columns:
            lines += [f"\tcolumn {col}", f"\t\tdataType: {dtype}", f"\t\tsourceColumn: {col}", ""]
        path = str(csv_dir / csv_name).replace("\\", "\\\\")
        lines += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource =", "\t\t\tlet", f'\t\t\t\tSource = Csv.Document(File.Contents("{path}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),', "\t\t\t\tPromoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])", "\t\t\tin", "\t\t\t\tPromoted", ""]
        return "\n".join(lines)

    (model / "definition" / "tables" / "fact_invoices.tmdl").write_text(table_tmdl("fact_invoices", [("InvoiceNo", "string"), ("invoice_date", "string"), ("month", "string"), ("country", "string"), ("known_customer", "string"), ("lines", "int64"), ("units", "int64"), ("revenue", "double")], "fact_invoices.csv") + "\n\tmeasure Revenue = SUM(fact_invoices[revenue])\n\tmeasure Invoices = DISTINCTCOUNT(fact_invoices[InvoiceNo])\n", encoding="utf-8")
    (model / "definition" / "tables" / "dim_country.tmdl").write_text(table_tmdl("dim_country", [("country_key", "int64"), ("country", "string")], "dim_country.csv"), encoding="utf-8")
    (model / "definition" / "tables" / "dim_month.tmdl").write_text(table_tmdl("dim_month", [("month_key", "int64"), ("month", "string")], "dim_month.csv"), encoding="utf-8")
    (model / "definition" / "tables" / "dim_date.tmdl").write_text(table_tmdl("dim_date", [("date", "dateTime"), ("month", "string")], "dim_date.csv"), encoding="utf-8")
    (model / "definition" / "relationships.tmdl").write_text("relationship country\n\tfromColumn: fact_invoices.country\n\ttoColumn: dim_country.country\n\nrelationship month\n\tfromColumn: fact_invoices.month\n\ttoColumn: dim_month.month\n", encoding="utf-8")
    pages = report / "definition" / "pages"
    (pages / "pages.json").write_text(json.dumps({"pageOrder": ["executive", "deepdive", "details"], "activePageName": "executive"}, indent=2), encoding="utf-8")
    for name, display in (("executive", "Executive Summary"), ("deepdive", "Deep Dive"), ("details", "Details")):
        page_dir = pages / name
        page_dir.mkdir(exist_ok=True)
        (page_dir / "page.json").write_text(json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.0.0/schema.json", "name": name, "displayName": display, "displayOption": "FitToPage", "height": 720, "width": 1280}, indent=2), encoding="utf-8")
    (report / "definition" / "version.json").write_text(json.dumps({"version": "2.0.0"}, indent=2), encoding="utf-8")
    (report / "definition" / "report.json").write_text(json.dumps({"themeCollection": {"baseTheme": {"name": "CY24SU10"}}}, indent=2), encoding="utf-8")
    (ROOT / "powerbi" / "BUILD_GUIDE.md").write_text("""# Power BI build guide

Author: Chitrang

This package is generated and NOT verified. Open `OnlineRetail.pbip` in Power BI Desktop and save a `.pbix` yourself. No `.pbix` file is included.

Mark dim_date[date] as a date column before Revenue Prior Month will calculate. December 2011 in the source file ends on 9 December.

## Relationships

- fact_invoices[country] to dim_country[country]
- fact_invoices[month] to dim_month[month]

## Executive Summary

Cards: Revenue, Invoices, Average Invoice, Revenue MoM. Column chart of month and revenue. Bar chart of country and revenue. Slicers: month, country.

## Deep Dive

Matrix of country and known_customer with revenue, invoices and average invoice. Line chart of date and running revenue.

## Details

Table of InvoiceNo, invoice_date, country, lines, units, revenue.
""", encoding="utf-8")


def main() -> None:
    raw = load_lines()
    lines = sales_lines(raw)
    bills = invoices(lines)
    info = insights(lines, bills, raw)
    lines_out = lines[["InvoiceNo", "StockCode", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country", "line_value", "month"]].copy()
    lines_out["InvoiceDate"] = lines_out["InvoiceDate"].dt.strftime("%Y-%m-%d %H:%M:%S")
    lines_out.to_csv(ROOT / "data" / "clean" / "retail_lines_clean.csv", index=False)
    bills.to_csv(ROOT / "data" / "clean" / "retail_invoices_clean.csv", index=False)
    (ROOT / "docs" / "insights.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    write_dictionary(raw)
    write_excel(bills)
    write_powerbi(bills)
    payload = {
        "rows": bills.drop(columns=["customer_id"]).to_dict(orient="records"),
        "insights": {key: info[key] for key in ["revenue", "invoices", "aov", "uk_share", "customers", "repeat_share", "repeat_customers", "nov_vs_oct", "oct_2011", "nov_2011", "return_value", "model_auc", "known_revenue_share"]},
    }
    (ROOT / "dashboard" / "data" / "invoices.json").write_text(json.dumps(payload), encoding="utf-8")
    print(json.dumps({k: info[k] for k in ["revenue", "invoices", "aov", "uk_share", "repeat_share", "nov_vs_oct", "model_auc", "return_value"]}, indent=2))


if __name__ == "__main__":
    main()
