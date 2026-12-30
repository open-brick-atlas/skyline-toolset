"""Fugen und Zusammenlegungen an kleinen Gegenbeispielen."""

import unittest

from skyline.verbund import analysiere


def teil(name, farbe="Green"):
    return [name, farbe, "#abc", "1"]


def blatt(*teile, s=1, name="Insel", roof=False):
    return {"name": name, "s": s, "roof": roof, "items": list(teile)}


def plan(*seiten):
    return {"parts": {"a": teil("Plate 1 × 1"), "b": teil("Plate 1 × 2")},
            "pages": list(seiten)}


def eins(x=0, y=0, z=1, id_="a"):
    return [id_, x, y, 1, 1, z]


class VerbundTest(unittest.TestCase):
    def test_katalog_drehung_und_auswahl(self):
        p = plan(blatt(eins(), eins(1), eins(0, 1), eins(1, 1)))
        ohne = analysiere(p)
        self.assertEqual(len(ohne["kandidaten"]), 4)  # 2 waagrecht, 2 senkrecht
        self.assertEqual(len(ohne["auswahl"]), 2)
        r = analysiere(p, {"c": teil("Plate 2 × 2")})
        self.assertEqual(len(r["kandidaten"]), 5)
        self.assertEqual(r["auswahl"], [0])
        self.assertEqual(r["eingespart"], 3)
        k = r["kandidaten"][0]
        self.assertEqual((k["ersatz"], k["fugen"], k["durchgehend"]), ("c", 4, 0))
        self.assertNotIn("c", p["parts"])
        with self.assertRaisesRegex(ValueError, "Katalogdaten"):
            analysiere(p, {"b": teil("Plate 1 × 2", "Tan")})

    def test_keine_teilflaechen_oder_loecher(self):
        # Zweite Noppe eines längeren Teils außerhalb der Zielfläche.
        p = plan(blatt(eins(), ["b", 1, 0, 2, 1, 1]))
        self.assertFalse(analysiere(p)["kandidaten"])
        # Vier belegte Noppen, aber eine Lücke im 2 × 2.
        p = plan(blatt(eins(), eins(1), eins(1, 1), eins(2, 1)))
        del p["parts"]["b"]
        self.assertFalse(analysiere(p, {"c": teil("Plate 2 × 2")})["kandidaten"])

    def test_keine_fremden_teilsorten_oder_gruppen(self):
        for rechts in [blatt(eins(1), roof=True), blatt(eins(1), name="Schiff"),
                       blatt(eins(1, z=2)), blatt(eins(1.5)), blatt(eins(1) + [[], []]),
                       blatt(eins(1) + [[[.5, .5]], [1, 0]])]:
            with self.subTest(rechts=rechts):
                self.assertFalse(analysiere(plan(blatt(eins()), rechts))["kandidaten"])
        for spezial in [teil("Plate 1 × 1", "Blue"), teil("Brick 1 × 1"), teil("Tile 1 × 1"),
                        teil("Plate 1 × 1 Round"), teil("Plate 1 × 1 with Groove")]:
            p = plan(blatt(eins(), eins(1, id_="c")))
            p["parts"]["c"] = spezial
            with self.subTest(spezial=spezial):
                self.assertFalse(analysiere(p)["kandidaten"])
        p = plan(blatt(eins(), eins(1)))
        p["parts"]["b"] = teil("Plate 1 × 2", "Blue")
        self.assertFalse(analysiere(p)["kandidaten"])

    def test_ueber_schrittgrenze_nur_als_hinweis(self):
        p = plan(blatt(eins()), blatt(eins(1), s=2))
        r = analysiere(p)
        self.assertEqual(r["kandidaten"][0]["schritte"], [1, 2])
        self.assertFalse(r["auswahl"])
        self.assertEqual(r["eingespart"], 0)

    def test_durchgehende_fugen_an_steinen(self):
        # Zwei Steine von Höhe 1 bis 4, direkt über und unter einer Fuge.
        p = plan(blatt(eins(z=4, id_="c"), eins(1, z=4, id_="c"),
                       eins(), eins(1), eins(z=5), eins(1, z=5)))
        p["parts"].update(c=teil("Brick 1 × 1", "Tan"), d=teil("Brick 1 × 2", "Tan"))
        k = next(k for k in analysiere(p)["kandidaten"] if k["art"] == "Brick")
        self.assertEqual((k["ersatz"], k["durchgehend"]), ("d", 1))  # nicht doppelt
        del p["pages"][0]["items"][-2:]
        self.assertEqual(analysiere(p)["kandidaten"][0]["durchgehend"], 1)
        p["pages"][0]["items"][2:] = [["b", 0, 0, 2, 1, 1]]
        self.assertEqual(analysiere(p)["kandidaten"][0]["durchgehend"], 0)

    def test_stein_unterseite_und_katalog(self):
        p = plan(blatt(["b", 0, 0, 1, 2, 1]),
                 blatt(eins(z=4, id_="c"), eins(y=1, z=4, id_="c"), s=2))
        p["parts"]["c"] = teil("Brick 1 × 1")
        # Die Katalogplatte hat denselben Grundriss, aber die falsche Höhe.
        self.assertEqual(analysiere(p)["kandidaten"], [])
        (k,) = analysiere(p, {"d": teil("Brick 1 x 2")})["kandidaten"]
        self.assertEqual((k["ersatz"], k["auflage"], k["oben"]), ("d", 2, 4))
        p["pages"].append(blatt(eins(z=3), s=3))
        with self.assertRaisesRegex(ValueError, "Überlappende"):
            analysiere(p)

    def test_verbund_vor_stueckzahl(self):
        p = plan(blatt(eins(), eins(1), eins(0, z=2), eins(1, z=2),
                       eins(4), eins(5), eins(6)))
        r = analysiere(p, {"c": teil("Plate 1 × 3")})
        self.assertEqual(r["kandidaten"][0]["durchgehend"], 1)
        self.assertEqual(r["kandidaten"][2]["ersatz"], "c")

    def test_unmoegliche_standardgeometrie_bricht_ab(self):
        with self.assertRaisesRegex(ValueError, "Überlappende"):
            analysiere(plan(blatt(eins(), eins())))
        with self.assertRaisesRegex(ValueError, "Falsches Maß"):
            analysiere(plan(blatt(eins(id_="b"))))

    def test_auflage_nur_direkt_und_vor_schrittbeginn(self):
        for unten, erwartet in [((), 0), ((eins(), eins(1)), 2),
                                 ((eins(), eins(1, z=0)), 1)]:
            p = plan(blatt(*unten), blatt(eins(z=2), eins(1, z=2), s=2))
            r = analysiere(p)
            oben = next(k for k in r["kandidaten"] if k["oben"] == 2)
            self.assertEqual(oben["auflage"], erwartet)
        p = plan(blatt(eins(), eins(1), eins(z=2), eins(1, z=2)))
        self.assertTrue(all(k["auflage"] == 0 for k in analysiere(p)["kandidaten"]))

    def test_gesperrtes_element_als_ersatz(self):
        p = plan(blatt(eins(), eins(1)))
        self.assertTrue(analysiere(p)["auswahl"])
        self.assertFalse(analysiere(p, ohne=["b"])["kandidaten"])
        with self.assertRaisesRegex(ValueError, "Unbekannte"):
            analysiere(p, ohne=["z"])
