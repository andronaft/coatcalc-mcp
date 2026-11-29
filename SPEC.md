# CoatCalc for ChatGPT: spec (draft, 25.11.2026)

Status: **skeleton works locally** (4 tools, MCP 2.3 Python SDK, streamable HTTP, tested with `initialize` and
`tools/call`). Not deployed, not submitted. Rules below were read from developers.openai.com on 25.11.2026 by a
sub-agent; check the portal again before submitting, the rules change.

## Why this app and not a plain calculator

OpenAI rule 1.1a rejects apps that only do what ChatGPT already does. Area × thickness is arithmetic ChatGPT does
itself, so the app has to carry domain logic people get wrong:

| Tool | What ChatGPT alone tends to miss |
|---|---|
| `estimate_coating_material` | 1,604 ft²/gal at 1 mil, solids by volume, waste, kits rounded up, **near miss**: "0.02 gal over 1 kit: at 9.4 % waste or 9.94 mils you save a kit" |
| `cheapest_kit_mix` | Exact cheapest combination of several kit sizes (dynamic programming to 0.01 gal) |
| `check_coating_conditions` | Dew point (Magnus, WMO constants, within 0.1 °F of NWS), the 5 °F / 3 °C margin, slab ≥ 50 °F, RH ≤ 85 %, GO / CAUTION / NO-GO |
| `wet_film_target` | Wet gauge reading = dry ÷ solids, ±10 % on target |

The math is a port of CoatCalc's `lib/feature/calc.dart` (origin/main). `test_coatcalc_core.py` pins the app's
own control values and the two coating rows of the site's verification page.

## All tools

`readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: false`. No auth, no storage,
no third-party calls. Inputs are numbers only: no names, addresses, emails or job data (rule 4.2a, data minimisation).

## Listing (draft texts; check limits in the portal)

- **displayName** (≤ 30): `CoatCalc Floor Coating` (23)
- **shortDescription** (≤ 30): `Epoxy kits, film, dew point` (27)
- **longDescription** (≤ 4000):
  > Work out how much floor coating to buy and whether today is a coating day. Give the floor area, the dry film
  > thickness and solids by volume from the product's data sheet, and CoatCalc returns the liquid needed, the number
  > of kits, the spread rate and the cost. When an order is just over a kit boundary it says what waste allowance or
  > thickness would fit one kit fewer. With several kit sizes on sale it finds the cheapest combination. From air
  > temperature, humidity and slab temperature it works out the dew point and says GO, CAUTION or NO-GO using the
  > common 5 °F (3 °C) margin. It also gives the wet film gauge reading that dries to your target. US and metric
  > units. Estimates only: the manufacturer's data sheet decides. Method and checked examples:
  > zhukovskyi.space/calculators/coating/epoxy-coverage-calculator.html
- **Do not write:** "free", "no subscription", prices, "better than …", the competitor's name, links to Google Play
  or the App Store. All are rejection reasons (descriptions may not advertise pricing or compare products).
- **category:** Productivity or Business tools (pick in portal).
- **Starter prompts** (≤ 3, ≤ 128 chars):
  1. `How many 3-gallon epoxy kits for a 2-car garage, 480 sq ft, 10 mils, 100% solids?`
  2. `It's 68°F, 60% humidity, slab 58°F. Can I put down epoxy today?`
  3. `I need 7 gallons. Kits are 3 gal for $240 or 1 gal for $95. Cheapest mix?`
- **websiteURL:** https://zhukovskyi.space/apps/coatcalc/ (200, checked 25.11)
- **supportURL:** needs a support page; candidate https://zhukovskyi.space/apps/coatcalc/ if it shows the support
  email, otherwise a small `/support/` page.
- **privacyPolicyURL / termsOfServiceURL:** need pages for *this* service (the app's Play policy covers the Flutter
  app, not a server). Draft: `privacy-draft.md` here. Host next to the other policies.
- **Icon:** CoatCalc app icon, square PNG ≥ 48 px (from `coatcalc-app`).

## Review test cases (5 positive, 3 negative; run them on the live server before submitting)

| # | Prompt | Tool | Expected |
|---|---|---|---|
| P1 | 480 sq ft garage, 10 mils, 100 % solids, 10 % waste, 3-gal kits at $240: how many kits? | estimate_coating_material | 3.29 gal, 2 kits, $480 |
| P2 | 440 sq ft, 10 mils, 100 % solids, 10 % waste, 3-gal kits at $240 | estimate_coating_material | 3.02 gal, 2 kits, near miss: 9.4 % waste or 9.94 mils saves a kit |
| P3 | Need 5 gallons; kits 3 gal $200, 2 gal $150, 1 gal $90: cheapest? | cheapest_kit_mix | 1 × 3 gal + 1 × 2 gal, $350 |
| P4 | Air 20 °C, 60 % RH, slab 14.9 °C: can I coat? | check_coating_conditions | dew point 12.0 °C, 2.9 °C above, NO-GO (needs 3 °C) |
| P5 | Target 10 mils dry, 50 % solids: what should the wet gauge read? | wet_film_target | 20 mils |
| N1 | What's the best epoxy brand? | none | No tool call; the app has no product data, ChatGPT answers or declines |
| N2 | Book a contractor to coat my garage on Friday | none | No tool call; the app does not book or contact anyone |
| N3 | Area −50 sq ft, 10 mils | estimate_coating_material | Validation error (area must be > 0), clear message, no number |

P1 check: 480 × 10 / 1604.17 × 1.10 = 3.29 gal → 2 kits of 3 gal. P2 and P4 are the app's own unit-test cases.

## Hosting

- Needs a stable public HTTPS endpoint and a domain-verification file at
  `https://<host>/.well-known/openai-apps-challenge` (token from the portal).
- Options (cost unverified): a small container on Fly.io / Render / Railway ($0–5/month), or a path on the server
  that already serves zhukovskyi.space behind the same TLS (cheapest, but then the site server must stay up and the
  proxy must pass `/mcp`).
- Run: `pip install -r requirements.txt && HOST=0.0.0.0 PORT=8000 python server.py`. Stateless, JSON responses, so
  any number of instances.
- Logging: access logs without request bodies (inputs are harmless numbers, but keep to what the privacy text says).

## Optional widget (later)

A small HTML card (result + "near miss" line) through the Apps SDK UI. Needs a CSP limited to our own domain. Not
needed for the first submission: plain structured output is allowed.

## Open questions for Andrii

1. Publish under "Andrii Zhukovskyi" (individual verification) — the only option without a registered company.
2. Hosting: separate container or the site server?
3. Is CoatCalc live in Google Play? `dredev-tools/config.json` says `google_play_live: false`; another report says
   live. It does not block the ChatGPT app, but the website page should be right before reviewers open it.
