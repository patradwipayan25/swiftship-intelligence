"""SQLite ingestion with immutable raw evidence, validation and idempotency."""
import csv
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from .seed_data import FX, ROOT

TABLE_KEYS = {"orders":"order_id","tracking":"event_id","invoices":"invoice_id"}
STATUSES = {"PickedUp","InTransit","Delayed","OutForDelivery","Delivered"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
 order_id TEXT PRIMARY KEY, carrier TEXT NOT NULL,tier TEXT NOT NULL,
 created_at TEXT NOT NULL,promised_at TEXT NOT NULL,order_value_cents INTEGER NOT NULL,
 contracted_rate_cents INTEGER NOT NULL,status TEXT NOT NULL,duplicate_of TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tracking (
 event_id TEXT PRIMARY KEY,order_id TEXT NOT NULL,status TEXT NOT NULL,
 event_at TEXT NOT NULL,carrier TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invoices (
 invoice_id TEXT PRIMARY KEY,order_id TEXT NOT NULL,carrier TEXT NOT NULL,
 charge_ref TEXT NOT NULL,amount_cents INTEGER NOT NULL,invoiced_at TEXT NOT NULL,
 refund_claim_cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS raw_records (
 fingerprint TEXT PRIMARY KEY, source TEXT NOT NULL, raw_json TEXT NOT NULL,
 disposition TEXT NOT NULL, reason TEXT NOT NULL, occurrences INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS quarantine (
 fingerprint TEXT PRIMARY KEY REFERENCES raw_records(fingerprint),
 source TEXT NOT NULL, record_id TEXT NOT NULL, reason TEXT NOT NULL,raw_json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_tracking_order ON tracking(order_id,event_at);
CREATE INDEX IF NOT EXISTS ix_invoice_order ON invoices(order_id,invoiced_at);
"""


def connect(path=":memory:"):
    con=sqlite3.connect(path)
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    return con


def canonical_json(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"))


def require(row,key):
    value=row.get(key)
    if not isinstance(value,str) or not value.strip():
        raise ValueError(f"{key}: missing or blank")
    return value.strip()


def timestamp(row,key):
    value=require(row,key)
    for fmt in ("%Y-%m-%dT%H:%M:%SZ","%d/%m/%Y %H:%M","%Y-%m-%d %H:%M:%S"):
        try:
            dt=datetime.strptime(value,fmt).replace(tzinfo=timezone.utc)
            return dt.isoformat(timespec="seconds")
        except ValueError:
            continue
    # ISO timestamps with explicit offset are also accepted.
    try:
        dt=datetime.fromisoformat(value)
        if dt.tzinfo is not None:
            return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError:
        pass
    raise ValueError(f"{key}: unsupported date {value!r}")


def money(row,key):
    value=require(row,key)
    match=re.fullmatch(r"(USD|EUR|GBP|INR|\$|€|£|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",value)
    if not match:
        raise ValueError(f"{key}: invalid amount/currency {value!r}")
    currency,number=match.groups()
    currency={"$":"USD","€":"EUR","£":"GBP","₹":"INR"}.get(currency,currency)
    if "," in number and not re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,2})?",number):
        raise ValueError(f"{key}: invalid thousands separators {value!r}")
    try:
        cents=int((Decimal(number.replace(",",""))*FX[currency]*100).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
    except (InvalidOperation,OverflowError,ValueError) as exc:
        raise ValueError(f"{key}: invalid numeric value") from exc
    if cents>10**12:
        raise ValueError(f"{key}: exceeds supported amount")
    return cents


def normalize(source,row):
    if not isinstance(row,dict):
        raise ValueError("record: expected an object")
    # An explicit alias, useful for documented schema drift; don't silently guess other fields.
    row=dict(row)
    if "_source_error" in row:
        raise ValueError(row["_source_error"])
    if "__extra_fields__" in row:
        raise ValueError("CSV record: extra fields beyond header")
    if source=="orders" and "promised_at" not in row and "delivery_deadline" in row:
        row["promised_at"]=row["delivery_deadline"]
    carrier=require(row,"carrier")
    oid=require(row,"order_id")
    if source=="orders":
        tier=require(row,"tier")
        status=require(row,"status")
        if tier not in {"Enterprise","Standard"}:
            raise ValueError(f"tier: unsupported {tier!r}")
        if status not in {"Active","Cancelled"}:
            raise ValueError(f"status: unsupported ERP status {status!r}")
        created=timestamp(row,"created_at")
        promised=timestamp(row,"promised_at")
        if promised<created:
            raise ValueError("promised_at: earlier than created_at")
        duplicate=row.get("duplicate_of","")
        if not isinstance(duplicate,str) or duplicate==oid:
            raise ValueError("duplicate_of: invalid reference")
        return dict(order_id=oid,carrier=carrier,tier=tier,created_at=created,promised_at=promised,
                    order_value_cents=money(row,"order_value"),contracted_rate_cents=money(row,"contracted_rate"),
                    status=status,duplicate_of=duplicate.strip())
    if source=="tracking":
        status=require(row,"status")
        if status not in STATUSES:
            raise ValueError(f"status: unsupported tracking status {status!r}")
        return dict(event_id=require(row,"event_id"),order_id=oid,status=status,
                    event_at=timestamp(row,"event_at"),carrier=carrier)
    if source=="invoices":
        return dict(invoice_id=require(row,"invoice_id"),order_id=oid,carrier=carrier,
                    charge_ref=require(row,"charge_ref"),amount_cents=money(row,"amount"),
                    invoiced_at=timestamp(row,"invoiced_at"),refund_claim_cents=money(row,"refund_claim"))
    raise ValueError("unknown source")


def load_batch(folder=ROOT/"data"):
    # Preserve unreadable whole-file content as a quarantine record rather than silently dropping it.
    batch={}
    for source,filename in (("orders","orders.csv"),("tracking","tracking.json"),("invoices","invoices.json")):
        path=folder/filename
        raw=""
        try:
            raw=path.read_text(encoding="utf-8")
            if source=="orders":
                reader=csv.DictReader(raw.splitlines(keepends=True),restkey="__extra_fields__",strict=True)
                if not reader.fieldnames or "order_id" not in reader.fieldnames:
                    raise ValueError("CSV header missing order_id")
                if len(set(reader.fieldnames))!=len(reader.fieldnames):
                    raise ValueError("CSV header has duplicate columns")
                batch[source]=list(reader)
            else:
                parsed=json.loads(raw)
                if not isinstance(parsed,list):
                    raise ValueError("JSON export must contain a list of records")
                batch[source]=parsed
        except (OSError, UnicodeError, csv.Error, ValueError) as exc:
            batch[source]=[{"_source_error":f"{filename}: {exc}","raw_file":raw}]
    return batch


def ingest(con,batch):
    """One transaction per batch. Exact replay is a no-op including quarantine."""
    counts={"accepted":0,"duplicate":0,"quarantined":0,"replayed":0}
    with con:
        for source,key in TABLE_KEYS.items():
            rows=batch.get(source,[])
            # Count identical rows inside the input, and retain that count on first import.
            groups={}
            for row in rows:
                raw=canonical_json(row)
                fingerprint=hashlib.sha256((source+"\n"+raw).encode()).hexdigest()
                if fingerprint not in groups:
                    groups[fingerprint]=[row,raw,0]
                groups[fingerprint][2]+=1
            for fp,(row,raw,occurrences) in groups.items():
                if con.execute("SELECT 1 FROM raw_records WHERE fingerprint=?",(fp,)).fetchone():
                    counts["replayed"]+=occurrences
                    continue
                reason=""
                try:
                    parsed=normalize(source,row)
                    existing=con.execute(f"SELECT * FROM {source} WHERE {key}=?",(parsed[key],)).fetchone()
                    if existing:
                        if dict(existing)==parsed:
                            disposition="duplicate"
                            reason=f"{key}: identical normalized record"
                        else:
                            raise ValueError(f"{key}: conflicting payload for {parsed[key]}; first accepted record retained")
                    else:
                        cols=list(parsed)
                        con.execute(f"INSERT INTO {source} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",tuple(parsed.values()))
                        disposition="accepted"
                except (ValueError,TypeError) as exc:
                    disposition="quarantined"; reason=str(exc)
                con.execute("INSERT INTO raw_records VALUES(?,?,?,?,?,?)",(fp,source,raw,disposition,reason,occurrences))
                if disposition=="quarantined":
                    record_id=str(row.get(key,"<missing>")) if isinstance(row,dict) else "<missing>"
                    con.execute("INSERT INTO quarantine VALUES(?,?,?,?,?)",(fp,source,record_id,reason,raw))
                counts[disposition]+=1
                counts["duplicate"]+=occurrences-1
    return counts


def records(con,table):
    # Table identifiers are controlled by callers, not user input.
    if table not in {*TABLE_KEYS,"raw_records","quarantine"}:
        raise ValueError("unknown table")
    return [dict(row) for row in con.execute(f"SELECT * FROM {table}")]


def evidence(con,order_id):
    return {s:[dict(row) for row in con.execute(f"SELECT * FROM {s} WHERE order_id=?",(order_id,))]
            for s in TABLE_KEYS}
