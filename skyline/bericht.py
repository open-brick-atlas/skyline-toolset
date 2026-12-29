"""Zusammenfassung einer Verbundanalyse."""


def kurzbericht(r):
    quer = sum(len(k["schritte"]) > 1 for k in r["kandidaten"])
    wahl = [r["kandidaten"][i] for i in r["auswahl"]]
    if not r["kandidaten"]:
        return (f"{r['geprueft']} Standardteile geprüft, {r['uebersprungen']} ausgenommen. "
                "Keine Zusammenlegung mit dem gewählten Katalog gefunden.")
    voll = sum(k["auflage"] == k["breite"] * k["tiefe"] for k in wahl)
    return (f"{r['geprueft']} Standardteile geprüft, {r['uebersprungen']} ausgenommen. "
            f"{len(r['kandidaten'])} Möglichkeiten, davon {quer} über Schrittgrenzen. "
            f"{len(wahl)} Vorschläge im jeweiligen Schritt ohne doppelte Verwendung "
            f"von Originalteilen. Damit wären es {r['eingespart']} Teile weniger. "
            f"Bei {sum(k['durchgehend'] > 0 for k in wahl)} Vorschlägen entfällt mindestens "
            "eine Fuge, die sich in einer Nachbarlage fortsetzt. "
            f"{voll} der {len(wahl)} Vorschläge haben bereits vor dem Schritt volle Auflage auf Standardteilen.")
