"""Floor coating math, a line-for-line port of CoatCalc's lib/feature/calc.dart (origin/main, 2026-11-25).

US units inside: ft², mils, US gallons, °F. Keep in step with calc.dart and with
zhukovskyi.space/calculators/coating/epoxy-coverage-calculator.html.
"""
import math
import threading
from dataclasses import dataclass

SQFT_PER_GALLON_AT_ONE_MIL = 231 / 0.144  # 1 US gal (231 in³) spread 0.001 in thick = 1604.17 ft²
SQM_PER_SQFT = 0.09290304
LITRES_PER_GALLON = 3.785411784
MICRONS_PER_MIL = 25.4
DEW_POINT_MARGIN_F = 5.0   # ASTM D3276 / ISO 8502-4 as quoted by DeFelsko (read 21.11.2026)
DEW_POINT_MARGIN_C = 3.0   # what metric data sheets ask for (5.4 °F)
MIN_SLAB_F = 50.0          # typical epoxy TDS lower limit
MAX_HUMIDITY = 85.0        # typical epoxy TDS upper limit

# Bounds of the kit mix search: it allocates and walks one cell per hundredth of a unit of liquid needed.
MAX_UNITS = 10_000         # gallons or litres, for the need and for one kit
MAX_STEPS = MAX_UNITS * 100
MAX_KIT_SIZES = 6
MAX_PRICE = 1e9
_kit_search = threading.Lock()  # one table of up to MAX_STEPS cells in memory at a time


def gallons(sqft: float, mils: float, solids: float, waste: float = 0) -> float:
    if sqft <= 0 or mils <= 0 or solids <= 0:
        return 0.0
    return sqft * mils / (SQFT_PER_GALLON_AT_ONE_MIL * solids) * (1 + waste)


def sqft_per_gallon(mils: float, solids: float) -> float:
    return 0.0 if mils <= 0 else SQFT_PER_GALLON_AT_ONE_MIL * solids / mils


def kits(gal: float, kit_gallons: float) -> int:
    return 0 if gal <= 0 or kit_gallons <= 0 else math.ceil(gal / kit_gallons - 1e-9)


@dataclass
class KitTip:
    over_gallons: float
    saving: float
    max_waste: float   # waste allowance (0–1) that fits one kit fewer; may be negative
    max_mils: float    # thickness that fits one kit fewer at the same waste


def kit_tip(sqft, mils, solids, waste, kit_gallons, kit_price):
    need = gallons(sqft, mils, solids, waste)
    n = kits(need, kit_gallons)
    if n < 2:
        return None
    fewer = (n - 1) * kit_gallons
    over = need - fewer
    if over > kit_gallons * 0.15:
        return None
    bare = gallons(sqft, mils, solids)
    return KitTip(over_gallons=over, saving=kit_price, max_waste=fewer / bare - 1, max_mils=mils * fewer / need)


def cheapest_kits(need: float, sizes: list[tuple[float, float]], unit: float = 1.0) -> list[int]:
    """Cheapest mix of (gallons, price) kit sizes holding at least `need` gallons.

    Worked out to the hundredth of the user's unit, `unit` gallons each (1 for gallons, 1 / 3.785... for litres).
    Counting in gallons for litres rounded each size and the need apart, so 2 x 10 L (528 hundredths of a gallon)
    fell short of 20 L (529) and a dearer mix was picked.
    """
    if not 1 <= len(sizes) <= MAX_KIT_SIZES:
        raise ValueError(f"Give 1 to {MAX_KIT_SIZES} kit sizes.")
    if not (math.isfinite(unit) and unit > 0 and math.isfinite(need)):
        raise ValueError("The amount needed must be a finite number.")
    for g, price in sizes:
        if not 0 <= g / unit <= MAX_UNITS + 1e-6:  # also false for nan and inf
            raise ValueError(f"Kit sizes must be between 0 and {MAX_UNITS}.")
        if not 0 <= price <= MAX_PRICE:
            raise ValueError(f"Kit prices must be between 0 and {MAX_PRICE:g}.")
    counts = [0] * len(sizes)
    if need <= 0:
        return counts
    hundredths = need / unit * 100 - 1e-6
    if not hundredths <= MAX_STEPS:
        raise ValueError(f"The amount needed must be at most {MAX_UNITS}.")
    n = math.ceil(hundredths)
    steps = [round(g / unit * 100) for g, _ in sizes]
    if n <= 0:
        return counts
    if not any(s > 0 for s in steps):
        raise ValueError("Every kit size is too small: at least one must be 0.01 or more.")
    with _kit_search:
        return _search(n, steps, sizes, counts)


def _search(n: int, steps: list[int], sizes: list[tuple[float, float]], counts: list[int]) -> list[int]:
    cost = [math.inf] * (n + 1)
    cost[0] = 0.0
    pick = [-1] * (n + 1)
    for c in range(1, n + 1):
        for i, (_, price) in enumerate(sizes):
            if steps[i] <= 0:
                continue
            prev = max(0, c - steps[i])
            v = cost[prev] + price
            if v < cost[c] - 1e-9:  # on a tie the size listed first wins
                cost[c] = v
                pick[c] = i
    c = n
    while c > 0:
        i = pick[c]
        if i < 0:  # no size reached this amount; never loop on it
            raise ValueError("No mix of these kits covers the amount needed.")
        counts[i] += 1
        c -= steps[i]
    return counts


def f_to_c(f: float) -> float:
    return (f - 32) * 5 / 9


def c_to_f(c: float) -> float:
    return c * 9 / 5 + 32


def dew_point_f(air_f: float, humidity: float) -> float:
    """Magnus formula, WMO constants (17.62, 243.12); within 0.1 °F of the NWS calculator in garage conditions."""
    t = f_to_c(air_f)
    rh = min(max(humidity, 1), 100) / 100
    b, c = 17.62, 243.12
    gamma = math.log(rh) + b * t / (c + t)
    return c_to_f(c * gamma / (b - gamma))


def dry_from_wet(wet: float, solids: float) -> float:
    return 0.0 if wet <= 0 or solids <= 0 else wet * solids


def wet_for_dry(dry: float, solids: float) -> float:
    return 0.0 if dry <= 0 or solids <= 0 else dry / solids
