"""Einen deckungsgleichen Zweilagen-Sockel in einer Baugruppe aufbauen."""

from collections import Counter


def _index(lage):
    feld = {}
    for i, (_, x, y, b, t) in enumerate(lage):
        if not all(type(k) is int for k in (x, y, b, t)) or min(b, t) < 1:
            raise ValueError("Ganzzahlige Plattenmaße erforderlich")
        for u in range(x, x + b):
            for v in range(y, y + t):
                if (u, v) in feld:
                    raise ValueError("Überlappende Platten")
                feld[u, v] = i
    return feld


def verriegeln(unten, oben, lose):
    """Liste von (fehlende Grundplatten, Deckplatte), voll unterfüttert.

    Eingaben je Lage als (Elementnummer, x, y, Breite, Tiefe). Ab dem zweiten
    Zug muss die Deckplatte eine bereits fixierte Grundplatte greifen.
    Wenn eine Erweiterung zulässig ist, schadet ihr Vorziehen keinem anderen
    Zug: Die Menge fixierter Platten kann nur wachsen. Für die Erreichbarkeit
    reicht daher pro Startplatte eine deterministische Reihenfolge.
    """
    if type(lose) is not int or lose < 1:
        raise ValueError("Mindestens eine lose Platte zulassen")
    a, b = _index(unten), _index(oben)
    if not a or a.keys() != b.keys():
        raise ValueError("Deckungsgleicher Sockel erforderlich")
    kontakt = [Counter() for _ in oben]
    for p, j in b.items():
        kontakt[j][a[p]] += 1

    def ort(j):
        _, x, y, w, h = oben[j]
        return (2 * x + w, 2 * y + h)

    start = [i for i, c in enumerate(kontakt) if len(c) <= lose]
    # Mit einer kleinen, gleich an mehrere Unterteile greifenden Platte beginnen.
    start.sort(key=lambda i: (len(kontakt[i]) == 1, len(kontakt[i]), -sum(kontakt[i].values()), i))
    for erste in start:
        fest, rest, folge = set(), set(range(len(oben))), []
        x, y = ort(erste)
        while rest:
            kandidaten = []
            for j in rest if fest else [erste]:
                c = kontakt[j]
                neu = c.keys() - fest
                if len(neu) > lose or (fest and len(neu) == len(c)):
                    continue
                griff = sum(c.values()) - sum(c[k] for k in neu)
                u, v = ort(j)
                kandidaten.append(
                    (len(neu) > 0, griff < 2, (u - x) ** 2 + (v - y) ** 2, len(neu), -griff, j)
                )
            if not kandidaten:
                break
            j = min(kandidaten)[-1]
            x, y = ort(j)
            folge.append(([unten[k] for k in sorted(kontakt[j].keys() - fest)], oben[j]))
            fest.update(kontakt[j])
            rest.remove(j)
        if not rest:
            return folge
    raise ValueError(f"Kein durchgehend verbundener Aufbau mit höchstens {lose} losen Grundplatten")
