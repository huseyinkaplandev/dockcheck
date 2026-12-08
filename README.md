# Dockcheck

**Can an invoice be routed for review if the warehouse received only eight of the ten items billed?**

Dockcheck is an end-to-end, synthetic accounts payable pilot. It compares the invoice, purchase order and warehouse receipt, suggests a route with source evidence, then records the reviewer's decision in SQLite. Optional Codex drafts a next step; it cannot change the route, select new evidence, approve anything or initiate a payment.

![Dockcheck review queue showing invoice and purchase order quantities of 10, a goods receipt of 8, and a suggestion to ask receiving to confirm the outstanding units.](docs/screenshots/exception-review.webp)

[See the saved decision and audit trail](docs/screenshots/audit-trail.webp) or [open the illustrated workflow](docs/screenshots/how-it-works.webp). Both screenshots come from the running demo using the included synthetic cases.

## Try it in two minutes

Requires Python 3.10+. No Python dependencies, API key or network calls in default mode. The review UI uses locally vendored Bootstrap 5.3.8 components (list group, cards, alerts, badges, buttons and form controls).

```sh
python3 app.py
```

Open **http://127.0.0.1:8068**. Select **INV-4102 · Partial warehouse receipt** and run triage. The invoice and order say 10; the receipt says 8. Check the evidence, record a decision note and open the audit trail. Reload to confirm the decision persists. To start fresh without overwriting the existing demo, use `python3 app.py --db second-demo.sqlite3`.

```sh
python3 -m unittest discover -s tests -v
python3 eval.py
```

### Optional model step

With an authenticated Codex CLI on your PATH, run `python3 app.py --codex --db model-demo.sqlite3`. This explicitly sends selected **built-in synthetic** fields to Codex. The subprocess has a read-only sandbox, JSON output schema and time limit. The app validates the proposed action and exact evidence IDs. Model text is an **unverified draft** for a person to read; it never becomes a message, decision or payment. Missing CLI, timeout, invalid shape or a disallowed proposal falls back to the rule-based route. Use a fresh database to change modes: existing proposals are deliberately cached.

## The comparison

| Result on the same 8 synthetic inputs | Invoice + order baseline | Dockcheck rule set |
|---|---:|---:|
| Correct ready/not-ready-for-review gates | 5 | 8 |
| Wrongly marked ready for review | 3 | 0 |

The baseline intentionally sees only invoice and order. It misses a partial receipt, an incorrect receipt SKU and a known duplicate. These fixtures are curated regression tests, **not** a production benchmark, model accuracy result, or evidence of customer adoption. Exact routing is not directly comparable to a binary baseline. See [the pilot brief](docs/pilot.md).

## Design in one line

Synthetic records → deterministic policy → optional evidence-bound drafting → human decision → durable local audit trail.

The demo is local and single-user. It does not have authentication or an ERP adapter. A recorded approval approves the **route**, not the underlying invoice. No payments, ERP mutations, real invoices or external messages.
