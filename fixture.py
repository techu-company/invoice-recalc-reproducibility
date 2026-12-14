"""Builds the Article 11 fixture and the timeline of one invoice.

2023-09-01  prices recorded: A 105, B 105 (10%), C 112, D 112 (8%)
2023-09-30  invoice INV-2309 issued with calculator V1 -> 470
2023-10-01  system switches to calculator V2 (assumed timeline: the tests call V1/V2 directly,
            no deployment switch is simulated)
2023-11-10  price of A corrected retroactively to 100, valid from 2023-09-01
"""
import json
import os
from pathlib import Path

import psycopg

from calculators import CALCULATORS

DB = os.environ["A11_DB"]  # a database made for this test; needs CREATE; touches schema a11 only
HERE = Path(__file__).parent

BILLING_DATE = "2023-09-30"
ISSUED_AT = "2023-09-30 18:00+09"
CORRECTED_AT = "2023-11-10 10:00+09"
NOW = "2026-12-14 10:00+09"

AS_OF = """
SELECT item, price, tax_rate FROM a11.unit_price
 WHERE valid_from <= %(day)s AND %(day)s < valid_to
   AND recorded_at <= %(known_at)s AND %(known_at)s < superseded_at
 ORDER BY item
"""


def connect():
    return psycopg.connect(dbname=DB, autocommit=True)


def lines_as_of(conn, known_at, day=BILLING_DATE):
    return [tuple(r) for r in conn.execute(AS_OF, {"day": day, "known_at": known_at})]


def build(conn):
    conn.execute((HERE / "schema.sql").read_text(encoding="utf-8"))
    for item, price, rate in [("A", 105, 10), ("B", 105, 10), ("C", 112, 8), ("D", 112, 8)]:
        conn.execute(
            "INSERT INTO a11.unit_price (item, price, tax_rate, valid_from, recorded_at)"
            " VALUES (%s, %s, %s, '2023-09-01', '2023-09-01 09:00+09')",
            (item, price, rate),
        )
    lines = lines_as_of(conn, ISSUED_AT)
    tax, total = CALCULATORS["V1"](lines)
    conn.execute(
        "INSERT INTO a11.invoice_issued VALUES ('INV-2309', %s, %s, 'V1', %s, %s, %s)",
        (BILLING_DATE, ISSUED_AT, json.dumps(lines), tax, total),
    )


def correct_price_retroactively(conn):
    """Bitemporal correction: close the old row in transaction time, insert the new one."""
    with conn.transaction():
        conn.execute(
            "UPDATE a11.unit_price SET superseded_at = %s"
            " WHERE item = 'A' AND superseded_at = 'infinity'",
            (CORRECTED_AT,),
        )
        conn.execute(
            "INSERT INTO a11.unit_price (item, price, tax_rate, valid_from, recorded_at)"
            " VALUES ('A', 100, 10, '2023-09-01', %s)",
            (CORRECTED_AT,),
        )


def issued(conn, invoice_no="INV-2309"):
    row = conn.execute(
        "SELECT calc_version, lines, tax_total, total FROM a11.invoice_issued WHERE invoice_no = %s",
        (invoice_no,),
    ).fetchone()
    version, lines, tax, total = row
    return version, [tuple(x) for x in lines], tax, total
