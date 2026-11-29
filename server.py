"""CoatCalc for ChatGPT: a read-only MCP server for floor coating quantities (draft, not deployed).

Python MCP SDK 2.x (`mcp.server.mcpserver.MCPServer`). Run locally:
    pip install -r requirements.txt && python server.py      # http://127.0.0.1:8000/mcp
All tools are pure arithmetic on the user's numbers: nothing is stored, logged with the inputs, or sent anywhere.
"""
import os
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

import coatcalc_core as c

METHOD_URL = "https://zhukovskyi.space/calculators/coating/epoxy-coverage-calculator.html"
# Upper bounds on the inputs: far above any real floor, low enough that no call can exhaust the server.
MAX_AREA = 1e9
MAX_THICKNESS = 100_000
MIN_SOLIDS = 1
MIN_KIT = 0.01
TEMP_MIN, TEMP_MAX = -100, 200
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

server = MCPServer(
    name="coatcalc",
    title="CoatCalc: Floor Coating Math",
    version="0.1.0",
    website_url="https://zhukovskyi.space/apps/coatcalc/",
    instructions=(
        "Quantities for epoxy, polyaspartic and other floor coatings: liquid needed for a dry film thickness, "
        "how many kits to buy (and the cheapest mix of kit sizes), whether a near miss could save a kit, the wet "
        "film to aim for, and whether the slab and air allow coating today (dew point margin). Use the product's "
        "technical data sheet for solids by volume and thickness; if the user does not know them, ask, or say which "
        "typical value you assumed. Results are estimates; the manufacturer's data sheet decides."
    ),
)


def _sqft(area: float, unit: str) -> float:
    return area / c.SQM_PER_SQFT if unit == "m2" else area


def _mils(t: float, unit: str) -> float:
    return t / c.MICRONS_PER_MIL if unit == "microns" else t


def _gal(v: float, unit: str) -> float:
    return v / c.LITRES_PER_GALLON if unit == "litres" else v


class KitTipOut(BaseModel):
    over_by_gallons: float
    kit_saved_at_waste_percent: float | None = Field(description="Waste allowance that would fit one kit fewer; null if waste would have to be negative")
    kit_saved_at_thickness_mils: float


class MaterialEstimate(BaseModel):
    liquid_gallons: float
    liquid_litres: float
    kits_to_buy: int | None
    spread_rate_sqft_per_gallon: float
    spread_rate_m2_per_litre: float
    total_cost: float | None
    near_miss: KitTipOut | None = Field(description="Present when the order is just over a kit boundary")
    assumptions: str
    method: str


@server.tool(title="Estimate coating material and kits", annotations=READ_ONLY)
def estimate_coating_material(
    area: float = Field(gt=0, le=MAX_AREA, allow_inf_nan=False, description="Floor area to coat"),
    area_unit: Literal["ft2", "m2"] = "ft2",
    coats: int = Field(1, ge=1, le=10, description="Number of coats of this product"),
    dry_film_thickness: float = Field(gt=0, le=MAX_THICKNESS, allow_inf_nan=False,
                                     description="Dry film thickness per coat from the data sheet"),
    thickness_unit: Literal["mils", "microns"] = "mils",
    solids_percent: float = Field(ge=MIN_SOLIDS, le=100, allow_inf_nan=False,
                                 description="Solids by volume, % (100 for 100 % solids epoxy)"),
    waste_percent: float = Field(10, ge=0, le=100, allow_inf_nan=False,
                                 description="Allowance for mixing loss, roller, porosity"),
    kit_size: float | None = Field(None, ge=MIN_KIT, le=c.MAX_UNITS, allow_inf_nan=False, description="Volume of one kit"),
    kit_unit: Literal["gallons", "litres"] = "gallons",
    kit_price: float | None = Field(None, ge=0, le=c.MAX_PRICE, allow_inf_nan=False,
                                    description="Price of one kit, any currency"),
) -> MaterialEstimate:
    """Liquid coating needed for a floor at a given dry film thickness, the kits to buy and the spread rate.
    Also flags a near miss: when the order is just over a kit boundary, the waste % or thickness that saves a kit."""
    sqft = _sqft(area, area_unit) * coats
    mils = _mils(dry_film_thickness, thickness_unit)
    solids = solids_percent / 100
    waste = waste_percent / 100
    gal = c.gallons(sqft, mils, solids, waste)
    rate = c.sqft_per_gallon(mils, solids)
    kit_gal = _gal(kit_size, kit_unit) if kit_size else None
    n = c.kits(gal, kit_gal) if kit_gal else None
    tip = c.kit_tip(sqft, mils, solids, waste, kit_gal, kit_price or 0) if kit_gal else None
    return MaterialEstimate(
        liquid_gallons=round(gal, 2),
        liquid_litres=round(gal * c.LITRES_PER_GALLON, 1),
        kits_to_buy=n,
        spread_rate_sqft_per_gallon=round(rate, 1),
        spread_rate_m2_per_litre=round(rate * c.SQM_PER_SQFT / c.LITRES_PER_GALLON, 2),
        total_cost=round(n * kit_price, 2) if n is not None and kit_price else None,
        near_miss=KitTipOut(
            over_by_gallons=round(tip.over_gallons, 3),
            kit_saved_at_waste_percent=round(tip.max_waste * 100, 1) if tip.max_waste >= 0 else None,
            kit_saved_at_thickness_mils=round(tip.max_mils, 2),
        ) if tip else None,
        assumptions=f"{coats} coat(s), {solids_percent:g} % solids by volume, {waste_percent:g} % waste. "
                    "1 US gallon at 1 mil dry covers 1,604 ft² at 100 % solids.",
        method=METHOD_URL,
    )


class KitOption(BaseModel):
    size: float = Field(ge=MIN_KIT, le=c.MAX_UNITS, allow_inf_nan=False, description="Volume of the kit")
    price: float = Field(ge=0, le=c.MAX_PRICE, allow_inf_nan=False, description="Price of the kit")


class KitLine(BaseModel):
    size: float
    price: float
    count: int


class KitMix(BaseModel):
    lines: list[KitLine]
    total_volume: float
    total_cost: float
    unit: str


@server.tool(title="Cheapest mix of kit sizes", annotations=READ_ONLY)
def cheapest_kit_mix(
    needed: float = Field(gt=0, le=c.MAX_UNITS, allow_inf_nan=False, description="Liquid needed"),
    kits: list[KitOption] = Field(min_length=1, max_length=c.MAX_KIT_SIZES, description="Kit sizes on sale with their prices"),
    unit: Literal["gallons", "litres"] = "gallons",
) -> KitMix:
    """The cheapest combination of the kit sizes on sale that holds at least the liquid needed (to 0.01 of the unit)."""
    need_gal = _gal(needed, unit)
    sizes = [(_gal(k.size, unit), k.price) for k in kits]
    counts = c.cheapest_kits(need_gal, sizes, unit=_gal(1, unit))
    lines = [KitLine(size=k.size, price=k.price, count=n) for k, n in zip(kits, counts) if n]
    return KitMix(
        lines=lines,
        total_volume=round(sum(l.size * l.count for l in lines), 2),
        total_cost=round(sum(l.price * l.count for l in lines), 2),
        unit=unit,
    )


class Conditions(BaseModel):
    dew_point: float
    slab_above_dew_point: float
    required_margin: float
    verdict: Literal["GO", "NO-GO", "CAUTION"]
    reasons: list[str]
    unit: str


@server.tool(title="Check slab and air conditions", annotations=READ_ONLY)
def check_coating_conditions(
    air_temperature: float = Field(ge=TEMP_MIN, le=TEMP_MAX, allow_inf_nan=False),
    relative_humidity: float = Field(gt=0, le=100, allow_inf_nan=False, description="%"),
    slab_temperature: float = Field(ge=TEMP_MIN, le=TEMP_MAX, allow_inf_nan=False,
                                   description="Surface temperature of the slab (IR thermometer)"),
    unit: Literal["F", "C"] = "F",
) -> Conditions:
    """Dew point from air temperature and humidity, and whether the slab is warm enough above it to coat
    (at least 5 °F / 3 °C, ASTM D3276 practice), plus the usual epoxy limits: slab ≥ 50 °F, humidity ≤ 85 %."""
    air_f = air_temperature if unit == "F" else c.c_to_f(air_temperature)
    slab_f = slab_temperature if unit == "F" else c.c_to_f(slab_temperature)
    dew_f = c.dew_point_f(air_f, relative_humidity)
    margin_f = c.DEW_POINT_MARGIN_F if unit == "F" else c.DEW_POINT_MARGIN_C * 9 / 5
    reasons, verdict = [], "GO"
    if slab_f - dew_f < margin_f:
        verdict = "NO-GO"
        reasons.append("Slab is too close to the dew point: moisture can condense under or on the coating.")
    if slab_f < c.MIN_SLAB_F:
        verdict = "NO-GO" if verdict == "NO-GO" else "CAUTION"
        reasons.append("Slab is below 50 °F (10 °C), the usual epoxy minimum; some polyaspartics allow colder. Check the data sheet.")
    if relative_humidity > c.MAX_HUMIDITY:
        verdict = "NO-GO" if verdict == "NO-GO" else "CAUTION"
        reasons.append("Humidity is above 85 %, the usual epoxy maximum. Check the data sheet.")
    conv = (lambda f: f) if unit == "F" else c.f_to_c
    return Conditions(
        dew_point=round(conv(dew_f), 1),
        slab_above_dew_point=round(slab_f - dew_f if unit == "F" else (slab_f - dew_f) * 5 / 9, 1),
        required_margin=c.DEW_POINT_MARGIN_F if unit == "F" else c.DEW_POINT_MARGIN_C,
        verdict=verdict,
        reasons=reasons or ["Slab is far enough above the dew point and inside the usual limits."],
        unit=unit,
    )


class WetFilm(BaseModel):
    wet_film_target: float
    unit: str
    note: str


@server.tool(title="Wet film thickness to aim for", annotations=READ_ONLY)
def wet_film_target(
    dry_film_thickness: float = Field(gt=0, le=MAX_THICKNESS, allow_inf_nan=False),
    solids_percent: float = Field(ge=MIN_SOLIDS, le=100, allow_inf_nan=False, description="Solids by volume, %"),
    unit: Literal["mils", "microns"] = "mils",
) -> WetFilm:
    """The wet-film gauge reading that dries to the target thickness: wet = dry ÷ solids by volume."""
    return WetFilm(
        wet_film_target=round(c.wet_for_dry(dry_film_thickness, solids_percent / 100), 1),
        unit=unit,
        note="Read the wet film gauge right after rolling; within ±10 % of the target is on target.",
    )


# Plain-text routes next to /mcp: the OpenAI domain check and a health check for the proxy and uptime monitors.
from starlette.requests import Request
from starlette.responses import PlainTextResponse


@server.custom_route("/.well-known/openai-apps-challenge", methods=["GET"])
async def openai_apps_challenge(request: Request) -> PlainTextResponse:
    """The exact token from the OpenAI portal (env OPENAI_APPS_CHALLENGE), nothing else."""
    token = os.environ.get("OPENAI_APPS_CHALLENGE", "").strip()
    return PlainTextResponse(token, status_code=200 if token else 404)


@server.custom_route("/health", methods=["GET"])
async def health(request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")


def build_app():
    """PUBLIC_HOST (e.g. mcp.zhukovskyi.space) is the Host header the proxy passes; requests for other hosts are
    refused (DNS rebinding protection). Without it only localhost works."""
    from mcp.server.transport_security import TransportSecuritySettings

    port = os.environ.get("PORT", "8000")
    hosts = ["127.0.0.1", f"127.0.0.1:{port}", "localhost", f"localhost:{port}"]
    origins = ["https://chatgpt.com", "https://chat.openai.com", "https://platform.openai.com", "https://openai.com"]
    origins += [o.strip() for o in os.environ.get("EXTRA_ALLOWED_ORIGINS", "").split(",") if o.strip()]
    public = os.environ.get("PUBLIC_HOST", "").strip()
    if public:
        hosts.append(public)
        origins.append(f"https://{public}")
    security = TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origins)
    app = server.streamable_http_app(stateless_http=True, json_response=True, transport_security=security,
                                     host=os.environ.get("HOST", "127.0.0.1"))
    return NoStreamOnGet(app)


class NoStreamOnGet:
    """Stateless JSON server: no server-to-client stream, so GET /mcp answers 405 at once (the MCP spec allows this)
    instead of holding an open event stream that a browser or a health probe sees as a hang."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "GET" and scope["path"].rstrip("/") == "/mcp":
            await PlainTextResponse("MCP endpoint: send JSON-RPC with POST.", status_code=405,
                                    headers={"Allow": "POST"})(scope, receive, send)
            return
        await self.app(scope, receive, send)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(build_app(), host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")),
                proxy_headers=True, forwarded_allow_ips="127.0.0.1", access_log=True)
