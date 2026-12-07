# Business Workflow Demos

Arabic-first portfolio of six business workflow proof-of-concepts. This folder contains:
- `index.html`: a browser-only, no-server interactive overview with synthetic data.
- Independent project folders with their own runtime, setup instructions, sample data and verification scripts.

## Projects

| Project | Purpose | Runtime |
|---|---|---|
| [كيان سوفت](./kayan-soft/) | Orders, inventory, staff/admin workflow and Excel export | Node.js 18+, local HTTP server |
| [متجر بلس](./matgar-plus/) | Sales dashboard and messy CSV parsing | Browser, local files |
| [تنظيف بيانات العملاء](./demo3-customer-cleaner/) | Merge, normalize, deduplicate and export Excel | Python 3.9+ |
| [تحليل مبيعات متجر الملابس](./demo4-sales-report/) | 12-month analysis and Arabic PDF report | Python 3.9+ |
| [مصنّف تذاكر الدعم](./demo5-ticket-classifier/) | Arabic TF-IDF + logistic-regression ticket classification | Python 3.9+ |\n| [Scotia eCom+ Membership Demo](./scotia-ecomplus-membership/) | Congress delegate/sponsorship checkout, hosted-payment simulation, invoice preview and PMPro workflow | Browser + Node.js 20 tests |

Open each project README for exact setup and test commands. Step-by-step run guide with the exact commands, ports and expected output, written from running each demo: [RUNNING.md](./RUNNING.md) (Arabic). The independent projects are not all serverless: Kayan Soft runs a local Node.js server, while the other tools run locally in the browser or Python. The Scotia eCom+ sample is a browser-only payment-flow simulation; it does not process real payments. No paid API or hosted service is required.

## Data and limitations

All bundled records are synthetic. The customer cleaner, sales report and ticket classifier require local Python dependencies; Kayan Soft requires Node.js and its Excel export dependency. Ticket metrics are measured on generated template-based data and are not evidence of expected performance on a real support queue. The overview page's inventory roles are simulated; use the independent Kayan Soft project for server-enforced roles. Scotia eCom+ prices and package names are illustrative until the client confirms the real price matrix.

## Scotia eCom+ membership demo\n\n[Open the demo](./scotia-ecomplus-membership/index.html) · [Demo brief and production boundaries](./scotia-ecomplus-membership/README.md). The prototype demonstrates USD checkout for Congress delegates and sponsorship, member/non-member price selection, invoice preview, and a simulated PMPro update after a successful payment event. Failed/cancelled payments do not issue invoices or change membership. Live Scotia eCom+ and WordPress integration require the client's merchant sandbox and official gateway documentation.\n\n## Proof of Concept & Enterprise Customization Readiness

**Status: Demonstration PoC, not a production deployment.** No customer dataset or production integration is included. A client pilot requires mapping actual fields, agreeing on business rules, and validating outputs with approved sample data. Multi-user hosting, production identity management, backups, integrations and operational monitoring are outside this zero-budget scope.

## Architecture

```mermaid
flowchart TD
  U[Business user] --> O[Arabic RTL overview]
  O --> A[Browser demo]
  O --> B[Independent local applications]
  B --> C[Node.js orders and inventory]
  B --> D[Python data processing and ML]
  B --> E[Browser CSV dashboard]
  C --> F[Local JSON and Excel export]
  D --> G[Local Excel, PDF and model outputs]
  E --> H[Local charts and CSV export]
```

## Ownership

Proof of Concept authored by **Aly Hussein Zopair (علي حسين فكرى زبير ALY HUSSEIN ZOPAIR)**. Synthetic data is included for demonstration only; third-party components retain their respective licenses.
