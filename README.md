# SwiftShip Intelligence
Logistics reconciliation and revenue recovery | AntBox FDE intern take-home

An original, reproducible proof of concept for SwiftShip Logistics (fictional assignment scenario). Connect ERP exports, tracking webhooks and billing invoices, detect exceptions, and trace each dollar of exposure back to source evidence. No API keys, external data, or LLM calls.

**Status:** implementation and automated tests complete. Public GitHub and public Streamlit deployment are not yet created. **CUSTOMER_HANDOVER.md must be authored by the applicant**; open HANDOVER_GUIDE.md for prompts and verified facts, then create the required document before submission. The attached assignment itself is not redistributed.

## Run locally (Python 3.12)

From the extracted repository directory:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux (instead):
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m src.seed_data
python -m src.report
python -m pytest -q
python -m streamlit run app.py
```

On Windows, if PowerShell blocks environment activation, use `.venv\Scripts\python.exe` instead of `python` for each command. Seed files are already committed in the package; regeneration is optional. Open the local URL printed by Streamlit. For a persistent SQLite file for SQL inspection, run `python -m src.build_db --db swiftship.sqlite`; run again to check that replay is idempotent. The dashboard instead builds an in-memory SQLite snapshot on each run, keeping concurrent anonymous viewers isolated.

## Baseline demo results (UTC snapshot: 2026-12-30 12:00)

Read the reproducible machine-generated source of truth: [verified metrics](outputs/verified_metrics.json).

- **$3,720.50 at risk** (35 exceptions), comprising $1,995.50 ledger exposure and $1,725.00 modeled penalty/labor exposure.
- **15 / 61 eligible orders breached SLA (24.6%)**.
- **13 billing overcharge exceptions**; **4 quarantined records** (structurally invalid).
- 387 raw input occurrences; 379 canonical accepted rows, 4 duplicate occurrences, 4 invalid rows. Replaying all 387 inserts zero additional rows.
- No actual loss, confirmed recovery, monthly forecast, or production connectivity is implied.

| Exception | Count | USD exposure |
|---|---:|---:|
| Billing overcharge | 13 | 1,610.00 |
| SLA breach | 15 | 1,595.00 |
| Orphan or conflict | 3 | 415.50 |
| Stalled shipment | 4 | 100.00 |

## Architecture

```mermaid
flowchart LR
  ERP[ERP CSV] --> ING[Normalize + validate]
  W[Tracking JSON] --> ING
  B[Invoice JSON] --> ING
  ING --> RAW[Raw records]
  ING --> Q[Quarantine]
  ING --> DB[(SQLite canonical tables)]
  DB --> R[Deterministic rules]
  R --> D[Streamlit dashboard]
  R --> C[Diagnosis + email drafts]
```

- Order ID joins the three systems. Source-specific keys order_id, event_id, invoice_id protect canonical tables.
- SHA-256 of source and canonical raw JSON protects exact replays. Normalized equal keys are also treated as duplicates. Changed payload for an existing key is quarantined rather than replacing accepted facts; raw evidence is retained. Exact repeated occurrences inside the same input are counted; replaying the same snapshot does not increment counts.
- Structurally readable orphan events/invoices remain in canonical tables, so reconciliation can inspect them. Structurally invalid records are quarantined, even if a single export is malformed.
- Date parser accepts ISO UTC/offset, day-first slash dates and UTC space-separated timestamps. Assume timezone-less dates are UTC. Events are sorted by UTC event time, not arrival order; event ID resolves exact timestamp ties.
- All currency arithmetic and dollar totals use integer USD cents, calculated with Decimal and half-up rounding at ingestion.
- Financial breakdown sums each exception once by type, and once by attributed carrier. Separate penalty and labor are estimates; ledger amounts are exposed invoice values, not confirmed loss. Totals do not double-add refund claims. Billing duplicate recognition uses charge_ref (assumes one legitimate shipment charge per reference).
- Every exception has a stable composite ID, source record reference, observation timestamp and financial basis. Click/select an exception to inspect source rows side by side.

## Business policies (explicit synthetic assumptions)

| Rule | Trigger | USD exposure calculation |
|---|---|---|
| SLA breach | Active, nonduplicate order delivered after promise or open after promise | 10% Enterprise / 5% Standard × order value |
| Billing overcharge | Invoice for cancelled/duplicate order, repeat charge reference, or invoice exceeds rate by > max($1, 1% rate) | Full invoice for invalid/repeat shipment, otherwise amount minus contracted rate; one classification per invoice |
| Stalled shipment | Active, not delivered, last transit event >48h old | $25 modeled incremental tracing labor |
| Orphan/conflict | Unknown order or contradictory tracking state/carrier mismatch | Entire orphan invoice held plus $15 investigation labor for orphan tracking; $15 per valid ERP order with status conflict |
| FX | Known USD/EUR/GBP/INR fixed rates | 1 / 1.10 / 1.25 / 0.012 USD per unit respectively |

SLA rate denominator = active nonduplicate orders already delivered or overdue at snapshot, not all raw rows. Exact promise time is on time; exactly 48 hours is not stalled. ERP carrier is used for SLA/stall; invoice carrier for billing; orphan source carrier for orphan records. Unknown tier marks orphan rows. Multiple exception types for one order can occur only because their exposure categories are distinct; operational costs must be validated by SwiftShip.

## Repository map

- `app.py` — interactive dashboard and evidence views.
- `src/seed_data.py` — deterministic synthetic data.
- `src/pipeline.py` — SQL schema, input loading, normalization, idempotent ingestion, evidence lookup.
- `src/reconcile.py` — four rules, rankings, summary and evidence-backed diagnoses.
- `src/report.py` — generate metrics, individual top-three diagnoses and two drafts.
- `src/build_db.py` — optional persistent database for local debugging.
- `data/` — source exports.
- `outputs/` — generated evidence, [top three diagnoses](outputs/top_three_diagnoses.md), [carrier dispute](outputs/carrier_dispute.md), [customer update](outputs/customer_update.md), complete exception JSON.
- `tests/` — backend and Streamlit AppTest coverage.
- `HANDOVER_GUIDE.md` — facts/questions only; applicant writes the required handover.
- `INTERVIEW_PREP.md` — architecture and debugging practice.
- `DEPLOYMENT.md` — public repo/deployment checklist.

## Limitations and review checklist

This is intentionally a fixed synthetic snapshot, with no real customer data, carrier polling, FX service, contracts, authentication, payment processing or outbound email. Do not infer savings guaranteed to recur monthly. Full-batch replay is idempotent, but production needs batch identity/checkpoints, correction approvals, quarantine replay, monitoring, concurrency, authenticated access, retention and real contracts. A syntactically malformed export is quarantined as a whole file; its rows cannot reliably be recovered. No stretch features are claimed.

- [x] A: messy data, safe replay, quarantine.
- [x] B: four rules, dollar impact and prioritized fixes.
- [x] C: exact-evidence diagnoses and draft communications generated.
- [ ] D: applicant-authored CUSTOMER_HANDOVER.md (required).
- [ ] Publish repository and deploy; verify both links in incognito.
- [ ] Submit through KIIT form before 31 Dec 2026, 12:00 PM IST.
