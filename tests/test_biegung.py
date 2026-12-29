"""Analytische Kleinbeispiele und Invarianztests für das optionale Federmodell."""

import unittest
from importlib.util import find_spec

from skyline.biegung import analysiere, vergleiche


def plan(*lagen):
    parts, pages = {}, []
    for z, lage in enumerate(lagen, 1):
        items = []
        for x, y, b, t in lage:
            eid = f"{min(b, t)} × {max(b, t)}"
            parts[eid] = ["Plate " + eid, "Blue", "#000", "0"]
            items.append([eid, x, y, b, t, z])
        pages.append({"items": items})
    return {"parts": parts, "pages": pages}


ZEILEN = [(0, 0, 2, 1), (0, 1, 2, 1)]
SPALTEN = [(0, 0, 1, 2), (1, 0, 1, 2)]
KREUZ = plan(ZEILEN, SPALTEN)


@unittest.skipUnless(find_spec("numpy") and find_spec("scipy"), "NumPy und SciPy fehlen")
class BiegungTest(unittest.TestCase):
    def test_kreuz_und_wechsel_der_referenzplatte(self):
        # Je zwei Streifen erhalten ±1/2, ihre zwei Drehfedern wirken parallel.
        # Die vertikalen Federn liegen auf der Drehachse dieser Streifen.
        for beta in (0.01, 0.1, 1.0):
            for p in (KREUZ, plan(SPALTEN, ZEILEN)):
                r = analysiere(p, beta=beta)
                self.assertAlmostEqual(r["x"], 0.25 / beta)
                self.assertAlmostEqual(r["y"], 0.25 / beta)
                self.assertAlmostEqual(r["xy"], 0.0)
                self.assertLess(r["residuum"], 1e-10)
                self.assertLess(r["reziprozitaet"], 1e-10)

    def test_auslenkung_am_hebelarm(self):
        # Die große Platte trägt kein äußeres Moment. Die beiden Quadrate
        # spüren jeweils vier Drehfedern und vier Hebelarme von ±0,5.
        p = plan([(0, 0, 2, 2), (2, 0, 2, 2)], [(0, 0, 4, 2)])
        r = analysiere(p, beta=0.25)
        self.assertAlmostEqual(r["x"], 2 * 0.5**2 / (4 * 0.25 + 4 * 0.5**2))
        self.assertEqual(r["y"], 0.0)
        (v,) = vergleiche(p, p, [0.25])
        self.assertEqual(v["relativ"], {"x": 1.0, "y": None})

    def test_verschieben_achsenwechsel_und_reziprozitaet(self):
        a = [(0, 0, 2, 1), (0, 1, 3, 1), (0, 2, 1, 1)]
        b = [(0, 0, 1, 3), (1, 0, 1, 2), (2, 1, 1, 1)]

        def achsenwechsel(lage):
            return [(y + 12000, x - 400, t, w) for x, y, w, t in lage]

        for beta in (0.01, 0.1, 1):
            p = analysiere(plan(a, b), beta=beta)
            q = analysiere(plan(achsenwechsel(b), achsenwechsel(a)), beta=beta)
            self.assertAlmostEqual(p["x"], q["y"])
            self.assertAlmostEqual(p["y"], q["x"])
            self.assertAlmostEqual(p["xy"], q["xy"])
            self.assertGreater(abs(p["xy"]), 1e-5)
            self.assertLess(p["reziprozitaet"], 1e-10)

    def test_ungueltige_systeme(self):
        stein = plan([], [], [(0, 0, 2, 2)])
        stein["parts"]["2 × 2"][0] = "Brick 2 × 2"
        with self.assertRaisesRegex(ValueError, "Platten"):
            analysiere(stein)
        for beta in (True, 0, -0.5, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                analysiere(KREUZ, beta=beta)
        for p in (plan(ZEILEN, ZEILEN), plan(ZEILEN, SPALTEN[:1]), plan(ZEILEN[:1], ZEILEN[:1])):
            with self.assertRaises(ValueError):
                analysiere(p)
        with self.assertRaisesRegex(ValueError, "Sockelflächen"):
            vergleiche(KREUZ, plan([(0, 0, 2, 3)], [(0, 0, 2, 3)]))
