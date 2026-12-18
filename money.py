from calendar import monthrange


def rounded(n, d):
    return (2 * n + d) // (2 * d)


def fee(amount, bps):
    return rounded(amount * bps, 10000)


def split(total, weights):
    denominator = sum(weights.values())
    if not denominator and not total:
        return dict.fromkeys(weights, 0)
    parts = {k: total * w // denominator for k, w in weights.items()}
    order = sorted(weights, key=lambda k: (-(total * weights[k] % denominator), k))
    for key in order[: total - sum(parts.values())]:
        parts[key] += 1
    assert sum(parts.values()) == total
    return parts


def add_months(day, months):
    year, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return day.replace(
        year=year, month=m + 1, day=min(day.day, monthrange(year, m + 1)[1])
    )
