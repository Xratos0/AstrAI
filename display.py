"""Ölçülen değerlerin gösterimi: eksik ölçüm asla uydurma bir sayıyla doldurulmaz."""
import math

NOT_MEASURED = "ölçülmedi"


def to_float(value):
    """Sayıya çevirir; None/NaN/sayı olmayan değer için None döner."""
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(num) else num


def fmt_measure(value, spec=".2f", unit=""):
    """Biçimli değer + birim; None/NaN/eksik/sayı olmayan değer için 'ölçülmedi'."""
    num = to_float(value)
    if num is None:
        return NOT_MEASURED
    return f"{format(num, spec)}{unit}"
