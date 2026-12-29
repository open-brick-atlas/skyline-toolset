"""Vergleich der bereitgestellten Dateien mit den einzelnen Verbaupositionen."""

from collections import Counter
import csv
import math

from .bestand import _zahl


def vergleiche(quelle, soll, ist):
    if soll != ist:
        details = [f"{k} erwartet {soll.get(k, 0)}, gefunden {ist.get(k, 0)}"
                   for k in sorted(set(soll) | set(ist)) if soll.get(k) != ist.get(k)]
        raise ValueError(f"{quelle} weicht ab\n" + "\n".join(details))


def pruefe_ldraw(plan, modell, farben):
    """Unabhängig von der Reihenfolge pro Schritt und der Elementnummer zählen."""
    soll, ist = Counter(), Counter()
    for seite in plan["pages"]:
        for e, *_ in seite["items"]:
            _, farbe, _, nr = plan["parts"][e]
            soll[seite["s"], nr, farben[farbe]] += 1
    s = 1
    for nummer, zeile in enumerate(modell.splitlines(), 1):
        f = zeile.split()
        if not f:
            continue
        if f == ["0", "STEP"]:
            s += 1
        elif f[0] == "0":
            continue
        elif f[0] == "1" and len(f) == 15 and f[-1].endswith(".dat"):
            if not all(math.isfinite(float(v)) for v in f[2:14]):
                raise ValueError(f"Ungültige Koordinaten in LDraw-Zeile {nummer}")
            ist[s, f[-1][:-4], int(f[1])] += 1
        else:
            raise ValueError(f"LDraw-Zeile {nummer} ist keine direkte Teilezeile oder Metainformation")
    vergleiche("LDraw (Schritt, Teil, Farbcode)", soll, ist)
    if s != plan["pages"][-1]["s"]:
        raise ValueError("Anzahl der LDraw-Schritte weicht vom Plan ab")


def pruefe_csv(datei, teile, soll, grenzen=None):
    """Auch falsche Beschriftungen, doppelte Zeilen und Abschnittstausch finden."""
    kopf = ["Elementnummer", "Teil", "Farbe", "Bezeichnung", "Anzahl"]
    if grenzen is not None:
        kopf = ["Abschnitt", "Erster Schritt", "Letzter Schritt"] + kopf
    ist = {}
    with datei.open(encoding="utf-8-sig", newline="") as f:
        zeilen = csv.reader(f, delimiter=";", strict=True)
        if next(zeilen, []) != kopf:
            raise ValueError(f"{datei.name} hat eine falsche Kopfzeile")
        for z in zeilen:
            ort = f"{datei.name}, Zeile {zeilen.line_num}"
            if len(z) != len(kopf):
                raise ValueError(f"{ort} hat eine falsche Spaltenzahl")
            e, nr, farbe, name, n = z[-5:]
            if e not in teile or [name, farbe, nr] != [teile[e][k] for k in (0, 1, 3)]:
                raise ValueError(f"{ort} hat falsche Stammdaten für Element {e}")
            key = e
            if grenzen is not None:
                gruppe, von, bis = z[:3]
                if (von, bis) != grenzen.get(gruppe):
                    raise ValueError(f"{ort} hat einen falschen Abschnitt oder Schrittbereich")
                key = (gruppe, e)
            if key in ist:
                raise ValueError(f"{ort} wiederholt {key}")
            ist[key] = _zahl(n, ort)
    vergleiche(datei.name, soll, ist)
