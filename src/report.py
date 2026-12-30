"""Generate grounded customer correspondence and a reusable evidence sheet."""
import json
from .pipeline import connect, ingest, load_batch, records, evidence
from .reconcile import reconcile, summary, diagnosis, dollars, BILL, SLA, FIXES
from .seed_data import ROOT, AS_OF


def emails(con, exceptions):
    dispute=next(e for e in exceptions if e["type"]==BILL)
    order=evidence(con,dispute["order_id"])["orders"][0]
    invoice=next(r for r in evidence(con,dispute["order_id"])["invoices"] if r["invoice_id"]==dispute["record_id"])
    carrier=f"""Subject: Billing dispute | {invoice['invoice_id']} | {order['order_id']}

Dear {invoice['carrier']} Billing Team,

We identified a discrepancy for order {order['order_id']}. Invoice {invoice['invoice_id']} dated {invoice['invoiced_at']} shows {dollars(invoice['amount_cents'])}; the ERP contracted shipment rate is {dollars(order['contracted_rate_cents'])}.

{dispute['reason']} The disputed amount is {dollars(dispute['impact_cents'])}. Please review the supporting order and invoice, confirm the reason for the charge, and provide a corrected invoice or credit note within two business days. We recommend holding the disputed amount pending confirmation.

Please reply with the case reference and expected resolution date.

Regards,
SwiftShip Operations
"""
    e=next(x for x in exceptions if x["type"]==SLA)
    order=evidence(con,e["order_id"])["orders"][0]
    events=evidence(con,e["order_id"])["tracking"]
    last=max(events,key=lambda r:(r["event_at"],r["event_id"])) if events else None
    state=f"The last recorded event is {last['status']} at {last['event_at']}." if last else "We have no valid tracking event yet."
    customer=f"""Subject: Delivery service update | {e['order_id']}

Dear Customer,

We are contacting you regarding order {e['order_id']}, handled by {e['carrier']}. Your promised delivery window ended at {order['promised_at']} (UTC). {e['reason']} {state}

We apologize for missing the original commitment. We will verify the carrier's timeline and confirm any applicable service credit under your agreement. We will share an update within one business day, even if the investigation remains open.

No service credit has been confirmed or issued yet.

Regards,
SwiftShip Customer Operations
"""
    return carrier,customer


def run():
    con=connect()
    first=ingest(con,load_batch())
    second=ingest(con,load_batch())
    ex,eligible=reconcile(con)
    report=summary(ex,eligible)
    report.update(as_of=AS_OF.isoformat(),ingestion_first=first,ingestion_replay=second,
                  table_counts={t:len(records(con,t)) for t in ("orders","tracking","invoices","raw_records","quarantine")})
    output=ROOT/"outputs"
    output.mkdir(exist_ok=True)
    (output/"verified_metrics.json").write_text(json.dumps(report,indent=2)+"\n")
    (output/"top_three_diagnoses.md").write_text("# Top three individual exceptions by dollar exposure\n\n"+"\n\n---\n\n".join(diagnosis(con,e) for e in ex[:3])+"\n")
    carrier,customer=emails(con,ex)
    (output/"carrier_dispute.md").write_text(carrier)
    (output/"customer_update.md").write_text(customer)
    (output/"exceptions.json").write_text(json.dumps(ex,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    con.close()


if __name__=="__main__":
    run()
