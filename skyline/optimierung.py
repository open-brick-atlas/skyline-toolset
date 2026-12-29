"""Verlegevorschlag für zwei deckungsgleiche, einfarbige Plattenlagen."""

import json
import math
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from . import stabilitaet, verbund
from .bestand import bedarf

STANDARD = [[1, 200000, 0.6, 1.35, 1.4, 0.4]]


def _parameter(lauf):
    seed, n, platte, kontakt, temperatur, aufbau = lauf
    if (
        type(seed) is not int
        or not 0 <= seed < 2**32
        or type(n) is not int
        or not 1 <= n < 2**31
        or any(
            type(a) not in (float, int) or not math.isfinite(a) or a < 0
            for a in (platte, kontakt, temperatur, aufbau)
        )
        or temperatur == 0
    ):
        raise ValueError("Ungültige Parameter der Sockelsuche")
    return list(map(str, lauf))


def _zeilen(lagen, formen):
    x = max(i + b for _, i, j, b, t in lagen[0])
    y = max(j + t for _, i, j, b, t in lagen[0])
    yield f"{x} {y} {len(formen)}"
    for teil in formen:
        yield " ".join(map(str, teil))
    for lage in lagen:
        yield str(len(lage))
        for teil in lage:
            yield " ".join(map(str, teil))


def _schichten(plan):
    # Die Auflage des unveränderten Aufbaus kann zur Zielfunktion beitragen.
    stabilitaet._lagen(plan, 2, nur_platten=True)
    lagen = [[], [], []]
    for s in plan["pages"]:
        for t in s["items"]:
            z = stabilitaet._unterste(plan["parts"][t[0]][0], t[5])
            if z in (1, 2, 3):
                # Auch ein Stein mit Oberkante 5 liegt auf dem Sockel.
                lagen[int(z) - 1].append([t[0], *map(int, t[1:5])])
    if lagen[2]:
        stabilitaet._lagen(plan, 3)
    return lagen


def _kontrolle(katalog, lagen, feld, limit):
    if len(lagen) != 2 or sum(map(len, lagen)) > limit:
        raise ValueError("Ungültige Zahl von Lagen oder Platten")
    p = {
        "parts": katalog,
        "pages": [{"items": [[*t, z] for t in lage]} for z, lage in enumerate(lagen, 1)],
    }
    f, glatt, _ = stabilitaet._lagen(p, 2)
    if (
        glatt
        or f[1].keys() != feld
        or f[2].keys() != feld
        or stabilitaet.analysiere(p)["gruppen"] != 1
    ):
        raise ValueError("Sockel muss deckungsgleich und zusammenhängend sein")


def optimiere(plan, katalog=None, *, laeufe=None):
    """Ergebnis je Lage als [Element, x, y, Breite, Tiefe], ohne Schrittnummern.

    Der erste Lauf beginnt beim Eingabeplan, jeder weitere beim besten
    zulässigen Ergebnis des vorherigen. Das Teilelimit bleibt unverändert.
    Der Modellgenerator ist für die Bauschritte und alle Exporte zuständig.
    """
    bedarf(plan)
    parameter = [_parameter(l) for l in (STANDARD if laeufe is None else laeufe)]
    if not parameter:
        raise ValueError("Mindestens ein Suchlauf erforderlich")
    unten, oben, decke = _schichten(plan)
    lagen = [unten, oben]
    limit = len(unten) + len(oben)
    feld = stabilitaet._lagen(plan, 2)[0][1].keys()
    stamm = plan["parts"]
    farbe = stamm[unten[0][0]][1]
    typen = verbund._angebote(stamm, katalog or {})["Plate", farbe]
    formen = sorted({(e, b, t) for b, t, e in typen}, key=lambda p: (-p[1] * p[2], p))
    if any(
        not e.isascii() or not e.isdecimal() or not 0 < int(e) < 2**31 or str(int(e)) != e
        for e, _, _ in formen
    ) or any((e, b, t) not in formen or min(x, y) < 0 for lage in lagen for e, x, y, b, t in lage):
        raise ValueError(
            "Zwei einfarbige Standardplattenlagen mit numerischen Elementnummern erforderlich"
        )
    teile = {**stamm, **(katalog or {})}
    _kontrolle(teile, lagen, feld, limit)
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / "sockelsuche"
        quelle = Path(__file__).with_name("sockelsuche.cpp")
        try:
            subprocess.run(
                ["g++", "-std=c++17", "-O3", "-ffp-contract=off", str(quelle), "-o", str(exe)],
                check=True,
                capture_output=True,
                text=True,
            )
            for args in parameter:
                eingabe = "\n".join(_zeilen([*lagen, decke], formen)) + "\n"
                proc = subprocess.run(
                    [str(exe), *args, str(limit)],
                    input=eingabe,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                lagen = json.loads(proc.stdout)
                _kontrolle(teile, lagen, feld, limit)
        except subprocess.CalledProcessError as e:
            raise ValueError(f"Sockelsuche fehlgeschlagen · {e.stderr.strip()}") from e
    return lagen
