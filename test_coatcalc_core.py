"""Control values from CoatCalc's test/calc_test.dart and the site's verification page (coat-1mil, coat-50-solids)."""
import unittest

import coatcalc_core as c


class CoatCalc(unittest.TestCase):
    def test_spread_rate(self):
        self.assertAlmostEqual(c.SQFT_PER_GALLON_AT_ONE_MIL, 231 / 0.001 / 144, delta=1e-9)
        self.assertAlmostEqual(c.sqft_per_gallon(10, 1), 160.4, delta=0.02)
        self.assertAlmostEqual(c.gallons(1604, 10, 1), 10, delta=0.002)
        self.assertAlmostEqual(c.sqft_per_gallon(9.4, 0.88), 150, delta=0.5)

    def test_site_verification(self):
        self.assertAlmostEqual(c.gallons(1604, 1, 1.0, 0), 1.0, delta=0.005)     # coat-1mil
        self.assertAlmostEqual(c.sqft_per_gallon(10, 0.5), 80.2, delta=0.5)     # coat-50-solids

    def test_waste_and_rounding(self):
        self.assertAlmostEqual(c.gallons(c.SQFT_PER_GALLON_AT_ONE_MIL, 1, 1, 0.1), 1.1, delta=1e-9)
        self.assertEqual(c.kits(6, 3), 2)
        self.assertEqual(c.kits(6.01, 3), 3)
        self.assertEqual(c.kits(0, 3), 0)

    def test_dew_point_nws(self):
        nws = {(70, 50): 50.5, (90, 70): 78.9, (50, 80): 44.1, (77, 60): 62.1, (40, 90): 37.3, (95, 40): 66.9}
        for (air, rh), dew in nws.items():
            self.assertAlmostEqual(c.dew_point_f(air, rh), dew, delta=0.1, msg=f"{air} °F {rh} %")
        self.assertAlmostEqual(c.dew_point_f(60, 100), 60, delta=0.01)
        self.assertAlmostEqual(c.f_to_c(c.dew_point_f(68, 60)), 12.0, delta=0.05)

    def test_kit_tip(self):
        tip = c.kit_tip(440, 10, 1, 0.10, 3, 240)
        self.assertAlmostEqual(tip.over_gallons, 0.017, delta=0.001)
        self.assertEqual(tip.saving, 240)
        self.assertEqual(c.kits(c.gallons(440, tip.max_mils, 1, 0.10), 3), 1)
        self.assertEqual(c.kits(c.gallons(440, 10, 1, tip.max_waste), 3), 1)
        self.assertIsNone(c.kit_tip(600, 10, 1, 0.10, 3, 240))
        self.assertIsNone(c.kit_tip(200, 10, 1, 0.10, 3, 240))

    def test_cheapest_kits(self):
        # 4 gal: 3 + 1 gal ($290) beats 2 + 2 gal ($300). 5 gal: 3 + 2 ($350) beats 3 + 1 + 1 ($380).
        self.assertEqual(c.cheapest_kits(4, [(3, 200), (2, 150), (1, 90)]), [1, 0, 1])
        self.assertEqual(c.cheapest_kits(5, [(3, 200), (2, 150), (1, 90)]), [1, 1, 0])
        # 2.5 gal with only 3-gal kits: one kit.
        self.assertEqual(c.cheapest_kits(2.5, [(3, 200)]), [1])
        self.assertEqual(c.cheapest_kits(0, [(3, 200)]), [0])
        self.assertEqual(c.cheapest_kits(6, [(3, 200)]), [2])

    def test_cheapest_kits_litres(self):
        # 20 L with 15 L ($600), 10 L ($450), 4 L ($200): 2 x 10 L ($900). Counted in gallons, each rounded to 0.01
        # apart, 2 x 10 L (5.28) fell short of 20 L (5.29) and 1 x 15 + 2 x 4 L ($1,000) came out.
        g = c.LITRES_PER_GALLON
        sizes = [(15 / g, 600), (10 / g, 450), (4 / g, 200)]
        self.assertEqual(c.cheapest_kits(20 / g, sizes, unit=1 / g), [0, 2, 0])
        self.assertEqual(c.cheapest_kits(20 / g, [(10 / g, 450)], unit=1 / g), [2])
        self.assertEqual(c.cheapest_kits(30 / g, [(15 / g, 600)], unit=1 / g), [2])
        self.assertEqual(c.cheapest_kits(20.01 / g, [(10 / g, 450)], unit=1 / g), [3])

    def test_kit_search_is_bounded(self):
        inf, nan = float("inf"), float("nan")
        bad = [
            (inf, [(1, 10)]), (nan, [(1, 10)]), (1e12, [(1, 10)]), (c.MAX_UNITS + 0.01, [(1, 10)]),
            (1, [(inf, 10)]), (1, [(nan, 10)]), (1, [(c.MAX_UNITS + 1, 10)]), (1, [(-1, 10)]),
            (1, [(1, inf)]), (1, [(1, nan)]), (1, [(1, -1)]), (1, [(1, 2 * c.MAX_PRICE)]),
            (1, []), (1, [(1, 1)] * 7),
            (1, [(5, inf), (0.001, 1)]),  # used to loop for ever
            (1, [(0.001, 1)]),            # nothing can be picked
        ]
        for need, sizes in bad:
            with self.subTest(need=need, sizes=sizes), self.assertRaises(ValueError):
                c.cheapest_kits(need, sizes)
        # A size too small to count is skipped, and the largest allowed need still works.
        self.assertEqual(c.cheapest_kits(1, [(0.001, 0), (1, 5)]), [0, 1])
        self.assertEqual(c.cheapest_kits(c.MAX_UNITS, [(5, 1)]), [c.MAX_UNITS // 5])

    def test_wet_dry(self):
        self.assertAlmostEqual(c.wet_for_dry(10, 0.5), 20)
        self.assertAlmostEqual(c.dry_from_wet(20, 0.5), 10)


if __name__ == "__main__":
    unittest.main()
