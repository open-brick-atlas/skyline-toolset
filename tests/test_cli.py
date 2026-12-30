"""Aufrufe und Dateigrenzen wie im Nutzerprojekt."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from skyline.bestand import lesen

ROOT = Path(__file__).resolve().parents[1]
DATEN = ROOT / "tests/daten"


def cli(*args):
    return subprocess.run([sys.executable, "-B", "-m", "skyline", *args],
                          check=False, cwd=ROOT, text=True, capture_output=True)


class KommandoTest(unittest.TestCase):
    def test_entwurf_bis_lieferung(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "modell"
            entwurf = ("entwurf", DATEN / "raster.json", "--katalog", DATEN / "katalog.json", "--ziel", ziel)
            self.assertEqual(cli(*entwurf).returncode, 0)
            self.assertEqual(cli(*entwurf).returncode, 2)
            plan = ("--plan", ziel / "plan.json")
            datei = ziel / "pick-a-brick.csv"
            self.assertEqual(cli("pruefen", *plan, "--ldraw", ziel / "modell.ldr").returncode, 0)
            self.assertEqual(cli("export", *plan).stdout, datei.read_text())
            self.assertEqual(cli("abgleich", *plan, datei).returncode, 0)
            self.assertEqual(cli("abgleich", *plan, datei, datei).returncode, 2)
            self.assertEqual(cli("abgleich", *plan, datei, "--fehlteile", datei).returncode, 2)
            a, b = ziel / "teil.csv", ziel / "rest.csv"
            a.write_text("elementId,quantity\n300501,2\n302328,2\n")
            r = cli("abgleich", *plan, a, "--fehlteile", b)
            self.assertEqual(r.returncode, 1)
            self.assertIn("2 ab Schritt 2", r.stdout)
            self.assertEqual(b.read_text(), "elementId,quantity\n302301,2\n")
            self.assertEqual(cli("abgleich", *plan, a, b).returncode, 0)
            self.assertEqual(cli("abgleich", *plan, a, "--fehlteile", b).returncode, 2)
            self.assertEqual(cli("export", *plan, "--pakete", ziel / "pakete").returncode, 0)
            self.assertEqual((ziel / "pakete/pick-a-brick.csv").read_text(), datei.read_text())
            self.assertEqual(cli("verbund", *plan, "--streng").returncode, 0)

    def test_sockelpruefung(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "modell"
            self.assertEqual(cli("entwurf", DATEN / "raster.json", "--katalog",
                                 DATEN / "katalog.json", "--ziel", ziel).returncode, 0)
            datei, ausgabe = ziel / "plan.json", ziel / "verbund.json"
            befehl = ("stabilitaet", "--plan", datei, "--zusammenhaengend",
                      "--max-fugen", "0", "--max-engstellen", "0")
            self.assertEqual(cli(*befehl, "--json", ausgabe).returncode, 0)
            self.assertEqual(lesen(ausgabe)["fugen"][0]["unten"]["ueberbrueckt"], 2)
            self.assertEqual(cli(*befehl, "--json", ausgabe).returncode, 2)
            self.assertEqual(cli(*befehl, "--bis", "1").returncode, 2)
            self.assertEqual(cli(*befehl, "--max-fugen", "-1").returncode, 2)
            plan = lesen(datei)
            # Die zweite Lage wird wie die erste angeordnet.
            for a, b in zip(plan["pages"][0]["items"], plan["pages"][1]["items"]):
                b[1:5] = a[1:5]
                b[6:] = a[6:]
            datei.write_text(json.dumps(plan))
            self.assertEqual(cli(*befehl).returncode, 1)
            self.assertEqual(cli("stabilitaet", "--plan", datei, "--max-fugen", "1").returncode, 1)
            self.assertEqual(cli("stabilitaet", "--plan", datei, "--zusammenhaengend").returncode, 1)
            self.assertEqual(cli("stabilitaet", "--plan", datei, "--max-fugen", "2").returncode, 0)

    def test_gesamtplan_mit_steinen(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "modell"
            self.assertEqual(cli("entwurf", DATEN / "raster.json", "--katalog",
                                 DATEN / "katalog.json", "--ziel", ziel).returncode, 0)
            datei, bericht = ziel / "plan.json", ziel / "gesamt.json"
            cmd = ("stabilitaet", "--plan", datei, "--gesamt")
            r = cli(*cmd, "--zusammenhaengend", "--volle-auflage", "--max-engstellen", "2",
                    "--max-abtrennbar", "1", "--json", bericht)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(lesen(bericht)["bis"], 5)
            self.assertEqual(lesen(bericht)["teile"], 6)
            for flag, limit in [("--max-engstellen", "1"), ("--max-abtrennbar", "0")]:
                self.assertEqual(cli(*cmd, flag, limit).returncode, 1)
                self.assertEqual(cli(*cmd, flag, "-1").returncode, 2)
            self.assertEqual(cli(*cmd, "--bis", "2").returncode, 2)
            self.assertEqual(cli(*cmd, "--biegung").returncode, 2)
            p = lesen(datei)
            p["pages"][-1]["items"][0][1] += 3
            datei.write_text(json.dumps(p), encoding="utf-8")
            self.assertEqual(cli(*cmd).returncode, 0)
            self.assertEqual(cli(*cmd, "--volle-auflage").returncode, 1)
            self.assertEqual(cli(*cmd, "--zusammenhaengend").returncode, 1)

    def test_erweiterter_katalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "modell"
            klein = Path(tmp) / "klein.json"
            klein.write_text('{"farben":{"G":"Green"},"lagen":[{"name":"A","art":"Plate","zeilen":["GG"]}]}')
            k = Path(tmp) / "katalog.json"
            k.write_text('{"302428":["Plate 1 × 1","Green","#00852b","3024"]}', encoding="utf-8")
            self.assertEqual(cli("entwurf", klein, "--katalog", k, "--ziel", ziel).returncode, 0)
            befehl = ("verbund", "--plan", ziel / "plan.json", "--katalog", DATEN / "katalog.json", "--streng")
            self.assertEqual(cli(*befehl, "--json", ziel / "v.json").returncode, 1)
            self.assertEqual(lesen(ziel / "v.json")["eingespart"], 1)
            self.assertEqual(cli(*befehl, "--ohne", "302328").returncode, 0)

    def test_keine_stillschweigenden_vorgaben(self):
        for befehl in [("entwurf", DATEN / "raster.json"), ("export",), ("verbund",), ("abgleich", "a.csv")]:
            with self.subTest(befehl=befehl):
                self.assertEqual(cli(*befehl).returncode, 2)
