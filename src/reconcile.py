"""Deterministic exception rules. All monetary arithmetic uses integer USD cents."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from .pipeline import records, evidence
from .seed_data import AS_OF

SLA="SLA breach"
BILL="Billing overcharge"
STALL="Stalled shipment"
CONFLICT="Orphan or conflict"
FIXES={SLA:"Prevent missed delivery promises", BILL:"Block incorrect / duplicate invoices",
       STALL:"Alert dispatch after 48 hours", CONFLICT:"Repair order and carrier mappings"}
PENALTY_RATE={"Enterprise":Decimal("0.10"),"Standard":Decimal("0.05")}
STALL_COST=2500
CONFLICT_COST=1500


def dollars(cents):
    return f"${Decimal(cents)/100:,.2f}"


def rounded(cents,rate):
    return int((Decimal(cents)*rate).quantize(Decimal("1"),rounding=ROUND_HALF_UP))


def reconcile(con, as_of=AS_OF):
    cutoff=as_of.isoformat()
    orders={r["order_id"]:r for r in records(con,"orders") if r["created_at"]<=cutoff}
    tracking=defaultdict(list)
    invoices=defaultdict(list)
    for r in sorted(records(con,"tracking"), key=lambda r:(r["event_at"],r["event_id"])):
        if r["event_at"]<=cutoff:
            tracking[r["order_id"]].append(r)
    for r in sorted(records(con,"invoices"),key=lambda r:(r["invoiced_at"],r["invoice_id"])):
        if r["invoiced_at"]<=cutoff:
            invoices[r["order_id"]].append(r)
    exceptions=[]
    eligible=[]
    def add(kind,oid,carrier,tier,amount,reason,record_id,when,basis):
        exceptions.append(dict(exception_id=f"{kind}|{oid}|{record_id}",type=kind,
              order_id=oid,carrier=carrier,tier=tier,impact_cents=int(amount),reason=reason,
              record_id=record_id,observed_at=when,basis=basis))
    for oid,order in sorted(orders.items()):
        events=tracking[oid]
        bills=invoices[oid]
        carrier,tier=order["carrier"],order["tier"]
        delivered=next((e for e in events if e["status"]=="Delivered"),None)
        latest=events[-1] if events else None
        active=order["status"]=="Active" and not order["duplicate_of"]
        due=order["promised_at"]
        if active and (delivered or cutoff>due):
            late=(delivered["event_at"]>due) if delivered else True
            eligible.append(dict(order_id=oid,carrier=carrier,tier=tier,breached=bool(late)))
            if late:
                amount=rounded(order["order_value_cents"],PENALTY_RATE[tier])
                actual=delivered["event_at"] if delivered else cutoff
                reason=f"Promised {due}; "+(f"delivered {actual}." if delivered else f"not delivered as of {actual}.")
                add(SLA,oid,carrier,tier,amount,reason,delivered["event_id"] if delivered else "open",actual,"Estimated SLA penalty")
        if active and not delivered and latest and latest["status"] in {"PickedUp","InTransit","Delayed","OutForDelivery"}:
            hours=(as_of-datetime.fromisoformat(latest["event_at"])).total_seconds()/3600
            if hours>48:
                add(STALL,oid,carrier,tier,STALL_COST,
                    f"Last tracking update {latest['event_at']}; {hours:.1f} hours without an update.",
                    latest["event_id"],latest["event_at"],"Estimated separate tracing labor")
        seen_charges=set()
        for invoice in bills:
            amount=invoice["amount_cents"]
            iid=invoice["invoice_id"]
            ref=invoice["charge_ref"]
            contract=order["contracted_rate_cents"]
            tolerance=max(100,rounded(contract,Decimal("0.01")))
            # Prioritized mutually exclusive treatments per invoice.
            if order["status"]=="Cancelled":
                impact,reason=amount,"Invoice for a cancelled shipment; expected charge $0.00."
            elif order["duplicate_of"]:
                impact,reason=amount,f"Invoice for duplicate shipment of {order['duplicate_of']}; expected charge $0.00."
            elif ref in seen_charges:
                impact,reason=amount,f"Repeated business charge reference {ref}; this later invoice should not be paid twice."
            elif amount-contract>tolerance:
                impact,reason=amount-contract,f"Invoiced {dollars(amount)} vs contracted {dollars(contract)}; difference exceeds {dollars(tolerance)} tolerance."
            else:
                impact,reason=0,""
            seen_charges.add(ref)
            if impact>0:
                add(BILL,oid,invoice["carrier"],tier,impact,reason,iid,invoice["invoiced_at"],"Ledger-based billing exposure")
        # One investigation cost per order, regardless of number of contradictions.
        conflicts=[]
        if delivered:
            contradictory=[e for e in events if e["event_at"]>delivered["event_at"] and e["status"]!="Delivered"]
            if contradictory:
                conflicts.append(f"Delivered {delivered['event_at']} then {contradictory[0]['status']} at {contradictory[0]['event_at']} ({contradictory[0]['event_id']})")
            if order["status"]=="Cancelled":
                conflicts.append(f"ERP cancelled but delivery recorded {delivered['event_at']}")
        mismatches=[r for r in events+bills if r["carrier"]!=carrier]
        if mismatches:
            conflicts.append(f"ERP carrier {carrier} differs from feed carrier {mismatches[0]['carrier']}")
        if conflicts:
            add(CONFLICT,oid,carrier,tier,CONFLICT_COST,"; ".join(conflicts),"status-conflict",
                latest["event_at"] if latest else cutoff,"Estimated data investigation labor")
    # Structurally valid orphans remain queryable; unknown ERP is a reconciliation problem.
    for oid in sorted((tracking.keys()|invoices.keys())-orders.keys()):
        for inv in invoices[oid]:
            add(CONFLICT,oid,inv["carrier"],"Unknown",inv["amount_cents"],
                "Invoice has no valid ERP order; hold entire amount pending verification.",
                inv["invoice_id"],inv["invoiced_at"],"Ledger-based orphan invoice exposure")
        # One separate tracing cost for unknown tracking order, not per webhook.
        if tracking[oid]:
            event=tracking[oid][-1]
            add(CONFLICT,oid,event["carrier"],"Unknown",CONFLICT_COST,
                "Tracking event has no valid ERP order.",event["event_id"],event["event_at"],
                "Estimated data investigation labor")
    return sorted(exceptions,key=lambda e:(-e["impact_cents"],e["exception_id"])),eligible


def breakdown(exceptions,key):
    totals=defaultdict(lambda:{"count":0,"impact_cents":0})
    for e in exceptions:
        x=totals[e[key]]; x["count"]+=1; x["impact_cents"]+=e["impact_cents"]
    return [{key:name,**values} for name,values in sorted(totals.items(),key=lambda p:(-p[1]["impact_cents"],p[0]))]


def summary(exceptions,eligible):
    breaches=sum(r["breached"] for r in eligible)
    return dict(total_cents=sum(e["impact_cents"] for e in exceptions),
                exceptions=len(exceptions),sla_breaches=breaches,sla_eligible=len(eligible),
                sla_rate=breaches/len(eligible) if eligible else None,
                overcharges=sum(e["type"]==BILL for e in exceptions),
                billing_exposure_cents=sum(e["impact_cents"] for e in exceptions if e["basis"].startswith("Ledger")),
                estimated_cents=sum(e["impact_cents"] for e in exceptions if e["basis"].startswith("Estimated")),
                by_type=breakdown(exceptions,"type"),by_carrier=breakdown(exceptions,"carrier"))


def diagnosis(con,e):
    data=evidence(con,e["order_id"])
    order=data["orders"][0] if data["orders"] else None
    bills=data["invoices"]
    lines=[f"{e['type']} | {e['order_id']} | {dollars(e['impact_cents'])}",
           f"Evidence: {e['reason']}",f"Observed UTC: {e['observed_at']}; reference: {e['record_id']}."]
    if order:
        lines.append(f"ERP promise {order['promised_at']}; tier {order['tier']}; carrier {order['carrier']}; contracted rate {dollars(order['contracted_rate_cents'])}.")
    else:
        lines.append("No valid ERP order: promised timestamp and contracted rate unavailable.")
    if bills:
        for b in sorted(bills,key=lambda b:b["invoice_id"]):
            contract=dollars(order["contracted_rate_cents"]) if order else "unavailable"
            lines.append(f"Invoice {b['invoice_id']} at {b['invoiced_at']}: {dollars(b['amount_cents'])} invoiced vs {contract} contracted.")
    else:
        lines.append("No invoice available for this order.")
    if data["tracking"]:
        last=max(data["tracking"],key=lambda t:(t["event_at"],t["event_id"]))
        lines.append(f"Most recent tracking event {last['event_id']}: {last['status']} at {last['event_at']}.")
    actions={SLA:"Ask dispatch and the carrier to confirm the missed handoff and review the delivery promise; cause is not proven by timestamps alone.",
             BILL:"Place the disputed amount on hold and ask the carrier to confirm the rate or reverse the invalid charge.",
             STALL:"Ask carrier dispatch for a location and ETA; investigate feed outage versus physical delay.",
             CONFLICT:"Verify the order mapping or contradictory status with ERP and carrier owners before releasing payment."}
    lines.append(f"Next step: {actions[e['type']]} Financial basis: {e['basis']}.")
    return "\n".join(lines)
