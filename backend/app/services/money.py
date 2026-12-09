from decimal import ROUND_DOWN, Decimal

CENT = Decimal("0.01")
# Rounding a split in whole cents can leave a few paise of imbalance. Suggesting a payment of ₹0.01 is
# noise, so suggestions below this amount are skipped (the exact balances are still reported as-is).
DUST = Decimal("1.00")


def q(x: Decimal) -> Decimal:
    return x.quantize(CENT)


def allocate(total: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """Split `total` by `weights` in whole cents (largest-remainder). The parts always sum EXACTLY to total."""
    total_c = int((q(total) / CENT).to_integral_value())
    wsum = sum(weights)
    if wsum <= 0 or not weights:
        raise ValueError("weights must be positive")
    raw = [Decimal(total_c) * w / wsum for w in weights]
    base = [int(r.to_integral_value(rounding=ROUND_DOWN)) for r in raw]
    leftover = total_c - sum(base)
    order = sorted(range(len(raw)), key=lambda i: (raw[i] - base[i], -i), reverse=True)
    for i in order[:leftover]:
        base[i] += 1
    return [Decimal(b) * CENT for b in base]


def settle_suggestions(nets: dict[str, Decimal]) -> list[tuple[str, str, Decimal]]:
    """Greedy: who pays whom so everyone ends at zero. nets>0 => is owed, nets<0 => owes."""
    debtors = sorted(((k, -v) for k, v in nets.items() if v < 0), key=lambda x: x[1], reverse=True)
    creditors = sorted(((k, v) for k, v in nets.items() if v > 0), key=lambda x: x[1], reverse=True)
    out, i, j = [], 0, 0
    while i < len(debtors) and j < len(creditors):
        d, c = debtors[i], creditors[j]
        pay = min(d[1], c[1])
        if pay >= DUST:
            out.append((d[0], c[0], pay))
        debtors[i], creditors[j] = (d[0], d[1] - pay), (c[0], c[1] - pay)
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return out
