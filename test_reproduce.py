"""E1-E3 for Article 11.
Warning: drops and recreates schema a11 in $A11_DB. Use a database made for this test."""
import psycopg
import pytest

import fixture as fx
from calculators import CALCULATORS


@pytest.fixture
def conn():
    with fx.connect() as c:
        fx.build(c)
        yield c


def test_e1_known_at_issue_vs_known_now(conn):
    fx.correct_price_retroactively(conn)
    old = fx.lines_as_of(conn, fx.ISSUED_AT)  # what the system knew when it issued the invoice
    now = fx.lines_as_of(conn, fx.NOW)        # what we believe today about the same billing date
    assert dict((i, p) for i, p, _ in old)["A"] == 105
    assert dict((i, p) for i, p, _ in now)["A"] == 100
    # the 2 x 2 matrix: input (known at issue / known now) x calculator (V1 / V2)
    assert CALCULATORS["V1"](old) == (36, 470)
    assert CALCULATORS["V2"](old) == (38, 472)
    assert CALCULATORS["V1"](now) == (36, 465)
    assert CALCULATORS["V2"](now) == (37, 466)


def test_e2_same_input_same_rule_different_calculator(conn):
    fx.correct_price_retroactively(conn)  # the master has changed since the invoice was issued
    version, lines, tax, total = fx.issued(conn)
    assert lines == fx.lines_as_of(conn, fx.ISSUED_AT)  # the input known at issue is still recoverable
    assert (tax, total) == (36, 470)
    assert CALCULATORS["V1"](lines) == (36, 470)  # the old logic still reproduces it
    assert CALCULATORS["V2"](lines) == (38, 472)  # today's logic does not


def test_e2_recalculate_with_recorded_version(conn):
    # Shows that the recorded version can still be called. The fixture issued the amount
    # with V1 itself, so this is not an independent check that V1 is correct.
    version, lines, tax, total = fx.issued(conn)
    assert CALCULATORS[version](lines) == (tax, total)


def test_e3_issued_record_survives_and_adjustment_is_separate(conn):
    fx.correct_price_retroactively(conn)  # master changed after issue
    assert fx.issued(conn)[2:] == (36, 470)  # the issued record does not depend on master or calculator

    with pytest.raises(psycopg.errors.RaiseException):
        conn.execute("UPDATE a11.invoice_issued SET total = 472 WHERE invoice_no = 'INV-2309'")
    with pytest.raises(psycopg.errors.RaiseException):
        conn.execute("DELETE FROM a11.invoice_issued WHERE invoice_no = 'INV-2309'")

    _, lines, _, issued_total = fx.issued(conn)
    tax, total = CALCULATORS["V2"](lines)
    recalc_id = conn.execute(
        "INSERT INTO a11.recalculation (invoice_no, basis, calc_version, tax_total, total, calculated_at)"
        " VALUES ('INV-2309', 'known_at_issue', 'V2', %s, %s, %s) RETURNING id",
        (tax, total, fx.NOW),
    ).fetchone()[0]

    # Hypothetical: IF the business approved recording the difference (approval happens outside
    # the DB), it is a new row next to the issued record. The UNIQUE constraint only blocks a second
    # row with the same (invoice_no, adjustment_key); it does not prove the adjustment is right.
    add = (
        "INSERT INTO a11.invoice_adjustment (invoice_no, recalculation_id, adjustment_key, amount, approved_at)"
        " VALUES ('INV-2309', %s, 'example-adjustment-1', %s, %s)"
    )
    conn.execute(add, (recalc_id, total - issued_total, fx.NOW))
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(add, (recalc_id, total - issued_total, fx.NOW))

    assert fx.issued(conn)[3] == 470
    assert conn.execute("SELECT amount FROM a11.invoice_adjustment").fetchall() == [(2,)]
