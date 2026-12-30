# Interview preparation

Understand and modify the code before submitting. AI coding assistants are permitted, but the interview includes live debugging. Do not memorize a script that you cannot demonstrate.

## 90-second demo structure
1. Describe the three disconnected sources and their four exception types.
2. Explain why exact raw evidence and replay safety matter before discussing charts.
3. Show total at risk; distinguish ledger exposure from modeled costs.
4. Filter a carrier, select a billing exception and compare ERP, invoice and tracking.
5. Show quarantine with the exact rejection reason and replay the same batch.
6. Name the highest-value fix, actual next owner and limits of the synthetic demo.

## Questions to practice in your own words

**Why SQLite?** Small self-contained dataset, transactional writes, primary keys and indexed queries; no external DB credentials. For production consider a managed relational DB and continuous ingestion.

**How do duplicate webhooks work?** Raw hash catches exact replay; event_id is the primary key and normalized content is compared. Different content with the same ID is quarantined, avoiding silent overwrites.

**Why not use arrival order?** Carrier delivery can be delayed. Normalize timestamps to UTC, sort by time then event ID. The latest status is based on the event clock, not input arrival order. Delivered followed by another non-delivered status is a contradiction.

**What happens to unmatched IDs?** Keep structurally valid orphan records in canonical tables, surface explicit exceptions with source evidence. If a valid ERP order arrives later, re-run reconciliation to join them.

**Why not floats?** Currency conversion with Decimal then integer cents avoids binary floating-point rounding surprises. Charts convert cents to dollars for presentation only.

**Explain why total dollar risk is not guaranteed savings.** Billing exposure can be disputed and may be legitimate after verification. SLA percentages and tracing labor are assumptions; no actual credit notes or costs measured.

**How is double counting reduced?** Each invoice follows exactly one prioritized billing rule. Repeated same invoice ID is not a second bill; separate business charge reference catches separately identified repeated charges. Orphan invoices are not also billed as overcharges. Refund claims retained, not added. SLA and tracing are separate assumed costs.

**Why fixed cutoff?** Reproducible results in an assignment; production should use an explicit current UTC snapshot, watermarks and policy versioning.

**What if the feed breaks?** Inspect raw and quarantine tables, verify source format, correct with source owner, replay corrected invalid rows with distinct raw hashes, validate metrics. Changed payload of accepted key needs an explicit correction workflow; this demo quarantines it.

## SQL debugging drill

```bash
python -m src.build_db --db swiftship.sqlite
python -m src.build_db --db swiftship.sqlite
python -c "import sqlite3; c=sqlite3.connect('swiftship.sqlite'); print(c.execute('SELECT source,record_id,reason FROM quarantine').fetchall())"
```

Queries to try in SQLite CLI or Python:
```sql
SELECT * FROM orders WHERE order_id='SS-0006';
SELECT * FROM tracking WHERE order_id='SS-0006' ORDER BY event_at,event_id;
SELECT * FROM invoices WHERE order_id='SS-0006' ORDER BY invoiced_at,invoice_id;
SELECT i.invoice_id,i.amount_cents,o.contracted_rate_cents
FROM invoices i LEFT JOIN orders o ON i.order_id=o.order_id
WHERE i.order_id='SS-UNKNOWN';
SELECT source,disposition,SUM(occurrences) FROM raw_records GROUP BY source,disposition;
```

## Hands-on drills (make a backup first)
- Change SS-BAD-CARRIER to a valid carrier in a copy of the dataset. Ingest it and explain why the corrected raw record can be accepted while original quarantine remains.
- Change an existing event ID's status and ingest into persistent DB. Explain why first accepted content survives.
- Add a source invoice precisely $1 above a $100 contract, then $1.01 above on a separate fresh DB. Verify strict tolerance.
- Swap tracking event order in JSON; recompute metrics. They should be unchanged.
- Add a matching ERP record for SS-UNKNOWN and rerun. Explain the disappearance of orphan exceptions and possible new billing/SLA exceptions.
- Read the relevant tests; try adding a case for a missing timestamp or unexpected currency.

## Known production gaps
No live feeds, actual SLA policies, actual FX rates, confirmed credits, external notifications, user roles, correction audit workflow or durable cloud state. Discuss how you'd partner with operations/IT and finance to validate each assumption and verify recovery.
