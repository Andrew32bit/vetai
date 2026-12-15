"""Compare only exact numeric results with two explicit bounds from the same row."""
import re
from decimal import Decimal

_NUMBER = r"[+-]?\d+(?:[.,]\d+)?"
_RANGE = re.compile(rf"({_NUMBER})\s*[-–—…]\s*({_NUMBER})")


def _number(value):
    return Decimal(value.replace(",", "."))


def read_rows(rows, language):
    values, outside = {}, []
    for row in rows:
        if not isinstance(row, dict):
            continue
        def field(name):
            value = row.get(name)
            return str(value).strip() if isinstance(value, (str, int, float)) else ""

        name, result, unit, reference = map(field, ("name", "value", "unit", "reference"))
        if not name or not result:
            continue
        # Keep duplicate measurements in their original order.
        key, index = name, 1
        while key in values:
            index += 1
            key = f"{name} ({index})"
        label = "ref." if language == "en" else "интервал"
        values[key] = (result + " " + unit).strip()
        if reference:
            values[key] += f" ({label} {reference})"
        bounds = _RANGE.fullmatch(reference)
        if not bounds or not re.fullmatch(_NUMBER, result):
            continue
        low, high = map(_number, bounds.groups())
        measured = _number(result)
        if low >= high or low <= measured <= high:
            continue
        if language == "en":
            direction = "below" if measured < low else "above"
        else:
            direction = "ниже" if measured < low else "выше"
        outside.append(f"{key} — {result} {unit} {direction} {reference}")
    return values, outside
