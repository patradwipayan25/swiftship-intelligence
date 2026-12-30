"""Streamlit front door: no external APIs, credentials, or local data uploads."""
import pandas as pd
import streamlit as st
from src.pipeline import connect, ingest, load_batch, records, evidence
from src.reconcile import reconcile, summary, diagnosis, dollars, FIXES
from src.report import emails
from src.seed_data import AS_OF

st.set_page_config(page_title="SwiftShip | Revenue Recovery",page_icon="📦",layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 2.1rem; padding-bottom: 3rem; max-width: 1450px;}
[data-testid="stMetric"] {border:1px solid rgba(128,145,170,.24); border-radius:14px; padding:16px 18px;}
[data-testid="stMetricValue"] {font-weight: 700; letter-spacing:-.04em;}
[data-testid="stSidebar"] {border-right:1px solid rgba(128,145,170,.2);}
</style>
""",unsafe_allow_html=True)


con=connect()
first=ingest(con,load_batch())
exceptions,eligible=reconcile(con)
quarantine=records(con,"quarantine")
all_orders=records(con,"orders")
carrier_options=sorted({r["carrier"] for r in all_orders+exceptions})
tier_options=["Enterprise","Standard","Unknown"]
type_options=list(FIXES)

with st.sidebar:
    st.title("SwiftShip")
    st.caption("Revenue recovery • synthetic demo")
    st.header("Filters")
    carriers=st.multiselect("Carrier",carrier_options,default=carrier_options)
    tiers=st.multiselect("Customer tier",tier_options,default=tier_options)
    types=st.multiselect("Exception type",type_options,default=type_options)
    st.divider()
    st.caption("Snapshot (UTC)")
    st.write(AS_OF.strftime("%d %b %Y · %H:%M"))
    st.caption("Filters apply to exception totals. SLA rate uses eligible orders matching carrier/tier, independent of exception type. Quarantine is global.")

filtered=[e for e in exceptions if e["carrier"] in carriers and e["tier"] in tiers and e["type"] in types]
eligible_filtered=[r for r in eligible if r["carrier"] in carriers and r["tier"] in tiers]
metrics=summary(filtered,eligible_filtered)

st.title("Revenue recovery")
st.caption("Reconcile ERP, carrier tracking and billing • USD • December 2026 synthetic snapshot")
m1,m2,m3,m4=st.columns(4)
m1.metric("Total at risk",dollars(metrics["total_cents"]),help="Ledger exposure plus modeled SLA penalties and separate operations labor; not confirmed cash loss.")
m2.metric("SLA breach rate",f"{metrics['sla_rate']:.1%}" if metrics["sla_rate"] is not None else "N/A",
          help=f"{metrics['sla_breaches']} breaches / {metrics['sla_eligible']} eligible orders")
m3.metric("Overcharges found",metrics["overcharges"])
m4.metric("Quarantined records",len(quarantine),help="Global count of structurally invalid or conflicting records, including those without an assigned carrier or tier.")
st.info(f"Ledger-based exposure: {dollars(metrics['billing_exposure_cents'])} · Modeled penalty / labor exposure: {dollars(metrics['estimated_cents'])}. No savings are confirmed.")

left,right=st.columns(2)
for box,key,title in ((left,"type","Exposure by exception"),(right,"carrier","Exposure by carrier")):
    with box:
        st.subheader(title)
        rows=metrics["by_type" if key=="type" else "by_carrier"]
        if rows:
            frame=pd.DataFrame([{key:r[key],"USD":r["impact_cents"]/100} for r in rows])
            st.bar_chart(frame,x=key,y="USD",horizontal=True,sort="-USD",color="#168777")
        else:
            st.caption("No matching exceptions.")

st.subheader("Highest-value fixes")
if metrics["by_type"]:
    st.dataframe(pd.DataFrame([{"Priority":i,"Fix":FIXES[r["type"]],"Exceptions":r["count"],"At risk (USD)":r["impact_cents"]/100}
              for i,r in enumerate(metrics["by_type"][:3],1)]),hide_index=True,width="stretch",
              column_config={"At risk (USD)":st.column_config.NumberColumn(format="dollar")})
else:
    st.caption("No fixes in this filter selection.")

st.subheader("Exception worklist")
st.caption("Select a row to inspect source records and the exact financial reasoning.")
if filtered:
    work=pd.DataFrame([{"Order":e["order_id"],"Exception":e["type"],"Carrier":e["carrier"],"Tier":e["tier"],
                       "At risk (USD)":e["impact_cents"]/100,"Reference":e["record_id"]} for e in filtered])
    selection=st.dataframe(work,hide_index=True,width="stretch",key="exception_table",on_select="rerun",
                           selection_mode="single-row",column_config={"At risk (USD)":st.column_config.NumberColumn(format="dollar")})
    # Dropdown is an accessible fallback for keyboard/mobile navigation.
    chosen=selection.selection.rows[0] if selection.selection.rows and selection.selection.rows[0]<len(filtered) else None
    default_index=chosen if chosen is not None else 0
    exception_id=st.selectbox("Inspect exception",options=[e["exception_id"] for e in filtered],
        index=default_index,key=f"details_{chosen}_{','.join(carriers)}_{','.join(tiers)}_{','.join(types)}",
        format_func=lambda eid: next(f"{e['order_id']} · {e['type']} · {dollars(e['impact_cents'])} · {e['record_id']}" for e in filtered if e["exception_id"]==eid))
    selected=next(e for e in filtered if e["exception_id"]==exception_id)
    # If a table row was clicked, the freshly keyed select box defaults to it.
    st.markdown("**Diagnosis and recommended action**")
    st.text(diagnosis(con,selected))
    sources=evidence(con,selected["order_id"])
    cols=st.columns(3)
    for col,source,title in zip(cols,["orders","tracking","invoices"],["ERP order","Carrier tracking","Billing ledger"]):
        with col:
            st.markdown(f"**{title}**")
            rows=sources[source]
            if rows:
                display=pd.DataFrame(sorted(rows,key=lambda r:r.get("event_at",r.get("invoiced_at",""))))
                for c in list(display.columns):
                    if c.endswith("_cents"):
                        display[c.replace("_cents","_USD")]=display.pop(c)/100
                st.dataframe(display,hide_index=True,width="stretch")
            else:
                st.warning("No matching valid source record.")
    download=pd.DataFrame(filtered).to_csv(index=False)
    st.download_button("Export filtered exceptions (CSV)",download,"exceptions.csv","text/csv")
else:
    st.warning("No matching exceptions. Change the filters to inspect records.")

with st.expander("Data quality and quarantine"):
    st.write(f"Accepted: {first['accepted']} • Exact/normalized duplicates: {first['duplicate']} • Quarantined: {first['quarantined']}")
    st.caption("Structurally valid orphan records stay in their source tables for reconciliation; invalid rows retain raw JSON and exact reasons in quarantine.")
    st.dataframe(pd.DataFrame(quarantine)[["source","record_id","reason","raw_json"]],hide_index=True,width="stretch")
    st.download_button("Download quarantine CSV",pd.DataFrame(quarantine).to_csv(index=False),"quarantine.csv","text/csv")
    if st.button("Replay same batch (idempotency check)"):
        st.json(ingest(con,load_batch()))
with st.expander("Customer communications"):
    st.caption("Drafts are for the unfiltered snapshot. Review before sending; no email is sent by this app.")
    carrier_email,customer_email=emails(con,exceptions)
    tab1,tab2=st.tabs(["Carrier dispute","Customer update"])
    for tab,name,content in ((tab1,"carrier_dispute.md",carrier_email),(tab2,"customer_update.md",customer_email)):
        with tab:
            st.text(content)
            st.download_button(f"Download {name}",content,name,"text/markdown")
with st.expander("Calculation assumptions"):
    st.markdown("""
- ERP active, non-duplicate orders only for SLA and stalls. SLA overdue if delivered after promise, or undelivered past promise.
- Enterprise penalty 10% of order value; Standard 5%. These are **synthetic assumptions**, not actual contractual terms.
- Fixed demo exchange rates: USD 1, EUR 1.10, GBP 1.25, INR 0.012 USD per unit. Use decimal arithmetic, round to USD cents.
- Billing tolerance is the greater of $1 or 1% of contracted charge. If exceeded, count full difference. Cancelled/duplicate shipment or repeated charge: entire invoice.
- Stalled active shipment: more than 48 hours without an update, no delivery recorded; $25 estimated tracing labor. Orphan/conflict investigation: $15 estimated labor per affected order; orphan invoices also held at face value.
- Refund claims are retained as evidence, not added to the total; may overlap with SLA compensation. No real invoices, claims, actual savings or live integrations are implied.
""")
con.close()
