"""Prüfung mit synthetischen Preisen, Stückzahlen und Massen."""

import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from skyline import kosten


def angebot(name, cent, **felder):
    return {"anbieter": name, "cent": cent, "quelle": "Test", **felder}


class KostenTest(unittest.TestCase):
    def setUp(self):
        self.plan = {
            "parts": {
                "302301": ["Plate 1 × 2", "White", "#f4f4f4", "3023"],
                "302328": ["Plate 1 × 2", "Green", "#00852b", "3023"],
                "300501": ["Brick 1 × 1", "White", "#f4f4f4", "3005"],
            },
            "pages": [
                {"s": 1, "items": [["302328", 0, 0, 1, 2, 1], ["302328", 1, 0, 1, 2, 1]]},
                {"s": 1, "items": [["302328", 2, 0, 1, 2, 1]]},
                {"s": 2, "items": [["302301", 0, 0, 2, 1, 2], ["300501", 2, 0, 1, 1, 4]]},
            ],
        }
        self.profil = {
            "stand": "2026-01-01",
            "formen": {"3023": {"mg": 370, "quelle": "Test"}, "3005": {"mg": 420, "quelle": "Test"}},
            "angebote": {
                "302328": [angebot("A", 10), angebot("B", 3, limit=1)],
                "302301": [angebot("A", 6)],
                "300501": [angebot("C", 0, limit=1)],
            },
        }

    def test_art_farbe_und_mehrere_blaetter(self):
        r = kosten.analysiere(self.plan, self.profil)
        self.assertTrue(r["vollstaendig"])
        self.assertEqual((r["teile"], r["sorten"]), (5, 3))
        self.assertEqual(r["masse_mg"], 1900)
        self.assertEqual(r["preis_cent"], 29)
        self.assertEqual(r["anbieter_cent"], {"B": 3, "A": 26, "C": 0})
        self.assertEqual(sum(a["anzahl"] for a in r["einkauf"]), 5)
        self.assertIn("0,29 EUR", kosten.kurzbericht(r))

    def test_luecken_unabhaengig_und_ohne_farbtausch(self):
        del self.profil["angebote"]["302328"]
        r = kosten.analysiere(self.plan, self.profil)
        self.assertIsNone(r["preis_cent"])
        self.assertEqual(r["masse_mg"], 1900)
        self.assertEqual(r["bekannt_cent"], 6)
        self.assertEqual(r["ohne_preis"], {"302328": 3})
        self.assertIn("Teilsumme 0,06 EUR", kosten.kurzbericht(r))
        self.profil["angebote"]["302328"] = [angebot("A", 2, limit=2), angebot("B", 1, limit=0)]
        del self.profil["formen"]["3023"]
        r = kosten.analysiere(self.plan, self.profil)
        self.assertFalse(r["vollstaendig"])
        self.assertIsNone(r["masse_mg"])
        self.assertEqual(r["bekannt_mg"], 420)
        self.assertEqual(r["ohne_masse"], {"302328": 3, "302301": 1})
        self.assertEqual(r["ohne_preis"], {"302328": 1})
        self.assertEqual(r["bekannt_cent"], 10)

    def test_auswahl_gegen_alle_moeglichen_aufteilungen(self):
        for grenzen in itertools.product(range(4), repeat=3):
            preise = (10, 4, 7)
            self.profil["angebote"]["302328"] = [
                angebot(name, cent, limit=limit)
                for name, cent, limit in zip("ABC", preise, grenzen)
            ]
            alle = itertools.product(*(range(g + 1) for g in grenzen))
            optimum = min((-sum(n), sum(k * p for k, p in zip(n, preise))) for n in alle if sum(n) <= 3)
            r = kosten.analysiere(self.plan, self.profil)
            self.assertEqual((r["ohne_preis"].get("302328", 0) - 3, r["bekannt_cent"] - 6), optimum)

    def test_ungueltige_angebote_werden_nicht_stillschweigend_verwendet(self):
        for eintraege in [
            [angebot("A", 1), angebot(" a ", 3)],
            [angebot("A", 4, limt=1)],
            [angebot("A", 4, limit=-1)],
            [angebot("A", 4, limit=True)],
            [angebot("A", -1)],
            [angebot("A", 1.5)],
            [angebot("A", True)],
            [angebot("A", 4, quelle="")],
        ]:
            with self.subTest(eintraege=eintraege), self.assertRaises(ValueError):
                self.profil["angebote"]["302328"] = eintraege
                kosten.analysiere(self.plan, self.profil)

    def test_ungueltige_masse(self):
        for mg in (0, -1, 2.5, True, "4"):
            with self.subTest(mg=mg), self.assertRaises(ValueError):
                self.profil["formen"]["3023"]["mg"] = mg
                kosten.analysiere(self.plan, self.profil)

    def test_form_im_plan(self):
        for teil in ([], "abc", ["Brick", "Green", "#00852b", " "]):
            with self.subTest(teil=teil), self.assertRaises(ValueError):
                self.plan["parts"]["302328"] = teil
                kosten.analysiere(self.plan, self.profil)

    def test_cli_mit_und_ohne_strenge(self):
        with tempfile.TemporaryDirectory() as name:
            plan, daten, ausgabe = [Path(name) / n for n in ("plan.json", "kosten.json", "r.json")]
            plan.write_text(json.dumps(self.plan), encoding="utf-8")

            def lauf(*flags):
                daten.write_text(json.dumps(self.profil), encoding="utf-8")
                return subprocess.run(
                    [sys.executable, "-B", "-m", "skyline", "kosten", "--plan", plan, "--katalog", daten, *flags],
                    cwd=Path(__file__).resolve().parents[1], text=True, capture_output=True,
                )

            self.assertEqual(lauf("--streng").returncode, 0)
            del self.profil["formen"]["3023"]
            self.assertEqual(lauf().returncode, 0)
            self.assertEqual(lauf("--streng", "--json", ausgabe).returncode, 1)
            r = json.loads(ausgabe.read_text(encoding="utf-8"))
            self.assertFalse(r["vollstaendig"])
            self.assertEqual(r["preis_cent"], 29)
            self.assertIsNone(r["masse_mg"])
            self.assertEqual(lauf("--json", ausgabe).returncode, 2)
