"""Create reproducible synthetic ERP, carrier and billing exports."""
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS_OF = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
CARRIERS = ("NorthStar", "BlueRoute", "MetroSwift")
FX = {"USD": Decimal("1"), "EUR": Decimal("1.10"), "GBP": Decimal("1.25"), "INR": Decimal("0.012")}


def date_text(dt, style):
    return [dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            dt.strftime("%d/%m/%Y %H:%M"),
            dt.strftime("%Y-%m-%d %H:%M:%S")][style % 3]


def generate():
    orders, events, invoices = [], [], []
    for i in range(1, 65):
        oid = f"SS-{i:04}"
        carrier = CARRIERS[(i-1) % 3]
        tier = "Enterprise" if i % 3 == 1 else "Standard"
        start = datetime(2026, 12, 1, 9, tzinfo=timezone.utc) + timedelta(days=(i*3) % 25)
        due = start + timedelta(days=2)
        if i % 11 == 0:
            start = AS_OF - timedelta(hours=100)
            due = start + timedelta(hours=60)
        status = "Cancelled" if i in (9, 33) else "Active"
        duplicate_of = "SS-0006" if i == 34 else ""
        rate = 140 + 15 * (i % 11)
        value = 900 + 100 * (i % 15)
        orders.append(dict(order_id=oid, carrier=carrier, tier=tier,
                           created_at=date_text(start,i), promised_at=date_text(due,i+1),
                           order_value=f"USD {value}.00", contracted_rate=f"USD {rate}.00",
                           status=status, duplicate_of=duplicate_of))
        states = [("PickedUp",start+timedelta(hours=2)),
                  ("InTransit",start+timedelta(hours=12))]
        if status == "Cancelled":
            states = [("PickedUp",start+timedelta(hours=2))] if i == 9 else states
        elif i % 11 == 0:
            states += [("Delayed",start+timedelta(hours=20))]
        else:
            delivered = due + timedelta(hours=18) if i % 5 == 0 else due-timedelta(hours=5)
            states += [("OutForDelivery",delivered-timedelta(hours=2)),("Delivered",delivered)]
        if i == 13:
            states.append(("InTransit",states[-1][1]+timedelta(hours=1)))
        for n,(state,ts) in enumerate(states,1):
            events.append(dict(event_id=f"EV-{i:04}-{n}",order_id=oid,status=state,
                               event_at=date_text(ts,i+n),carrier=carrier))
        charge = Decimal(rate + (90 if i % 7 == 0 else 0))
        if i % 4 == 0:
            amount = f"EUR {(charge/FX['EUR']).quantize(Decimal('0.01'))}"
        elif i % 4 == 1:
            amount = f"${charge:,.2f}"
        elif i % 4 == 2:
            amount = f"INR {(charge/FX['INR']).quantize(Decimal('0.01')):,.2f}"
        else:
            amount = f"USD {charge:.2f}"
        invoices.append(dict(invoice_id=f"INV-{i:04}",order_id=oid,carrier=carrier,
                             charge_ref=f"SHIP-{oid}",amount=amount,
                             invoiced_at=date_text(min(due+timedelta(hours=20), AS_OF),i),
                             refund_claim="USD 0.00"))
    # Exact repeats, duplicate business charge, unknown order, invalid fields, ID conflict.
    orders.append(dict(orders[2]))
    orders.append(dict(orders[4], order_id="SS-BAD-CARRIER", carrier=""))
    orders.append(dict(orders[5], order_id="SS-BAD-DATE", promised_at="not-a-date"))
    events.extend([dict(events[7]), dict(events[8]),
                   dict(event_id="EV-ORPHAN",order_id="SS-UNKNOWN",status="InTransit",
                        event_at="2026-12-28T08:00:00Z",carrier="BlueRoute"),
                   dict(event_id="EV-BAD",order_id="SS-0001",status="Flying",
                        event_at="2026-12-26T08:00:00Z",carrier="NorthStar")])
    invoices.extend([dict(invoices[2]),
                     dict(invoices[5], invoice_id="INV-DUP-0006", invoiced_at="2026-12-29T09:00:00Z"),
                     dict(invoice_id="INV-ORPHAN",order_id="SS-UNKNOWN",carrier="BlueRoute",
                          charge_ref="SHIP-UNKNOWN",amount="USD 385.50",
                          invoiced_at="2026-12-28T12:00:00Z",refund_claim="USD 0"),
                     dict(invoices[0],invoice_id="INV-BAD",amount="XYZ 99")])
    random.Random(42).shuffle(events)
    return {"orders":orders,"tracking":events,"invoices":invoices}


def write_data(destination=ROOT/"data"):
    destination.mkdir(parents=True,exist_ok=True)
    batch = generate()
    with (destination/"orders.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(batch["orders"][0]))
        w.writeheader(); w.writerows(batch["orders"])
    for name in ("tracking","invoices"):
        (destination/f"{name}.json").write_text(json.dumps(batch[name],indent=2)+"\n",encoding="utf-8")
    return {name:len(rows) for name,rows in batch.items()}


if __name__ == "__main__":
    print(write_data())
