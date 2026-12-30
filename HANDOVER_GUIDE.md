# Your handover writing guide — NOT the submission document

AntBox explicitly asks you to write CUSTOMER_HANDOVER.md yourself. Use these prompts, facts and calculations, then create your own 1–2 page VP-facing document. Do not copy this guide as the handover.

## Diagnosis — verified input facts

- Snapshot: 30 Dec 2026, 12:00 UTC. Synthetic December data.
- Seed input: 67 ERP rows, 252 event rows, 68 invoice rows (387 total).
- Canonical: 64 orders, 249 events, 66 invoices. Four duplicate occurrences and four structurally invalid rows captured.
- $3,720.50 total snapshot exposure; $1,995.50 ledger-based (including $385.50 orphan invoice), $1,725.00 estimated SLA/operational costs.
- Billing overcharge $1,610.00 (13); SLA $1,595.00 (15); orphan/conflict $415.50 (3); stalls $100.00 (4).
- By carrier: NorthStar $1,410.00; BlueRoute $1,215.50; MetroSwift $1,095.00.
- SLA 15/61 = 24.6%; 4 quarantined structurally invalid records.
- Largest individual exception: INV-ORPHAN, $385.50 without ERP match. Next: INV-0009, $275 cancelled shipment. Third: INV-DUP-0006, $230 repeated charge.
- Top fixes ranked by exposure: incorrect bills $1,610; missed promises $1,595; mapping/conflicts $415.50.
- $18,000/month is the assignment scenario's unverified estimate, NOT measured by our dataset.

Prompts: What should the VP act on first? Which amounts are ledger-based and which are model assumptions? What are the next owner and evidence for recovery?

## Monthly savings opportunity
Use the snapshot amount as an illustrative one-period opportunity, not an established recurring monthly saving. It includes estimated penalties and labor, not cash recovered. Ask finance for representative monthly volume, actual contracted SLA penalties, actual credit notes, real tracing costs and existing refund payments before forecasting recurring savings. If you choose scenario targets, label them as targets, not actual results.

## Day 1 vs 30 days — prompts only
- Day 1: what does the synthetic demo actually do? How would operations triage and review invalid bills without releasing payment automatically?
- Week 1: who owns unresolved orders, billing disputes, SLA follow-up and data quality? Which proof of recovery is needed?
- Weeks 2–4: what access must SwiftShip provide (ERP export/API, carrier webhook credentials and retry policy, billing data, contracts, access controls, finance confirmation)? Who approves changes and verifies pilot results?
- State that automated credit posting, live integrations, continuous alerts and reconciliation of real data are not implemented.

## Runbook — write your own operational steps
Carrier feed outage: define detection, owner, escalation channel, timestamp of last successful feed, carrier status check, manual continuity plan, restoration verification, idempotent re-import and closing criteria.
Quarantine accumulation: review exact reason and raw data, assign source owner, obtain corrected authoritative row, preserve original evidence, decide whether to approve correction or replay; duplicate content rerun is safe. This demo has no quarantine edit/replay tool for conflicting accepted IDs, so document that engineering review is required for those.
Define explicit thresholds and times as proposed SLAs, with a clear owner for each.

## 30-day KPI prompts
| Measure | Synthetic baseline | Your proposed target and owner |
|---|---:|---|
| SLA breach rate | 15/61 (24.6%) | [target, Ops owner] |
| Billing exception count/exposure | 13 / $1,610 | [target, Finance owner] |
| Quarantine backlog | 4 | [target, ERP/data owner] |
| Stalled shipment exceptions | 4 | [target, Dispatch] |
| Verified recovered cash | Not measured | [credit note / ledger confirmed; Finance] |
| Feed freshness | Not continuously monitored | [target and monitoring owner] |

Define denominators and comparable reporting windows; actual customer baseline must be collected first. Check outputs/verified_metrics.json if data changes. Use plain language and do not claim unsupported outcomes.
