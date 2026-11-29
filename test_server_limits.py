"""The tools refuse oversized, non-finite and impossible inputs. Needs the packages in requirements.txt."""
import asyncio
import importlib.util
import unittest

HAVE_MCP = importlib.util.find_spec("mcp") is not None


@unittest.skipUnless(HAVE_MCP, "mcp is not installed")
class ServerLimits(unittest.TestCase):
    def call(self, tool, args):
        """(ok, structured result or error text) as a client would get it."""
        from mcp import Client

        import server

        async def run():
            async with Client(server.server) as client:
                return await client.call_tool(tool, args)

        r = asyncio.run(run())
        return (not r.is_error, r.structured_content if not r.is_error else r.content[0].text)

    def refused(self, tool, args):
        ok, out = self.call(tool, args)
        self.assertFalse(ok, f"{tool} accepted {args}: {out}")

    def test_kit_mix(self):
        kit = {"size": 3, "price": 200}
        ok, out = self.call("cheapest_kit_mix", {"needed": 6, "kits": [kit]})
        self.assertTrue(ok, out)
        self.assertEqual(out["total_cost"], 400)
        for needed in (1e9, 10_001, float("inf"), float("nan"), "inf"):
            self.refused("cheapest_kit_mix", {"needed": needed, "kits": [kit]})
        for bad in ({"size": 3, "price": float("inf")}, {"size": 3, "price": "inf"}, {"size": 3, "price": 1e10},
                    {"size": 0.001, "price": 1}, {"size": float("inf"), "price": 1}, {"size": 1e9, "price": 1}):
            self.refused("cheapest_kit_mix", {"needed": 6, "kits": [bad]})
        # The smallest allowed kit, counted in litres, still works.
        ok, out = self.call("cheapest_kit_mix", {"needed": 1, "unit": "litres", "kits": [{"size": 0.01, "price": 1}]})
        self.assertTrue(ok, out)

    def test_other_tools(self):
        base = {"area": 480, "dry_film_thickness": 10, "solids_percent": 100, "kit_size": 3, "kit_price": 240}
        ok, out = self.call("estimate_coating_material", base)
        self.assertTrue(ok, out)
        self.assertEqual(out["kits_to_buy"], 2)
        for key, value in (("area", "inf"), ("area", 1e10), ("dry_film_thickness", "inf"), ("solids_percent", 1e-300),
                           ("kit_size", 1e-300), ("kit_price", "inf"), ("waste_percent", "nan")):
            self.refused("estimate_coating_material", base | {key: value})
        air = {"air_temperature": 68, "relative_humidity": 60, "slab_temperature": 58}
        self.assertTrue(self.call("check_coating_conditions", air)[0])
        self.refused("check_coating_conditions", air | {"air_temperature": "inf"})
        self.refused("check_coating_conditions", air | {"slab_temperature": 1e9})
        self.refused("wet_film_target", {"dry_film_thickness": "inf", "solids_percent": 50})


if __name__ == "__main__":
    unittest.main()
