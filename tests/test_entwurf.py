"""Vom Farbraster zu belegten Noppen und direkten LDraw-Zeilen."""

from pathlib import Path
import unittest

from skyline.bestand import abgleich, bedarf, bestell_csv, importiere, lesen, summen
from skyline.entwurf import entwerfe, ldraw
from skyline.pruefung import pruefe_ldraw
from skyline.stabilitaet import analysiere

DATEN = Path(__file__).parent / "daten"
KATALOG = lesen(DATEN / "katalog.json")
RASTER = lesen(DATEN / "raster.json")
FARBEN = {"Green": 2, "White": 15}


class EntwurfTest(unittest.TestCase):
    def test_belegung_hoehen_und_fugenversatz(self):
        plan = entwerfe(RASTER, KATALOG)
        self.assertEqual(entwerfe(RASTER, dict(reversed(KATALOG.items()))), plan)
        self.assertEqual([p["s"] for p in plan["pages"]], [1, 2, 3])
        self.assertEqual([[t[3:5] for t in p["items"]] for p in plan["pages"]],
                         [[[2, 1], [2, 1]], [[1, 2], [1, 2]], [[1, 1], [1, 1]]])
        for page, lage, oben in zip(plan["pages"], RASTER["lagen"], [1, 2, 5], strict=True):
            soll = {(x, y): RASTER["farben"][c] for y, row in enumerate(lage["zeilen"])
                    for x, c in enumerate(row) if c != "."}
            for nr, x, y, b, t, z, noppen, _ in page["items"]:
                self.assertEqual(plan["parts"][nr], KATALOG[nr])
                self.assertTrue(KATALOG[nr][0].startswith(lage["art"] + " "))
                self.assertEqual(z, oben)
                self.assertEqual(len(noppen), b * t)
                for i in range(x, x + b):
                    for j in range(y, y + t):
                        self.assertEqual(soll.pop((i, j)), KATALOG[nr][1])
            self.assertFalse(soll)

    def test_ldraw(self):
        plan = entwerfe(RASTER, KATALOG)
        text = ldraw(plan, FARBEN)
        pruefe_ldraw(plan, text, FARBEN)
        self.assertIn("1 2 0 -8 -50 1 0 0 0 1 0 0 0 1 3023.dat", text.splitlines())
        self.assertIn("1 15 -10 -16 -40 0 0 -1 0 1 0 1 0 0 3023.dat", text.splitlines())
        for falsch in [text.replace("1 2 ", "1 15 ", 1), text.replace("0 STEP", "", 1),
                       text.replace("3023.dat", "3005.dat", 1), text.replace("-8 ", "nan ", 1),
                       text + "1 2 0 0 0 1 0 0 0 1 0 0 0 1 modell.ldr"]:
            with self.assertRaises(ValueError):
                pruefe_ldraw(plan, falsch, FARBEN)
        with self.assertRaisesRegex(ValueError, "LDraw-Farbe"):
            ldraw(plan, {})

    def test_gedrehter_stein_vom_katalog_bis_zur_lieferung(self):
        katalog = dict(KATALOG)
        katalog["300401"] = ["Brick 1 × 2", "White", "#f4f4f4", "3004"]
        raster = {"farben": {"W": "White"}, "lagen": [
            {"art": art, "name": art, "zeilen": ["W", "W"]}
            for art in ("Plate", "Brick", "Plate")
        ]}
        plan = entwerfe(raster, katalog)
        r = analysiere(plan, bis=None)
        self.assertEqual((r["bis"], r["teile"], r["kontakte"], r["bruecken"]), (5, 3, 4, 0))
        modell = ldraw(plan, FARBEN)
        self.assertIn("1 15 -10 -32 -40 0 0 -1 0 1 0 1 0 0 3004.dat", modell.splitlines())
        pruefe_ldraw(plan, modell, FARBEN)
        with self.assertRaises(ValueError):
            pruefe_ldraw(plan, modell.replace("3004.dat", "3023.dat"), FARBEN)
        mengen = importiere(bestell_csv(summen(bedarf(plan))))
        self.assertEqual(mengen, {"302301": 2, "300401": 1})
        del mengen["300401"]
        (fehlteil,) = abgleich(plan, mengen)
        self.assertEqual((fehlteil["element"], fehlteil["fehlt_ab"]), ("300401", 2))
        with self.assertRaisesRegex(ValueError, "passendes Teil"):
            entwerfe(raster, {"302301": KATALOG["302301"]})

    def test_kein_teilmodell_bei_fehlern(self):
        def raster(*lagen):
            return {"farben": {"A": "Green"}, "lagen": [
                {"name": "Lage", "art": "Plate", "zeilen": z} for z in lagen
            ]}
        for fall in [raster(), raster([]), raster([".."]), raster(["AA", "A"]),
                     raster(["A?"]), raster([".A"], ["AA"]), raster(["AA"], ["A"])]:
            with self.subTest(raster=fall), self.assertRaises(ValueError):
                entwerfe(fall, KATALOG)
        with self.assertRaisesRegex(ValueError, "kein passendes Teil"):
            entwerfe(raster(["AAA"]), {"302328": KATALOG["302328"]})
