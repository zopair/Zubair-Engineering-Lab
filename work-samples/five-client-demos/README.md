# Five Business Workflow Demos

Arabic-first, mobile-friendly, zero-server demonstrations for five common client deliverables. Open `index.html` in a modern browser; no installation, account, server, paid API, or upload is required. All CSV processing is local in the browser.

## One-minute test guide

1. Open the demo page.
2. Select one of the five tabs.
3. Press **تحميل بيانات تجريبية** (Load sample data).
4. Change a value or upload a CSV using the exact column names shown in that tab.
5. Download the generated CSV, or use browser Print → Save as PDF for the clothing report.

## Demonstrated scope

| Demo | Included interaction | Important boundary |
|---|---|---|
| Orders & stock | Sample manager/employee role selector, order creation/status changes, low-stock alerts, CSV export | Role selector is a UI simulation, not authentication/authorization |
| Sales dashboard | CSV upload, monthly totals, top product, return ratio, city totals | Uses amount and returned fields; Looker/Power BI connection not included |
| Customer cleanup | Phone normalization, duplicate removal, missing-data review, two CSV exports | Review records before mailing; duplicate key is normalized phone |
| Clothing analysis | Product revenue/cost/profit, peak month, slowest quantity, print-to-PDF | Profit uses supplied revenue minus cost; seasonality needs a full valid 12-month dataset |
| Support triage | Keyword baseline, suggested first response, CSV-labelled evaluation | This is not a trained ML model; no training pipeline or model-quality claim |

## CSV templates

- Sales: `date,product,city,amount,returned`
- Customers: `name,phone,city,email`
- Clothing: `date,product,revenue,cost,quantity`
- Tickets: `text,category`

Dates should use ISO format `YYYY-MM-DD`. Numeric fields should use plain numbers. CSV files are read in the browser and are not uploaded to a server.

## Acceptance checklist

- [ ] Arabic labels and right-to-left layout are readable on mobile.
- [ ] Sample data loads in every tab.
- [ ] Orders can be created, statuses changed, and exported.
- [ ] Low-stock warning appears for sample stock.
- [ ] Sales totals, monthly grouping, product ranking, return ratio, and city totals update from CSV.
- [ ] Duplicate customers are removed and incomplete rows are separately downloadable.
- [ ] Clothing product profit and peak/slow indicators update from CSV.
- [ ] Clothing report can be printed or saved as PDF.
- [ ] Ticket classification returns a category and a first-response draft.
- [ ] Ticket accuracy is calculated only against a supplied labelled CSV.

## Proof of Concept & Enterprise Customization Readiness

**Status: Interactive PoC / demonstration only.** Synthetic fixtures are included. No client dataset was supplied, so no client-specific output, measured ML performance, or acceptance sign-off is claimed.

The smallest practical next step for a client pilot is to map the client's real column names, confirm business rules (especially returns, duplicate identity, profit/cost definitions, and ticket taxonomy), then validate the output with a sample approved by the client. Production authentication, shared multi-user storage, integrations, and trained model deployment are deliberately out of scope for this zero-budget showcase.

## Architecture

```mermaid
flowchart TD
  U[Non-technical user] --> UI[Arabic RTL static web interface]
  UI --> S[Sample data or local CSV]
  S --> I[Small browser-side transformations]
  I --> V[Visible tables and KPIs]
  V --> E[CSV export / Print to PDF]
  I -. no network upload .-> L[User's browser only]
```

## Ownership

Proof of Concept authored by **Aly Hussein Zopair (علي حسين فكرى زبير ALY HUSSEIN ZOPAIR)**. All included demo records are synthetic. Third-party libraries are not required.

## Local preview

Open `index.html` directly, or run:

```bash
python -m http.server 8000
```

Then visit `http://localhost:8000/work-samples/five-client-demos/`.
