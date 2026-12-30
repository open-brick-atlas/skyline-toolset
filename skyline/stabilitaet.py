"""Noppenverbund rechteckiger Teile. Keine Last- oder Steifigkeitsrechnung."""

import re
from collections import defaultdict

from .verbund import _HOEHE, _zellen


def _ganz(wert):
    return type(wert) is int or (type(wert) is float and wert.is_integer())


def _unterste(name, z):
    """Erste belegte Plattenlage, ausgehend von der Oberkante z."""
    return z - _HOEHE["Brick"] + 1 if name.startswith("Brick ") else z


def _lagen(plan, bis, *, nur_platten=False):
    """Jedes Teil hat in allen belegten Noppenzellen dieselbe Nummer."""
    if bis is not None and (type(bis) is not int or bis < 2):
        raise ValueError("Mindestens zwei vollständige Lagen angeben")
    lagen = defaultdict(dict)
    glatt = set()
    anzahl = 0
    for seite in plan["pages"]:
        for element, x, y, b, t, z, *details in seite["items"]:
            name, _, _, _ = plan["parts"][element]
            if not isinstance(name, str) or type(z) not in (int, float):
                raise ValueError(f"Unbekannte Form oder Lage bei Element {element}")
            start = _unterste(name, z)
            if bis is not None and start > bis:
                continue
            if not all(map(_ganz, (x, y, b, t, z))) or start < 1:
                raise ValueError(f"Element {element} außerhalb des Noppenrasters")
            if nur_platten and not name.startswith("Plate "):
                raise ValueError("Für den Sockel sind zwei Lagen aus Platten erforderlich")
            x, y, b, t, z = map(int, (x, y, b, t, z))
            fliese = name.startswith("Tile ")
            if fliese:
                name = name.removesuffix(" with Groove")
            elif z == 1 and name.startswith("Plate "):
                # Die Rippen der Unterseite haben am Tisch keinen Noppenkontakt.
                name = name.removesuffix(" with Underside Ribs")
            form = re.fullmatch(r"(?:Plate|Tile|Brick) ([1-9][0-9]*) [×x] ([1-9][0-9]*)", name)
            if not form or seite.get("roof"):
                raise ValueError(f"Nur rechteckige Platten, Steine und Fliesen möglich, Element {element}")
            if sorted((b, t)) != sorted(map(int, form.groups())):
                raise ValueError(f"Falsches Maß für Element {element}")
            if details:
                soll = set() if fliese else {(i + 0.5, j + 0.5) for i, j in _zellen(0, 0, b, t)}
                punkte = details[0]
                if (
                    len(details) > 2
                    or any(details[1:])
                    or not isinstance(punkte, list)
                    or len(punkte) != len(soll)
                    or not all(isinstance(p, (list, tuple)) and len(p) == 2 for p in punkte)
                    or set(map(tuple, punkte)) != soll
                ):
                    raise ValueError(f"Abweichende Noppen oder Ausrichtung bei Element {element}")
            if fliese:
                glatt.add(anzahl)
            ende = z if bis is None else min(z, bis)
            for lage in range(int(start), ende + 1):
                feld = lagen[lage]
                for p in _zellen(x, y, b, t):
                    if p in feld:
                        raise ValueError(f"Überlappung in Lage {lage} bei {p}")
                    feld[p] = anzahl
            anzahl += 1
    if bis is None:
        bis = max(lagen, default=0)
        if not bis:
            raise ValueError("Leerer Bauplan")
    if len(lagen) != bis:
        raise ValueError(f"Mindestens eine Lage von 1 bis {bis} fehlt")
    return lagen, glatt, anzahl


def _kanten(feld):
    """Start-Ecke und Richtung der Innenfuge sowie die beiden angrenzenden Felder."""
    for (x, y), nr in feld.items():
        for q, kante in (((x + 1, y), (x + 1, y, "y")), ((x, y + 1), (x, y + 1, "x"))):
            if q in feld and nr != feld[q]:
                yield kante, (x, y), q


def _linien(kanten):
    """Gerade, lückenlose Abschnitte. T-Kreuzungen unterbrechen einen Lauf nicht."""
    linien = []
    for x, y, achse in sorted(kanten):
        dx, dy = (1, 0) if achse == "x" else (0, 1)
        if (x - dx, y - dy, achse) in kanten:
            continue
        n = 1
        while (x + n * dx, y + n * dy, achse) in kanten:
            n += 1
        linien.append({"x": x, "y": y, "richtung": achse, "laenge": n})
    return sorted(linien, key=lambda a: -a["laenge"])


def _spitzen(feld):
    """Erzwungene Einzelteile bei vollständigem Fugenversatz im gleichen Umriss.

    Ein Randfeld mit nur einem Nachbarn kann nur entlang der Richtung zu ihm
    verlängert werden. Geschieht das in BEIDEN Lagen, ist jede seitlich vom
    Nachbarn abzweigende Kante in beiden Lagen eine Fuge. Sonst braucht es
    mindestens eine 1×1-Platte an der Spitze. Die Abzweigungen verschiedener
    Spitzen können sich überdecken, ihre Anzahlen sind daher nicht additiv.
    """
    spitzen = []
    for x, y in feld:
        richtung = [(i, j) for i, j in ((1, 0), (0, 1), (-1, 0), (0, -1)) if (x + i, y + j) in feld]
        if len(richtung) == 1:
            ((i, j),) = richtung
            quer = sum((x + i + s * j, y + j - s * i) in feld for s in (-1, 1))
            if quer:
                spitzen.append({"x": x, "y": y, "quer": quer})
    return sorted(spitzen, key=lambda a: (a["y"], a["x"]))


def _fugen(z, unten, oben, kontakt):
    gemeinsam = set()

    def zaehle(lage, andere):
        gesamt = frei = kreuz = 0
        for kante, p, q in _kanten(lage):
            gesamt += 1
            if p not in kontakt or q not in kontakt:
                frei += 1
            elif andere[p] == andere[q]:
                kreuz += 1
            else:
                gemeinsam.add(kante)
        return {"gesamt": gesamt, "ueberbrueckt": kreuz, "offen": frei}

    a, b = zaehle(unten, oben), zaehle(oben, unten)
    linien = _linien(gemeinsam)
    return {
        "lage": z,
        "unten": a,
        "oben": b,
        "durchgehend": len(gemeinsam),
        "laengste": linien[0]["laenge"] if linien else 0,
        "linien": linien,
        "ohne_auflage": len(oben) - len(kontakt),
        "spitzen": _spitzen(unten) if len(unten) == len(kontakt) == len(oben) else None,
    }


def _verbund(graph):
    """Brücken per iterativer Tiefensuche. Mehrfachkontakte sind keine Engstellen.

    tief[v] ist die früheste vom Teilbaum v über eine Rückkante erreichbare
    Besuchsnummer. Bei tief[v] > zeit[u] ist u–v der einzige Teilübergang.
    """
    zeit = [-1] * len(graph)
    tief = [0] * len(graph)
    groesse = [1] * len(graph)
    nummer = 0
    stapel = []

    def beginne(v):
        nonlocal nummer
        zeit[v] = tief[v] = nummer
        nummer += 1
        stapel.append((v, iter(graph[v])))

    gruppen, engstellen = [], []
    for wurzel in range(len(graph)):
        if zeit[wurzel] != -1:
            continue
        bruecken = []
        beginne(wurzel)
        while stapel:
            u, nachbarn = stapel[-1]
            v = next(nachbarn, None)
            if v is None:
                stapel.pop()
                if stapel:
                    eltern = stapel[-1][0]
                    groesse[eltern] += groesse[u]
                    tief[eltern] = min(tief[eltern], tief[u])
                    kontakt = graph[eltern][u]
                    if tief[u] > zeit[eltern] and kontakt is not None:
                        bruecken.append((*kontakt, groesse[u]))
            elif zeit[v] == -1:
                beginne(v)
            elif len(stapel) < 2 or v != stapel[-2][0]:
                tief[u] = min(tief[u], zeit[v])

        zahl = groesse[wurzel]
        gruppen.append(zahl)
        for z, x, y, n in bruecken:
            engstellen.append({"lage": z, "x": x, "y": y, "teile": min(n, zahl - n)})
    engstellen.sort(key=lambda a: (-a["teile"], a["lage"], a["y"], a["x"]))
    return {
        "gruppen": len(gruppen),
        "gruppengroessen": sorted(gruppen, reverse=True),
        "bruecken": len(engstellen),
        "engstellen": engstellen,
        "max_abtrennbar": engstellen[0]["teile"] if engstellen else 0,
    }


def _kopple(graph, a, b, z, p):
    # Bei mehreren Kontakten desselben Paars trennt kein einzelner Ausfall.
    graph[a][b] = graph[b][a] = None if b in graph[a] else (z, *p)


def _sockel(unten, oben):
    """Schnelltest für zwei deckungsgleiche Plattenlagen, IDs ab 0 je Lage."""
    if unten.keys() != oben.keys() or not unten:
        raise ValueError("Deckungsgleiche, nicht leere Sockellagen erforderlich")
    versatz = max(unten.values()) + 1
    graph = [{} for _ in range(versatz + max(oben.values()) + 1)]
    for p, a in unten.items():
        _kopple(graph, a, versatz + oben[p], 1, p)
    return _verbund(graph)


def analysiere(plan, *, bis=2):
    """Analysiere Lagen 1 bis einschließlich bis, unabhängig von der Bauschrittfolge.

    bis=None wählt den Gesamtplan. Ein Stein belegt drei Plattenlagen. Bereits
    seine erste belegte Lage zählt ihn einmal, selbst wenn bis ihn schneidet.
    Kontakte oberhalb der Auswahl bleiben unberücksichtigt.

    Fugenlängen in Noppenabständen je Schnittstelle ab der unteren Lage.
    Überbrückt ist eine Fuge, wenn ein Teil der Gegenlage auf beiden Seiten
    greift. Ohne beidseitigen Kontakt gilt sie als offen. Eine glatte Fliese
    kann Kontakte nach unten, aber keine nach oben bilden.

    Ein Teil ist ein Graphknoten, jede greifende Noppe eine Kante. Engstellen
    nennen die Rasterzelle einer Einzelverbindung und die Teilezahl der kleineren
    Seite, die bei deren Ausfall vom Rest ihrer Gruppe getrennt wäre.

    Nur bei deckungsgleichen Lagen mit vollständigem Kontakt ist spitzen
    definiert. Ihre Anzahl begrenzt die Zahl der Einzelverbindungen nach unten,
    wenn allein diese zwei Lagen verbunden sind und keine Fugen übereinanderliegen.
    Weitere Lagen können Ausweichverbindungen schaffen.
    """
    lagen, glatt, anzahl = _lagen(plan, bis)
    bis = len(lagen)
    graph = [{} for _ in range(anzahl)]
    kontakte = 0
    fugen = []
    for z in range(1, bis):
        unten, oben = lagen[z], lagen[z + 1]
        # Nur reale Ober- und Unterseiten vergleichen. Im Inneren eines
        # Steins entstehen weder Noppenkontakte noch Fugen oder freie Zellen.
        innen = {p for p, nr in oben.items() if unten.get(p) == nr}
        if innen:
            unten = {p: nr for p, nr in unten.items() if p not in innen}
            oben = {p: nr for p, nr in oben.items() if p not in innen}
        kontakt = set()
        for p, b in oben.items():
            if p in unten and unten[p] not in glatt:
                a = unten[p]
                kontakt.add(p)
                _kopple(graph, a, b, z, p)
        kontakte += len(kontakt)
        f = _fugen(z, unten, oben, kontakt)
        if innen:
            f["spitzen"] = None
        fugen.append(f)
    return {"bis": bis, "teile": anzahl, "kontakte": kontakte, "fugen": fugen, **_verbund(graph)}
