# Pilot brief: invoice exception triage

**Scenario (fictional).** An accounts payable lead wants reviewers to spend less time assembling evidence across invoice, purchase order and warehouse receipt. Warehouse receiving and procurement own most upstream corrections; AP owns the final route. The starting point is a read-only exception queue for one supplier group, not ERP write access.

## Discovery

1. Which queue creates the most repeat work? Ask an AP reviewer to walk through three recent exception types and log exactly what they have to look up.
2. Which tolerances and duplicate identifiers are approved by finance? Currency, units and partial deliveries require an explicit policy; a model should not invent them.
3. Who owns a missing receipt, who can override a route, and how should a decision be audited?

The mechanics are modeled on documented [three-way matching](https://docs.oracle.com/en/cloud/saas/procurement/25c/oapro/match-approval-level-options.html). This is not an Oracle integration. Policy code operates on a deliberately small, single-line invoice schema. In production, duplicate detection must be implemented and separately evaluated; the demo consumes a supplied duplicate reference. No OCR or ingestion.

## Pilot, shadow first

- Start with historical, redacted cases and an AP reviewer’s adjudication. Include line-level receipt corrections, returns, missing PO, currency/unit conversion, near-duplicates and disputed tolerances before broadening the policy.
- Measure independently adjudicated false-ready dispositions; share the denominator and exception distribution. Track median and 90th-percentile reviewer time, missing-evidence frequency, and override reasons. There are no real pilot measurements yet.
- Roll out in shadow mode. Compare the proposed route with the existing process; never interrupt the ERP. Any high-severity false-ready decision pauses rollout. Add role-based approval and recorded identity before a shared pilot.
- Record source/version identifiers, route, model fallback, policy version, reviewer decision and time; avoid logging private document text. Use identity, retention and logging requirements specific to the business.
- Hand back a rule-change checklist, redacted regression fixtures, an event dictionary and owner assignments. Turn off model mode if drafting quality slips; fall back to human review if evidence or policy quality slips.

## Why these boundaries

Money is handled as integer cents; the price tolerance boundary has a regression case. SQLite transactions keep an approval and its audit event together. A repeated identical decision is idempotent; a conflicting decision returns 409. The application has no action for payment or connecting to a live finance system. A published demo should use synthetic data only; browser testing or passing unit tests are not a compliance claim.

For bounded agent design, see [Anthropic’s engineering guidance](https://www.anthropic.com/research/building-effective-agents) and the [Codex structured-output example](https://developers.openai.com/cookbook/examples/codex/build_code_review_with_codex_sdk).
