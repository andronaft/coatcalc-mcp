[![Listed in ToolIndex](https://toolindex.org/badges/coatcalc.svg)](https://toolindex.org/tools/coatcalc/)

# coatcalc-mcp

Floor coating math as an MCP server: how much epoxy or polyaspartic to buy for a floor, the cheapest mix of kit sizes,
whether a near miss could save a kit, the wet film gauge target, and whether the slab and air allow coating today
(dew point margin). Four read-only tools, no auth, nothing stored.

It is the calculation engine of the CoatCalc app by Dre Dev, ported from Dart to Python, and the same method as the
[epoxy coverage calculator](https://zhukovskyi.space/calculators/coating/epoxy-coverage-calculator.html).

## Tools

| Tool | Gives |
|---|---|
| `estimate_coating_material` | Liquid (gal, L), kits to buy, spread rate, cost, and the waste % or thickness that saves a kit when the order is just over a kit boundary |
| `cheapest_kit_mix` | Cheapest combination of several kit sizes holding at least the liquid needed |
| `check_coating_conditions` | Dew point, slab margin, GO / CAUTION / NO-GO (5 °F / 3 °C margin, slab ≥ 50 °F, RH ≤ 85 %) |
| `wet_film_target` | Wet gauge reading for a dry film thickness: dry ÷ solids by volume |

All tools: `readOnlyHint: true`, `destructiveHint: false`, `openWorldHint: false`.

## Run

```bash
pip install -r requirements.txt
python server.py            # streamable HTTP on http://127.0.0.1:8000/mcp
HOST=0.0.0.0 PORT=8000 python server.py
python -m unittest          # control values from the CoatCalc app's own tests
```

## Method

- 1 US gallon spread 1 mil thick covers 231 in³ / 0.001 in / 144 = 1,604.17 ft² at 100 % solids by volume.
- Liquid = area × coats × dry mils ÷ (1,604.17 × solids) × (1 + waste). Kits are rounded up.
- Dew point: Magnus formula with WMO constants (17.62, 243.12), within 0.1 °F of the US National Weather Service
  calculator in garage conditions.
- Margin above dew point: 5 °F / 3 °C, the practice in ASTM D3276 / ISO 8502-4 as quoted by DeFelsko.

Estimates only: the product's technical data sheet decides thickness, solids, temperature and humidity limits.

## Licence

MIT. Made by Andrii Zhukovskyi ([Dre Dev](https://zhukovskyi.space/)).
