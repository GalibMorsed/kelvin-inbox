# Kelvin Inbox — review-first support pilot

An offline first-hour prototype for Kelvin Home Appliances' customer operations team. It turns a 24-email sample and ticket export into an explainable triage and draft-reply queue. **Nothing sends email or changes tickets.**

## Run it

Python 3.10+ (standard library only; no dependencies, accounts, model calls or API keys).

From the repository root:

```bash
python triage.py
```

Windows users can substitute `py` if needed. Open **[output/review.html](output/review.html)** in your browser for the read-only review queue (click the decision cards or priority filter, expand draft replies). The run also generates [CSV](output/review.csv) and [JSON](output/review.json) with one record per email. [Client note](CLIENT_NOTE.md).

To replay the original input or explicitly check the data at the proposed Monday launch:

```bash
python triage.py --input data/client-inbox.json --as-of 2026-12-14T09:12:00+05:30 --out monday-output
```

No drafts are produced on Monday because the Friday export is stale. By default the sample is replayed at the latest message's timestamp, not the current date.

## Results: 24/24 emails

| Decision | Count | Meaning |
|---|---:|---|
| Draft ready | 8 | Routine status with exact ticket and eligible snapshot, awaiting verification and approval |
| Human review | 13 | Risk, missing data, complaints or an action outside the pilot |
| Linked follow-up | 1 | Same-ticket status request linked for joint review; no second draft |
| Route only | 2 | Supplier invoice and partnership pitch; suggested destinations, not dispatched |

Examples:
- **m05:** an exact match produces a draft using the recorded visit date and slot, not an arrival promise.
- **m11:** burning smell; urgent safety review and no draft.
- **m08:** identity information; restricted-support queue, no sensitive values in output.
- **m14 / m21:** incomplete or absent ticket IDs; no guessed status.
- **m01 / m07 / m15:** linked repeated dispatch concerns stay visible and high priority.
- **m04 / m24:** simple Hinglish drafts; normalizes lowercase and spaced service references.

## Why this approach?

A live auto-sender is not the first useful deliverable: the export contains status but no verified customer identity, actual technician arrival, refund data, or authorization to cancel a service. Deterministic rules and narrow templates make the first workflow auditable, cheap, and easy to change. No external model receives customer data. Every email has a decision, owner suggestion, priority, explanation, and exact ticket-match evidence when available.

Flow: **inbox + export → risk-first routing → exact ticket lookup → safety/freshness checks → draft or manual queue → review report**.

The 24-hour freshness limit is a configurable-in-code pilot assumption, not an agreed SLA. Same-day/past appointments are held for live verification even with a recent export. The report does not verify sender ownership, attachments, or the actual system's state. Linking is by exact ticket within this batch, not proof of a shared customer/thread; agents must verify it. Rules are illustrative heuristics, not a complete multilingual or safety classifier. Unknown intent goes to human review. The sample contains invented data; the bundled fixture substitutes placeholders for the phone and Aadhaar numbers as a precaution. Raw message bodies are excluded from outputs.

## Tests

```bash
python -m unittest discover -s tests -v
```

Tests cover sample coverage and risk routing, exact ticket matching and dates, duplicate follow-ups, stale export, same-day/ambiguous references, risk overrides and sensitive values, generated files, and duplicate ticket export records.

## Next iteration / 1,800 emails per week

- Connect a read-only inbox feed and live field-service lookup with authorization; persist message IDs, related threads, decisions and review history in a database. Use retries and idempotency; never auto-send on failure.
- Make urgent safety routing operational (named owner, alerting, response SLA); establish secure handling of identity documents. Integrate the separate refund system only with approved scope.
- Give agents a proper review interface with draft edits, approval, reason/correction labels and an audit trail. This prototype's HTML queue is read-only; agents would use their existing inbox until integration.
- Measure draft coverage, corrections by intent, review minutes, misrouting and missed high-risk cases. Start with human approval of every draft and audit all exceptions before considering an allowlisted auto-send.
- At 1,800/week (~360 per business day), rule-based classification plus indexed ticket lookups are inexpensive. This prototype costs **$0 in model API fees**. Deployment costs depend on existing infrastructure; a planning allowance of $10–30/month for a small worker/database is an assumption, not a supplier quote. At the sample's 8/24 draft ratio, roughly 600 weekly emails might receive drafts *if this mix holds*. If verified drafts save one minute each, that's about 10 agent-hours/week before overhead; verify both assumptions during the pilot, not a promised saving.

**One thing I'd change next:** replace the static export with a live, authorized ticket lookup and verify sender-to-ticket ownership before making any customer-facing draft available.

## Files

- `triage.py` — deterministic routing, matching and draft generation; command-line entry point.
- `report.py` — standalone HTML report generator; no external assets or network.
- `data/client-inbox.json` — sample input with two identifier values redacted.
- `output/` — generated HTML, CSV, JSON for all 24 messages.
- `tests/test_triage.py` — automated regression tests.
- `CLIENT_NOTE.md` — short note written for the client.

Built with coding-agent assistance; no model API is used at runtime.
