from decimal import ROUND_FLOOR, Decimal


def diff_coeff(diff: int, is_sc: bool) -> int:
    if is_sc:
        if diff <= 8:
            return diff + 22
        else:
            return (diff - 8) * 2 + 30
    else:
        return diff * 2

def djpower_pp(coeff: int) -> Decimal:
    return coeff * Decimal('2.22') + Decimal('2.31')

def cut_digits(num: Decimal, digit: int) -> Decimal:
    return num.quantize(Decimal(f'0.{"0" * (digit - 1)}1'), rounding=ROUND_FLOOR)
