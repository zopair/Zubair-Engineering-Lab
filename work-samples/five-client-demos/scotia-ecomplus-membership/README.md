# Scotia eCom+ + WordPress Membership Checkout — Demo

**Status: Interactive proof of concept.** This sample demonstrates the client brief for connecting Scotia eCom+'s Hosted Payment Page to a WordPress membership website running Paid Memberships Pro (PMPro).

Open the [interactive demo](./index.html).

## Client brief mapped to the demo

| Client requirement | Demonstrated behavior |
|---|---|
| Online card payments in USD | Checkout summary and hosted-payment-step simulation display USD amounts |
| Scotia eCom+ Hosted Payment Page | Clearly labelled local HPP flow simulation; no live gateway call |
| Annual Congress delegate registrations | Delegate checkout with member and non-member rates |
| Sponsorship packages | Bronze, Silver and Gold package selection |
| Member / non-member pricing | Separate configurable delegate price book |
| Email invoice after payment | Invoice preview with print / Save as PDF, triggered only after simulated success |
| Update PMPro member database | Successful member-delegate event demonstrates PMPro update; non-members and sponsors do not alter membership |
| Remove manual payment matching | Transaction reference and order record are linked; production requires verified server notification |
| Future annual memberships | Architecture can reuse the same gateway adapter and event flow |

## Run locally

No dependencies, build step, API key, or paid service is required.

~~~bash
cd work-samples/five-client-demos/scotia-ecomplus-membership
python -m http.server 8000
~~~

Open http://localhost:8000. Choose delegate or sponsorship, enter a name and email, continue to the simulated hosted page, then choose successful, declined, or cancelled payment. A successful result enables the invoice preview.

Run domain tests with Node.js 20+:

~~~bash
node --test tests/payment-domain.test.mjs
~~~

## Architecture

~~~mermaid
flowchart LR
  A[Congress checkout] --> B[Create order snapshot]
  B --> C[Scotia eCom+ Hosted Page]
  C --> D[Verified server notification]
  D --> E{Payment confirmed?}
  E -->|No| F[Keep registration unpaid]
  E -->|Yes| G[Idempotency check]
  G --> H[Create invoice]
  G --> I[Update PMPro member / registration]
  H --> J[Email invoice]
~~~

## Production integration boundary

The browser demo is not a Scotia eCom+ integration and does not communicate with Scotiabank or WordPress. A production implementation still requires:

1. The client's WordPress and PMPro version, payment configuration, and agreed registration/membership field mapping.
2. Scotia merchant onboarding, official Hosted Payment Page documentation, sandbox access, merchant identifiers, signing/verification rules, callback/return endpoints, and approved test credentials.
3. A server-side WordPress gateway adapter that creates a pending order and redirects to the official hosted page without collecting card data on the membership site.
4. Server-side verification of the payment result. A browser return URL alone must never mark an order as paid.
5. Idempotent event processing, transaction-reference storage, and safe handling of retries, declined payments, abandoned checkouts, and mismatched amounts/currencies.
6. PMPro updates and invoice email only after verified success; failures must not activate membership or issue a paid invoice.
7. Sandbox end-to-end tests before any live switch.

No real API schema, callback signature, or Scotia-specific request fields have been invented. Merchant documentation is authoritative.

## Demo-only assumptions

- USD prices are illustrative placeholders; the client brief does not specify actual delegate or sponsorship prices.
- Bronze/Silver/Gold are sample package names, not confirmed client offerings.
- PMPro update is a visible simulated outcome, not a WordPress database write.
- Invoice is a local preview, not a tax invoice or proof of payment.
- No card number, CVV, bank password, API key, or client data is collected or stored.
- Browser session is in-memory and resets on reload.

## Proof of Concept & Enterprise Customization Readiness

**Implemented in this PoC:** checkout UX, member/non-member price selection, sponsorship selection, quantity validation, USD order calculation, success/failure/cancel states, invoice preview, registration activity, and idempotent payment-event domain logic with automated tests.

**Not implemented:** live Scotia eCom+ calls, production callback endpoint, real PMPro database updates, email delivery, tax-compliant invoicing, production WordPress plugin packaging, or live payment certification. These require the client's merchant setup and official integration contract.

## Intellectual Property & Authorship

Demo authored by **Aly Hussein Zopair (علي حسين زبير ALY HUSSEIN ZOPAIR)**. Synthetic names and illustrative prices are used. Scotia eCom+ and Paid Memberships Pro are referenced only as integration targets; their respective owners retain all rights and trademarks.
