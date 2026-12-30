import unittest

from skyline.massstab import lagen_ueber_meer, plattenstufe, pruefe


class Massstab(unittest.TestCase):
    def test_unverzerrt(self):
        for xy, z, nenner in [(400, 160, 50000), (180, 72, 22500), (101, 40.4, 12625)]:
            plan = {"massstab": {"meter_pro_noppe": xy, "meter_pro_platte": z}}
            self.assertEqual(plattenstufe(xy), z)
            self.assertEqual(pruefe(plan)["nenner"], nenner)

    def test_kein_aufschlag_oder_ueberhoehung(self):
        for z in [None, 0, False, -1, 32, 64, 159.9999, "160"]:
            with self.subTest(z=z), self.assertRaises(ValueError):
                pruefe({"massstab": {"meter_pro_noppe": 400, "meter_pro_platte": z}})
        with self.assertRaises(ValueError):
            pruefe({})

    def test_rundung(self):
        for dm, erwartet in [(0, 0), (799, 0), (800, 1), (2399, 1), (2400, 2), (15040, 9)]:
            self.assertEqual(lagen_ueber_meer(dm, 400), erwartet)
        self.assertEqual(lagen_ueber_meer(220, 180), 0)
        with self.assertRaises(ValueError):
            lagen_ueber_meer(-1, 180)
