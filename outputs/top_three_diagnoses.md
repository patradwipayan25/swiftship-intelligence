# Top three individual exceptions by dollar exposure

Orphan or conflict | SS-UNKNOWN | $385.50
Evidence: Invoice has no valid ERP order; hold entire amount pending verification.
Observed UTC: 2026-12-28T12:00:00+00:00; reference: INV-ORPHAN.
No valid ERP order: promised timestamp and contracted rate unavailable.
Invoice INV-ORPHAN at 2026-12-28T12:00:00+00:00: $385.50 invoiced vs unavailable contracted.
Most recent tracking event EV-ORPHAN: InTransit at 2026-12-28T08:00:00+00:00.
Next step: Verify the order mapping or contradictory status with ERP and carrier owners before releasing payment. Financial basis: Ledger-based orphan invoice exposure.

---

Billing overcharge | SS-0009 | $275.00
Evidence: Invoice for a cancelled shipment; expected charge $0.00.
Observed UTC: 2026-12-06T05:00:00+00:00; reference: INV-0009.
ERP promise 2026-12-05T09:00:00+00:00; tier Standard; carrier MetroSwift; contracted rate $275.00.
Invoice INV-0009 at 2026-12-06T05:00:00+00:00: $275.00 invoiced vs $275.00 contracted.
Most recent tracking event EV-0009-1: PickedUp at 2026-12-03T11:00:00+00:00.
Next step: Place the disputed amount on hold and ask the carrier to confirm the rate or reverse the invalid charge. Financial basis: Ledger-based billing exposure.

---

Billing overcharge | SS-0006 | $230.00
Evidence: Repeated business charge reference SHIP-SS-0006; this later invoice should not be paid twice.
Observed UTC: 2026-12-29T09:00:00+00:00; reference: INV-DUP-0006.
ERP promise 2026-12-21T09:00:00+00:00; tier Standard; carrier MetroSwift; contracted rate $230.00.
Invoice INV-0006 at 2026-12-22T05:00:00+00:00: $230.00 invoiced vs $230.00 contracted.
Invoice INV-DUP-0006 at 2026-12-29T09:00:00+00:00: $230.00 invoiced vs $230.00 contracted.
Most recent tracking event EV-0006-4: Delivered at 2026-12-21T04:00:00+00:00.
Next step: Place the disputed amount on hold and ask the carrier to confirm the rate or reverse the invalid charge. Financial basis: Ledger-based billing exposure.
