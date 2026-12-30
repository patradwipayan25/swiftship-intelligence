import copy
from datetime import timedelta
import pytest
from src.pipeline import connect, ingest, load_batch, normalize, records, money
from src.reconcile import reconcile, summary, SLA, BILL, STALL, CONFLICT
from src.seed_data import AS_OF, generate
from src.report import emails

@pytest.fixture
def loaded():
    con=connect()
    ingest(con,load_batch())
    yield con
    con.close()


def test_seed_and_replay(loaded):
    before={t:records(loaded,t) for t in ("orders","tracking","invoices","raw_records","quarantine")}
    assert [len(before[t]) for t in ("orders","tracking","invoices","quarantine")]==[64,249,66,4]
    result=ingest(loaded,load_batch())
    assert result==dict(accepted=0,duplicate=0,quarantined=0,replayed=387)
    assert before=={t:records(loaded,t) for t in before}
    assert sum(r["occurrences"] for r in before["raw_records"])==387


def test_quarantine_reason_and_evidence(loaded):
    q={r["record_id"]:r for r in records(loaded,"quarantine")}
    assert "carrier: missing" in q["SS-BAD-CARRIER"]["reason"]
    assert "promised_at: unsupported date" in q["SS-BAD-DATE"]["reason"]
    assert "unsupported tracking status" in q["EV-BAD"]["reason"]
    assert "invalid amount/currency" in q["INV-BAD"]["reason"]
    assert all(r["raw_json"] for r in q.values())


def test_conflicting_id_retains_first(loaded):
    row=generate()["orders"][0]
    row["carrier"]="DifferentCarrier"
    result=ingest(loaded,{"orders":[row]})
    assert result["quarantined"]==1
    assert loaded.execute("SELECT carrier FROM orders WHERE order_id=?",(row["order_id"],)).fetchone()[0]=="NorthStar"
    assert "conflicting payload" in records(loaded,"quarantine")[-1]["reason"]


def test_mixed_formats_and_rounding():
    assert money({"x":"EUR 100.00"},"x")==11000
    assert money({"x":"INR 1,000.00"},"x")==1200
    assert money({"x":"USD 10.01"},"x")==1001
    assert money({"x":"EUR 0.05"},"x")==6
    with pytest.raises(ValueError,match="thousands"):
        money({"x":"USD 1,2"},"x")
    a=generate()["orders"][0]
    b=dict(a,created_at="2026-12-04T09:00:00Z")
    assert normalize("orders",a)==normalize("orders",b)


def test_alias_and_structural_validation():
    a=generate()["orders"][0]
    b=dict(a)
    b["delivery_deadline"]=b.pop("promised_at")
    assert normalize("orders",a)==normalize("orders",b)
    with pytest.raises(ValueError,match="expected an object"):
        normalize("tracking","bad")


def test_out_of_order_determinism():
    a=generate(); b=copy.deepcopy(a)
    b["tracking"].reverse()
    c1,c2=connect(),connect()
    ingest(c1,a);ingest(c2,b)
    assert reconcile(c1)==reconcile(c2)
    c1.close();c2.close()


def test_exact_baseline(loaded):
    ex,eligible=reconcile(loaded)
    s=summary(ex,eligible)
    assert s["total_cents"]==372050
    assert s["exceptions"]==35
    assert (s["sla_breaches"],s["sla_eligible"])==(15,61)
    assert s["overcharges"]==13
    assert s["billing_exposure_cents"]==199550
    assert s["estimated_cents"]==172500
    assert sum(r["impact_cents"] for r in s["by_type"])==s["total_cents"]
    assert sum(r["impact_cents"] for r in s["by_carrier"])==s["total_cents"]
    assert len({e["exception_id"] for e in ex})==len(ex)
    assert [e["impact_cents"] for e in ex]==sorted([e["impact_cents"] for e in ex],reverse=True)


def test_billing_cases(loaded):
    ex,_=reconcile(loaded)
    by_id={e["record_id"]:e for e in ex if e["type"]==BILL}
    assert by_id["INV-0007"]["impact_cents"]==9000
    assert by_id["INV-0009"]["impact_cents"]==27500
    assert by_id["INV-DUP-0006"]["impact_cents"]==23000
    assert "duplicate shipment" in by_id["INV-0034"]["reason"]
    assert "INV-0006" not in by_id
    assert "INV-0004" not in by_id # EUR rounding stays below tolerance


def test_orphans_and_status_conflict(loaded):
    ex,_=reconcile(loaded)
    conflicts=[e for e in ex if e["type"]==CONFLICT]
    assert {e["record_id"] for e in conflicts}=={"INV-ORPHAN","EV-ORPHAN","status-conflict"}
    assert next(e for e in conflicts if e["record_id"]=="INV-ORPHAN")["impact_cents"]==38550
    assert any(e["order_id"]=="SS-0013" and "then InTransit" in e["reason"] for e in conflicts)


def fixture_case():
    con=connect()
    order=generate()["orders"][0]
    order.update(order_id="TEST",tier="Enterprise",created_at="2026-12-25T00:00:00Z",
                 promised_at="2026-12-30T12:00:00Z",contracted_rate="USD 100",order_value="USD 1000")
    ingest(con,{"orders":[order]})
    return con,order


@pytest.mark.parametrize("amount,expected",[("USD 101.00",0),("USD 101.01",101),("USD 102.50",250)])
def test_billing_tolerance_boundary(amount,expected):
    con,o=fixture_case()
    invoice=dict(invoice_id="I",order_id="TEST",carrier=o["carrier"],charge_ref="CH",amount=amount,
                 invoiced_at="2026-12-29T12:00:00Z",refund_claim="USD 0")
    ingest(con,{"invoices":[invoice]})
    assert sum(e["impact_cents"] for e in reconcile(con)[0] if e["type"]==BILL)==expected
    con.close()


def test_sla_and_stall_strict_boundaries():
    con,o=fixture_case()
    ingest(con,{"tracking":[dict(event_id="E",order_id="TEST",status="InTransit",
                                event_at="2026-12-28T12:00:00Z",carrier=o["carrier"])]})
    ex,eligible=reconcile(con,AS_OF)
    assert not ex and not eligible
    ex,eligible=reconcile(con,AS_OF+timedelta(seconds=1))
    assert {e["type"] for e in ex}=={SLA,STALL}
    assert sum(e["impact_cents"] for e in ex)==12500
    assert eligible[0]["breached"]
    con.close()


def test_delivery_exactly_on_promise():
    con,o=fixture_case()
    ingest(con,{"tracking":[dict(event_id="E",order_id="TEST",status="Delivered",
                                event_at="2026-12-30T12:00:00Z",carrier=o["carrier"])]})
    ex,eligible=reconcile(con)
    assert ex==[] and not eligible[0]["breached"]
    con.close()


def test_email_values_come_from_db(loaded):
    ex,_=reconcile(loaded)
    carrier,customer=emails(loaded,ex)
    assert "INV-0009" in carrier and "SS-0009" in carrier and "$275.00" in carrier
    sla=next(e for e in ex if e["type"]==SLA)
    assert sla["order_id"] in customer
    assert sla["reason"] in customer


def test_no_eligible_orders():
    assert summary([],[])["sla_rate"] is None

def test_bad_file_and_extra_csv_fields(tmp_path):
    (tmp_path/"orders.csv").write_text("order_id,carrier\nX,C,extra\n")
    (tmp_path/"tracking.json").write_text('{"corrupt":')
    (tmp_path/"invoices.json").write_text("[]")
    con=connect()
    ingest(con,load_batch(tmp_path))
    q=records(con,"quarantine")
    assert len(q)==2
    assert "extra fields" in q[0]["reason"]
    assert "tracking.json" in q[1]["reason"]
    assert "corrupt" in q[1]["raw_json"]
    con.close()
