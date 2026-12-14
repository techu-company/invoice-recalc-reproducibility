"""Prints the numbers quoted in the article: E1 prices and the 2x2 recalculation matrix.
Warning: drops and recreates schema a11 in $A11_DB. Use a database made for this test."""
import fixture as fx
from calculators import CALCULATORS

with fx.connect() as conn:
    print(conn.execute("SELECT version()").fetchone()[0].split(" (")[0])
    fx.build(conn)
    print("issued INV-2309:", fx.issued(conn))
    fx.correct_price_retroactively(conn)
    for label, known_at in [("known at issue", fx.ISSUED_AT), ("known now", fx.NOW)]:
        lines = fx.lines_as_of(conn, known_at)
        print(f"\n{label} ({known_at}): {lines}")
        for v, calc in CALCULATORS.items():
            tax, total = calc(lines)
            print(f"  {v}: subtotal={total - tax} tax={tax} total={total}")
