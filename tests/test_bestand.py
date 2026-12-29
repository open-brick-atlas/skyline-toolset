"""Aufträge und Fehlmengen einschließlich Farbtausch bei gleicher Summe."""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from skyline.bestand import abgleich, bedarf, bestell_csv, bestellungen, importiere, lesen, summen
from skyline.pruefung import pruefe_csv


class BestandTest(unittest.TestCase):
    def setUp(self):
        katalog = lesen(Path(__file__).parent / "daten/katalog.json")
        self.plan = {"parts": katalog, "pages": [
            {"s": 1, "items": [["302328", 0, 0, 2, 1, 1]]},
            {"s": 1, "items": [["302328", 0, 1, 2, 1, 1]]},
            {"s": 2, "items": [["302328", 0, 0, 1, 2, 2], ["302301", 1, 0, 1, 2, 2]]}
        ]}

    def test_schritte_und_farbtausch(self):
        soll = summen(bedarf(self.plan))
        self.assertEqual(soll, {"302328": 3, "302301": 1})
        self.assertFalse(abgleich(self.plan, importiere(bestell_csv(soll))))
        a, b = abgleich(self.plan, {"302328": 2, "302301": 2})
        self.assertEqual((a["element"], a["fehlt"], a["fehlt_ab"]), ("302328", 1, 2))
        self.assertEqual((b["element"], b["uebrig"]), ("302301", 1))
        self.assertEqual(a["teil"], b["teil"])
        a, b = abgleich(self.plan, {"302301": 1, "999999": 3})
        self.assertEqual((a["fehlt"], a["fehlt_ab"]), (3, 1))
        self.assertEqual((b["soll"], b["uebrig"]), (0, 3))

    def test_unvollstaendiger_plan(self):
        self.plan["pages"][2]["s"] = 3
        with self.assertRaisesRegex(ValueError, "Schrittnummer"):
            bedarf(self.plan)
        del self.plan["parts"]["302328"]
        with self.assertRaisesRegex(ValueError, "Katalog"):
            bedarf(self.plan)

    def test_eingabe(self):
        self.assertEqual(importiere('\ufeff"Elementnummer";"Anzahl"\r\n"302328";2\r\n'), {"302328": 2})
        with self.assertRaises(ValueError):
            importiere("elementId,quantity,error\n302328,2,unavailable")
        for ende in ["", "302328,1\n302328,2", "1,-3", "2,0", "3,1.5", "4,1e2",
                     "5,2,", "6,1\n\n7,2", "x,1", "8,1\n9"]:
            with self.subTest(ende=ende), self.assertRaises(ValueError):
                importiere("elementId,quantity\n" + ende)
        with TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "katalog.json"
            pfad.write_text('{"100": [], "100": []}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Doppelter"):
                lesen(pfad)

    def test_pakete(self):
        for soll in ({"1": 1000}, {str(i + 1): 1 for i in range(201)},
                     {str(i + 1): 1999 for i in range(320)}):
            with self.assertRaises(ValueError):
                bestell_csv(soll)
            wieder = Counter()
            for text in bestellungen(soll).values():
                gelesen = importiere(text)
                self.assertLessEqual(len(gelesen), 200)
                self.assertLessEqual(max(gelesen.values()), 999)
                wieder.update(gelesen)
            self.assertEqual(wieder, soll)
        self.assertEqual(bestellungen({}), {})
        self.assertEqual(bestellungen({"1": 999}), {"pick-a-brick.csv": "elementId,quantity\n1,999\n"})
        with self.assertRaises(ValueError):
            bestellungen({"1": 0})

    def test_abschnittstausch_und_doppelte_zeile(self):
        with TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "liste.csv"
            teile = self.plan["parts"]
            kopf = "Abschnitt;Erster Schritt;Letzter Schritt;Elementnummer;Teil;Farbe;Bezeichnung;Anzahl\n"
            zeile = ";302328;3023;Green;Plate 1 × 2;"
            grenzen = {"A": ("1", "1"), "B": ("2", "2")}
            soll = {("A", "302328"): 2, ("B", "302328"): 1}
            pfad.write_text(kopf + f"A;1;1{zeile}2\nB;2;2{zeile}1", encoding="utf-8")
            pruefe_csv(pfad, teile, soll, grenzen)
            for fehler in [f"A;1;1{zeile}1\nB;2;2{zeile}2", f"A;1;1{zeile}2\nA;1;1{zeile}1",
                           f"A;1;1{zeile}2\nB;2;2{zeile.replace('Green', 'White')}1"]:
                pfad.write_text(kopf + fehler, encoding="utf-8")
                with self.assertRaises(ValueError):
                    pruefe_csv(pfad, teile, soll, grenzen)
