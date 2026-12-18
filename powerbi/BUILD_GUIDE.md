# Power BI build guide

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
