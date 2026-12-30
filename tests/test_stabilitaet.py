"""Gezielte Fugenfälle und unabhängige Ausfallversuche am kleinen Raster."""

import unittest
from itertools import product
from pathlib import Path

from skyline.bestand import lesen
from skyline.entwurf import entwerfe
from skyline.stabilitaet import _sockel, analysiere


def plan(*lagen):
    teile = {
        "a": ["Plate 1 × 1", "Blue", "#000", "3024"],
        "b": ["Plate 1 × 2", "Blue", "#000", "3023"],
        "c": ["Tile 1 × 2 with Groove", "White", "#fff", "3069b"],
        "k": ["Brick 1 × 1", "Blue", "#000", "3005"],
        "l": ["Brick 1 x 2", "Blue", "#000", "3004"],
    }
    seiten = [
        {"s": z, "name": str(z), "items": [[*p, z] for p in lage]}
        for z, lage in enumerate(lagen, 1)
    ]
    return {"parts": teile, "pages": seiten}


def eins(x, y=0):
    return ["a", x, y, 1, 1]


def zwei(x, y=0):
    return ["b", x, y, 2, 1]


def stein(x, b=1):
    return ["k" if b == 1 else "l", x, 0, b, 1]


def belegungen(frei):
    """Alle Zerlegungen einer Fläche mit 1 × 1 und 1 × 2."""
    if not frei:
        yield {}
        return
    x, y = min(frei)
    for teil in ({(x, y)}, {(x, y), (x + 1, y)}, {(x, y), (x, y + 1)}):
        if teil <= frei:
            for rest in belegungen(frei - teil):
                yield {**rest, **dict.fromkeys(teil, len(set(rest.values())))}


def ausfall(kanten):
    """Für jede Noppe beide Seiten ohne diesen Kontakt per Flutfüllung suchen."""

    def gruppe(start, nachbarn):
        offen = {start}
        besucht = set()
        while offen:
            v = offen.pop()
            besucht.add(v)
            offen.update(nachbarn[v] - besucht)
        return besucht

    for p, (a, b) in kanten.items():
        nachbarn = {k: set() for paar in kanten.values() for k in paar}
        for q, (i, j) in kanten.items():
            if q != p:
                nachbarn[i].add(j)
                nachbarn[j].add(i)

        seite = gruppe(a, nachbarn)
        if b not in seite:
            yield p, min(len(seite), len(gruppe(b, nachbarn)))


class StabilitaetTest(unittest.TestCase):
    def test_kreuzverband_mit_aufbau_aus_steinen(self):
        daten = Path(__file__).parent / "daten"
        p = entwerfe(lesen(daten / "raster.json"), lesen(daten / "katalog.json"))
        r = analysiere(p)
        self.assertEqual((r["teile"], r["kontakte"], r["gruppengroessen"]), (4, 4, [4]))
        self.assertEqual((r["bruecken"], r["max_abtrennbar"]), (0, 0))
        (f,) = r["fugen"]
        self.assertEqual(f["oben"], f["unten"])
        self.assertEqual(f["unten"], {"gesamt": 2, "ueberbrueckt": 2, "offen": 0})
        self.assertEqual((f["durchgehend"], f["laengste"]), (0, 0))
        # Auch im Anschnitt zählen die beiden Steine mit Oberkante 5 nur einmal.
        ganz = analysiere(p, bis=None)
        self.assertEqual(ganz, analysiere(p, bis=5))
        self.assertEqual((ganz["teile"], ganz["kontakte"], ganz["bruecken"]), (6, 6, 2))
        for z in (3, 4):
            mit = analysiere(p, bis=z)
            self.assertEqual(mit, dict(ganz, bis=z, fugen=ganz["fugen"][:z-1]))
        for f in ganz["fugen"][2:]:
            self.assertEqual((f["unten"]["gesamt"], f["oben"]["gesamt"]), (0, 0))
            self.assertEqual((f["ohne_auflage"], f["spitzen"]), (0, None))

    def test_steine_ohne_kuenstliche_kontakte_und_fugen(self):
        # Ein Stein überbrückt die Fuge zweier Platten. Auf dem Stein zwei
        # weitere Steine, deren gemeinsame Kante nur an echten Endflächen zählt.
        p = plan([eins(0), eins(1)], [], [], [stein(0, 2)], [], [], [stein(0), stein(1)])
        r = analysiere(p, bis=None)
        self.assertEqual((r["bis"], r["teile"], r["kontakte"], r["gruppen"]), (7, 5, 4, 1))
        self.assertEqual((r["bruecken"], r["max_abtrennbar"]), (4, 1))
        self.assertEqual([e["lage"] for e in r["engstellen"]], [1, 1, 4, 4])
        self.assertEqual([f["unten"]["ueberbrueckt"] for f in r["fugen"]], [1, 0, 0, 0, 0, 0])
        self.assertEqual([f["oben"]["ueberbrueckt"] for f in r["fugen"]], [0, 0, 0, 1, 0, 0])
        self.assertTrue(all(f["durchgehend"] == f["ohne_auflage"] == 0 for f in r["fugen"]))

    def test_stein_neben_verschiedenen_auflagen(self):
        # Zwei durchlaufende Steine stehen neben einer geklemmten Plattensäule
        # und neben einem weiteren Stein, der auf einer glatten Fliese beginnt.
        p = plan([eins(2), ["c", 3, 0, 2, 1]], [eins(2)], [stein(0), stein(1), eins(2)],
                 [stein(3, 2)])
        r = analysiere(p, bis=None)
        self.assertEqual(r["kontakte"], 2)
        self.assertEqual(r["gruppen"], 5)
        self.assertEqual([f["ohne_auflage"] for f in r["fugen"]], [2, 0, 0])
        self.assertTrue(all(f["durchgehend"] == 0 for f in r["fugen"]))
        self.assertEqual((r["fugen"][1]["unten"]["gesamt"], r["fugen"][1]["oben"]["gesamt"]), (0, 0))

    def test_stein_und_platte_mit_gemeinsamer_fuge(self):
        p = plan([eins(0), eins(1)], [], [], [stein(0), stein(1)])
        r = analysiere(p, bis=None)
        self.assertEqual([f["durchgehend"] for f in r["fugen"]], [1, 0, 0])
        self.assertEqual((r["gruppen"], r["bruecken"]), (2, 2))
        self.assertEqual(analysiere(p)["fugen"][0], r["fugen"][0])

    def test_unterkante_luecke_und_ueberlappung_im_stein(self):
        for lage in (1, 2, 3):
            seiten = [[], [], [stein(0)]]
            seiten[lage-1].append(eins(0))
            with self.subTest(lage=lage), self.assertRaisesRegex(ValueError, f"Überlappung in Lage {lage}"):
                analysiere(plan(*seiten), bis=None)
        with self.assertRaisesRegex(ValueError, "Überlappung in Lage 2"):
            analysiere(plan([eins(0)], [eins(0)], [], [stein(0)]))
        with self.assertRaisesRegex(ValueError, "Noppenraster"):
            analysiere(plan([], [stein(0)]))
        with self.assertRaisesRegex(ValueError, "fehlt"):
            analysiere(plan([eins(0)], [], [], [], [stein(0)]), bis=None)
        with self.assertRaisesRegex(ValueError, "Leerer"):
            analysiere(plan([]), bis=None)
        p = plan([], [], [stein(0)])
        self.assertEqual(analysiere(p, bis=None)["kontakte"], 0)
        p["parts"]["k"][0] += " Round"
        with self.assertRaisesRegex(ValueError, "rechteckige"):
            analysiere(p, bis=None)

    def test_gleiche_elementnummern_mehrfachkontakte_und_dritte_lage(self):
        a = [zwei(0), zwei(0, 1)]
        b = [["b", i, 0, 1, 2] for i in (0, 1)]
        p = plan(a, a, b)
        r = analysiere(p)
        self.assertEqual((r["gruppen"], r["gruppengroessen"], r["bruecken"]), (2, [2, 2], 0))
        (f,) = r["fugen"]
        self.assertEqual((f["durchgehend"], f["laengste"]), (2, 2))
        self.assertEqual(f["linien"], [{"x": 0, "y": 1, "richtung": "x", "laenge": 2}])
        mit = analysiere(p, bis=3)
        self.assertEqual((mit["gruppen"], mit["bruecken"]), (1, 0))
        self.assertEqual(mit["fugen"][0], f)
        self.assertEqual(mit["fugen"][1]["unten"]["ueberbrueckt"], 2)

    def test_senkrechte_fugen_mit_luecke_und_querrichtung(self):
        lage = [eins(x, y) for x in (2, 3) for y in (1, 2, 3, 5)]
        (f,) = analysiere(plan(lage, lage))["fugen"]
        self.assertEqual((f["durchgehend"], f["laengste"]), (8, 3))
        self.assertEqual(f["linien"][0], {"x": 3, "y": 1, "richtung": "y", "laenge": 3})
        self.assertEqual(sum(linie["laenge"] for linie in f["linien"]), f["durchgehend"])

    def test_rand_weder_als_ueberbrueckt_noch_durchgehend_zaehlen(self):
        r = analysiere(plan([eins(0), eins(1), eins(2)], [zwei(1), eins(3)]))
        (f,) = r["fugen"]
        self.assertEqual(f["unten"], {"gesamt": 2, "ueberbrueckt": 1, "offen": 1})
        self.assertEqual(f["oben"], {"gesamt": 1, "ueberbrueckt": 0, "offen": 1})
        self.assertEqual((f["durchgehend"], f["ohne_auflage"]), (0, 1))
        self.assertEqual((r["kontakte"], r["gruppengroessen"]), (2, [3, 1, 1]))

    def test_fliese_klemmt_nur_nach_unten(self):
        p = plan([eins(0), eins(1)], [["c", 0, 0, 2, 1]], [eins(0), eins(1)])
        p["pages"][1]["items"][0].extend([[], []])
        r = analysiere(p, bis=3)
        f, g = r["fugen"]
        self.assertEqual((f["unten"]["ueberbrueckt"], g["oben"]["offen"]), (1, 1))
        self.assertEqual((g["ohne_auflage"], r["kontakte"], r["gruppen"]), (2, 2, 3))
        self.assertEqual(r["bruecken"], 2)
        self.assertEqual([i["lage"] for i in r["engstellen"]], [1, 1])

    def test_spitzen_erfordern_einzelteil_oder_gemeinsame_fuge(self):
        # T mit drei Spitzen. Je zwei Platten vom Stamm in die Kreuzung
        # erzwingen zwei durchgehende Querfugen.
        stab = [["b", 1, 0, 1, 2], eins(0, 1), eins(2, 1)]
        quer = [eins(1), ["d", 0, 1, 3, 1]]
        p = plan(stab, stab)
        (f,) = analysiere(p)["fugen"]
        self.assertEqual(f["durchgehend"], 2)
        self.assertEqual(
            f["spitzen"],
            [
                {"x": 1, "y": 0, "quer": 2},
                {"x": 0, "y": 1, "quer": 1},
                {"x": 2, "y": 1, "quer": 1},
            ],
        )
        p = plan(stab, quer)
        p["parts"]["d"] = ["Plate 1 × 3", "Blue", "#000", "3623"]
        r = analysiere(p)
        self.assertEqual(r["fugen"][0]["durchgehend"], 0)
        self.assertEqual(r["fugen"][0]["spitzen"], f["spitzen"])
        self.assertEqual((r["gruppen"], r["bruecken"]), (1, 4))
        # Ein gerader Ausläufer ohne seitliche Abzweigung erzwingt keine Fuge.
        self.assertEqual(analysiere(plan([zwei(0)], [zwei(0)]))["fugen"][0]["spitzen"], [])
        self.assertIsNone(analysiere(plan(stab, [eins(0, 1)]))["fugen"][0]["spitzen"])

    def test_lange_kette_ohne_rekursionsgrenze(self):
        n = 1200
        unten = [zwei(x) for x in range(0, n, 2)]
        oben = [eins(0), *(zwei(x) for x in range(1, n - 1, 2)), eins(n - 1)]
        r = analysiere(plan(unten, oben))
        self.assertEqual((r["gruppen"], r["bruecken"], r["max_abtrennbar"]), (1, n, n // 2))
        self.assertEqual(r["engstellen"][0], {"lage": 1, "x": n // 2 - 1, "y": 0, "teile": n // 2})

    def test_einzelausfall_aller_kontakte_auf_zwei_mal_drei(self):
        raster = set(product(range(2), range(3)))
        for u, o in product(belegungen(raster), repeat=2):
            r = _sockel(u, o)
            ist = {(i["x"], i["y"]): i["teile"] for i in r["engstellen"]}
            kanten = {p: ((0, u[p]), (1, o[p])) for p in raster}
            self.assertEqual(ist, dict(ausfall(kanten)))
            self.assertEqual(len(ist), r["bruecken"])

    def test_einzelausfall_aller_mischungen_auf_zwei_noppen_sechs_lagen(self):
        # Unabhängiger Vergleich mit den tatsächlichen Ober- und Unterseiten.
        # Alle 244 Zerlegungen mit 1×1- und 1×2-Steinen oder -Platten.
        def mischungen(frei):
            if not frei:
                yield []
                return
            z, x = min(frei)
            for h, b in product((1, 3), (1, 2)):
                raum = set(product(range(z, z+h), range(x, x+b)))
                if raum <= frei:
                    for rest in mischungen(frei - raum):
                        yield [(x, b, z, z+h-1), *rest]

        anzahl = 0
        for teile in mischungen(set(product(range(1, 7), range(2)))):
            anzahl += 1
            lagen, oben = [[] for _ in range(6)], {}
            for i, (x, b, start, ende) in enumerate(teile):
                platte = eins(x) if b == 1 else zwei(x)
                lagen[ende-1].append(platte if start == ende else stein(x, b))
                for j in range(x, x+b):
                    oben[ende, j] = i
            p = plan(*lagen)
            for z in range(2, 7):
                r = analysiere(p, bis=z)
                kanten = {
                    (start-1, j): (oben[start-1, j], i)
                    for i, (x, b, start, _) in enumerate(teile) if 1 < start <= z
                    for j in range(x, x+b)
                }
                ist = {(e["lage"], e["x"]): e["teile"] for e in r["engstellen"]}
                self.assertEqual(ist, dict(ausfall(kanten)))
                self.assertEqual(r["kontakte"], len(kanten))
                self.assertEqual(r["teile"], sum(start <= z for _, _, start, _ in teile))
                self.assertEqual(r["bruecken"], len(ist))
                self.assertEqual(r["max_abtrennbar"], max(ist.values(), default=0))
                self.assertTrue(all(f["ohne_auflage"] == 0 for f in r["fugen"]))
        self.assertEqual(anzahl, 244)

    def test_aufbau_auf_gerippter_bodenplatte(self):
        p = plan([zwei(0.0)], [eins(0), eins(1)])
        p["parts"]["b"][0] += " with Underside Ribs"
        p["pages"][0]["items"][0].extend([[[1.5, 0.5], [0.5, 0.5]], []])
        self.assertEqual(analysiere(p)["kontakte"], 2)
        p["pages"][1]["items"] = [["b", 0, 0, 2, 1, 2]]
        with self.assertRaisesRegex(ValueError, "Platten"):
            analysiere(p)

    def test_ungueltige_geometrie(self):
        for bis in (0, 1, 3, 2.5):
            with self.subTest(bis=bis), self.assertRaises(ValueError):
                analysiere(plan([eins(0)], [eins(0)]), bis=bis)
        for lage in ([eins(0), eins(0)], [eins(0.5)], [eins(True)], [["a", 0, 0, 1, 2]]):
            with self.subTest(lage=lage), self.assertRaises(ValueError):
                analysiere(plan(lage, [eins(0)]))
        for details in (
            [[], []],
            [[[0.5, 0.5], [0.5, 0.5]], []],
            [[[0.5, 0.5], [1.5, 0.5]], [0, 1]],
        ):
            p = plan([zwei(0)], [zwei(0)])
            p["pages"][0]["items"][0].extend(details)
            with self.subTest(details=details), self.assertRaises(ValueError):
                analysiere(p)
        with self.assertRaises(ValueError):
            _sockel({(0, 0): 0}, {(1, 0): 0})
