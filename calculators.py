"""Two tax calculators of a hypothetical billing system (built by TECHU).

Both round down (truncate). Only the unit of rounding differs.
  V1: round each line, then sum            (old logic, before the switch to the invoice system)
  V2: sum per tax rate, round once per rate (NTA invoice Q&A, question 57)
A line is (item, price, tax_rate_percent). All amounts are positive integers.
"""


def calc_v1(lines):
    subtotal = sum(price for _, price, _ in lines)
    tax = sum(price * rate // 100 for _, price, rate in lines)
    return tax, subtotal + tax


def calc_v2(lines):
    subtotal = sum(price for _, price, _ in lines)
    per_rate = {}
    for _, price, rate in lines:
        per_rate[rate] = per_rate.get(rate, 0) + price
    tax = sum(amount * rate // 100 for rate, amount in per_rate.items())
    return tax, subtotal + tax


# Keeping old versions callable is what makes "recalculate with the old logic" possible.
CALCULATORS = {"V1": calc_v1, "V2": calc_v2}
