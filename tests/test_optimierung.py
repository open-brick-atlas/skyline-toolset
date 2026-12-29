"""Verbund, Teilelimit und Eingabegrenzen der lokalen Sockelsuche."""

import shutil
import unittest
from copy import deepcopy
from pathlib import Path

from skyline.bestand import lesen
from skyline.optimierung import _schichten, optimiere
from skyline.stabilitaet import analysiere


def beispiel():
    katalog = lesen(Path(__file__).parent / "daten" / "katalog.json")
    return {
        "parts": katalog,
        "pages": [
            {"s": 1, "name": "A", "items": [["302328", 0, 0, 2, 1, 1], ["302428", 2, 0, 1, 1, 1]]},
            {"s": 2, "name": "B", "items": [["302428", 0, 0, 1, 1, 2], ["302328", 1, 0, 2, 1, 2]]},
        ],
    }


class Suche(unittest.TestCase):
    def test_steine_oberhalb_des_sockels(self):
        a = beispiel()
        a["pages"].append({"s": 3, "name": "C", "items": [["300501", 0, 0, 1, 1, 5]]})
        self.assertEqual(_schichten(a)[2], [["300501", 0, 0, 1, 1]])
        a["pages"][2]["items"][0][5] = 4
        with self.assertRaisesRegex(ValueError, "Platten"):
            optimiere(a)

    def test_schutz(self):
        for lauf in ([], [[0, 10, 1, 1, 0, 1]], [[0, -1, 1, 1, 1, 1]]):
            with self.assertRaises(ValueError):
                optimiere(beispiel(), laeufe=lauf)
        a = beispiel()
        a["pages"][1]["items"][1][0] = "302301"
        with self.assertRaisesRegex(ValueError, "einfarbig"):
            optimiere(a)
        a = beispiel()
        a["pages"][0]["items"].pop()
        with self.assertRaisesRegex(ValueError, "deckungsgleich"):
            optimiere(a)
        a = beispiel()
        a["pages"][0]["items"] = [[*t[:5], 1] for t in a["pages"][1]["items"]]
        with self.assertRaisesRegex(ValueError, "zusammenhängend"):
            optimiere(a)

    @unittest.skipUnless(shutil.which("g++"), "C++17 für die optionale Suche erforderlich")
    def test_ersatz_ohne_aenderung_der_eingabe(self):
        plan = beispiel()
        lang = {"362328": ["Plate 1 × 3", "Green", "#00852b", "3623"]}
        start = deepcopy(plan)
        lagen = optimiere(plan, lang, laeufe=[[5, 500, 1, 1, 0.2, 0]])
        self.assertEqual(plan, start)
        self.assertEqual(lagen, [[["362328", 0, 0, 3, 1]], [["362328", 0, 0, 3, 1]]])
        self.assertEqual(analysiere(plan)["bruecken"], 3)
