"""Write and execute the retail analysis notebook."""
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parents[1]
nb = new_notebook()
nb.metadata["authors"] = [{"name": "Chitrang"}]
nb.cells = [
    new_markdown_cell("""# Online retail sales

Author: Chitrang

## Business problem

A UK gift wholesaler needs to know where revenue comes from, which customers come back, and whether November is a real peak before the file ends on 9 December 2011.

## Cleaning

Paid sales keep quantity above zero, unit price above zero, and invoices that do not start with C. Line value is quantity times unit price. The dashboard uses one row per invoice."""),
    new_code_cell("""import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

raw = pd.read_excel("data/raw/Online Retail.xlsx")
raw["InvoiceNo"] = raw["InvoiceNo"].astype(str)
raw["line_value"] = raw["Quantity"] * raw["UnitPrice"]
sales = raw[(raw["Quantity"] > 0) & (raw["UnitPrice"] > 0) & (~raw["InvoiceNo"].str.startswith("C"))].copy()
sales["month"] = sales["InvoiceDate"].dt.strftime("%Y-%m")
print(len(raw), len(sales), round(sales["line_value"].sum(), 2), sales["InvoiceNo"].nunique())
print(raw["InvoiceDate"].min(), raw["InvoiceDate"].max())
print(raw.isna().sum().to_dict())"""),
    new_markdown_cell("## Findings"),
    new_code_cell("""known = sales.dropna(subset=["CustomerID"])
orders = known.groupby("CustomerID")["InvoiceNo"].nunique()
uk = sales.loc[sales["Country"] == "United Kingdom", "line_value"].sum() / sales["line_value"].sum()
by_month = sales.groupby("month")["line_value"].sum()
print("uk", round(uk, 4))
print("customers", known["CustomerID"].nunique(), "repeat", int((orders > 1).sum()), round((orders > 1).mean(), 4))
print("oct", round(by_month["2011-10"], 2), "nov", round(by_month["2011-11"], 2), "dec", round(by_month["2011-12"], 2))
print("nov vs oct", round(by_month["2011-11"] / by_month["2011-10"] - 1, 4))
print(sales.groupby("Country")["line_value"].sum().sort_values(ascending=False).head(6).round(2))
print("returns", int((raw["Quantity"] < 0).sum()), round(raw.loc[raw["Quantity"] < 0, "line_value"].sum(), 2))"""),
    new_markdown_cell("""## Model

The model uses only the customer's first order: line value, quantity, whether the country is the United Kingdom, and the month. The target is whether that customer later placed another order. Holdout ROC-AUC is reported from the same split used in the build script."""),
    new_code_cell("""first = known.sort_values("InvoiceDate").groupby("CustomerID", as_index=False).first()
first["repeat"] = first["CustomerID"].map(orders).gt(1).astype(int)
first["uk"] = (first["Country"] == "United Kingdom").astype(int)
first["month_num"] = first["InvoiceDate"].dt.month
x = first[["line_value", "Quantity", "uk", "month_num"]]
y = first["repeat"]
x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.25, random_state=42, stratify=y)
scaler = StandardScaler()
model = LogisticRegression(max_iter=400)
model.fit(scaler.fit_transform(x_train), y_train)
print(len(y_test), round(roc_auc_score(y_test, model.predict_proba(scaler.transform(x_test))[:, 1]), 4))"""),
    new_markdown_cell("""## Business impact

Protect the November peak and the United Kingdom base, which is most of revenue. Repeat buying is common among identified customers, so a second-order list is more useful than a cold list. The first-order model is only a weak ranker, so it should not decide who gets the next offer on its own."""),
]
path = ROOT / "notebooks" / "analysis.ipynb"
nbformat.write(nb, path)
client = NotebookClient(nb, timeout=300, kernel_name="python3")
client.execute()
nbformat.write(nb, path)
print("notebook written")
