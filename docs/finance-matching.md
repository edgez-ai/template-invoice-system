# Private invoice and bank matching

The bank-transaction widget can review sales invoices/customers for incoming
transactions and purchase invoices/suppliers for outgoing transactions. It also
finds existing posted payment and journal vouchers using ERPNext's native bank
reconciliation search. This is a bank-first matching flow, not general CRM CRUD.

## Access and confirmation

Existing `finance.read` grants keep their original authority. The matching panel
requires a separate consent for `finance.read finance.reconcile`, including its
private candidate search. No existing grant is silently upgraded. A user's
current ERP company, document read/write/create permissions and user permissions
are checked on every request; System Manager is not required for finance access.
Disabled users, revoked grants and changed company assignments fail closed.

The original three model-facing read tools now also execute as the OAuth user.
ContextForge receives an opaque, one-use, exact-query capability through the
single allowlisted `X-ContextForge-Key` header. This is the platform's existing
application-credential transport,
used on the three fixed REST callback routes only. Its value is never the gateway
management key or the user's bearer token. The capability expires after 90
seconds and resolves only inside ERP Redis. The existing REST service key alone
cannot read data. Gateway header passthrough is explicitly enabled from the
stack's environment allowlist; it does not forward the user's OAuth bearer token.

Candidates and previews are returned only in the widget result `_meta`, never in
model content or structuredContent. The matching flow does not use Qwen/Ollama;
normal model-facing read tools retain the gateway's masking policy. Neither the
widget nor its backend sends private evidence into model-context messages.

## What saving does

1. Open a bank transaction using a verified transaction link or the
   `find-invoice-matches` launcher; click **Find invoice matches**.
2. Review invoice number, customer/supplier, currency, amount, dates and reference
   evidence. Evidence is not proof of a match. Open the native ERP records if needed.
3. Click Review and check **I have reviewed this match** before confirming.

For an unpaid invoice, saving creates an **unsubmitted Payment Entry draft** using
ERPNext's normal generator and create permissions. It neither posts to the ledger
nor marks the invoice paid. Review and submit it in native ERPNext, then return to
match the posted payment. The app never submits a Payment Entry or sends money.

For an existing posted voucher, confirmation invokes ERPNext's public
`reconcile_vouchers` wrapper, requiring write access to the bank transaction and
voucher. It allocates the bank transaction and updates clearance information.

Only exact remaining amounts in the same currency are actionable. FX, fees,
partial/multiple-invoice allocation, returns and ambiguous matches require native
ERP review. Invoice search is bounded to 366 days before / 31 days after the bank
date; posted vouchers use 90 days before / 31 days after. Results are limited and
report truncation. No automatic import or automatic matching is enabled.

## Consistency and audit

Five-minute previews bind the user, grant, company, transaction, target and action
to a hash of the current records. Application locks the preview and financial
records and rechecks permissions, eligibility and hash. Changed records require a
new review. Successful retries return the saved record rather than repeating the
write. A locking check prevents a second draft against an invoice with an
existing unsubmitted payment reference.

`EdgeZ Finance Operation` stores actor, target identifiers, action, expiry,
fingerprint and result identifiers; it stores no private financial payload. Only
this internal audit metadata uses elevated persistence. Financial documents use
normal ERP insert/save and native reconciliation permission checks. General
OAuth tokens do not become unrestricted ERP API tokens.

## Validation and deployment

Unit and synthetic Chromium tests check privacy, consent challenges, exact amount
comparison, permissions, stale previews, idempotency and capability replay.
Native ARM64 CI runs a disposable Frappe/MariaDB stack: submitted synthetic sales
and purchase invoices, unsubmitted payment drafts, an explicitly submitted CI
fixture payment and native reconciliation. All those financial fixtures are
rolled back. Never run `edgez/ci-matching.py` against a real site.

Deploy the accepted immutable image through the existing edge-only workflow,
with backup/migration and temporary device permission restoration. Preserve all
existing bank settings, OAuth grants and business records. Production acceptance
must not create or reconcile real financial records as a test; the first real
match remains an explicit user action after the new consent.
