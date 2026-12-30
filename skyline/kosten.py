"""Katalogmasse und günstigster Warenwert für eine feste Stückliste."""

from collections import Counter
from datetime import date
import re

from .bestand import bedarf, summen


def _felder(obj, ort, pflicht, optional=()):
    if not isinstance(obj, dict) or set(pflicht) - obj.keys() or obj.keys() - set(pflicht) - set(optional):
        raise ValueError(f"{ort} benötigt {', '.join(pflicht)} und nur dokumentierte Felder")


def _text(wert, ort):
    if not isinstance(wert, str) or not wert.strip():
        raise ValueError(f"{ort} muss Text enthalten")


def _zahl(n, ort, minimum=0):
    if type(n) is not int or n < minimum:
        raise ValueError(f"{ort} muss eine ganze Zahl ab {minimum} sein")


def _pruefe(katalog):
    _felder(katalog, "Kostenprofil", ("stand", "formen", "angebote"), ("hinweis",))
    _text(katalog["stand"], "Stand")
    if date.fromisoformat(katalog["stand"]).isoformat() != katalog["stand"]:
        raise ValueError("Stand als JJJJ-MM-TT angeben")
    if "hinweis" in katalog:
        _text(katalog["hinweis"], "Hinweis")
    if not isinstance(katalog["formen"], dict) or not isinstance(katalog["angebote"], dict):
        raise ValueError("Formen und Angebote müssen JSON-Objekte sein")
    for nr, daten in katalog["formen"].items():
        _text(nr, "LDraw-Nummer")
        _felder(daten, f"Form {nr}", ("mg", "quelle"))
        _zahl(daten["mg"], f"Masse in mg für {nr}", 1)
        _text(daten["quelle"], f"Massenquelle für {nr}")
    for e, angebote in katalog["angebote"].items():
        if not isinstance(e, str) or not re.fullmatch(r"[1-9][0-9]*", e) or not isinstance(angebote, list):
            raise ValueError(f"Elementnummer mit Angebotsliste erwartet, erhalten {e!r}")
        gesehen = set()
        for a in angebote:
            _felder(a, f"Angebot für {e}", ("anbieter", "cent", "quelle"), ("limit",))
            _zahl(a["cent"], f"Stückpreis in Cent für {e}")
            if "limit" in a:
                _zahl(a["limit"], f"Stückzahlgrenze für {e}")
            _text(a["quelle"], f"Preisquelle für {e}")
            _text(a["anbieter"], f"Anbieter für {e}")
            name = a["anbieter"].strip().casefold()
            if name in gesehen:
                raise ValueError(f"Doppeltes Angebot für {e} von {a['anbieter']}")
            gesehen.add(name)


def analysiere(plan, katalog):
    """Minimiere je Element die Kosten bei maximaler Deckung, ohne Versand und Gebühren."""
    _pruefe(katalog)
    mengen = summen(bedarf(plan))
    ohne_masse, ohne_preis = {}, {}
    mg = cent = 0
    einkauf = []
    je_anbieter = Counter()
    for e, n in sorted(mengen.items()):
        teil = plan["parts"][e]
        if not isinstance(teil, (list, tuple)) or len(teil) != 4:
            raise ValueError(f"Element {e} benötigt Namen, Farbe, Farbwert und LDraw-Nummer")
        form = teil[3]
        _text(form, f"LDraw-Nummer für {e}")
        if form in katalog["formen"]:
            mg += katalog["formen"][form]["mg"] * n
        else:
            ohne_masse[e] = n
        rest = n
        angebote = katalog["angebote"].get(e, [])
        # Ohne Fixkosten oder Mengenstaffeln kann man stets zuerst das
        # günstigste Angebot ausschöpfen. Gleichstände bleiben reproduzierbar.
        for a in sorted(angebote, key=lambda a: (a["cent"], a["anbieter"])):
            anzahl = min(rest, a.get("limit", rest))
            if anzahl:
                betrag = anzahl * a["cent"]
                einkauf.append(dict(element=e, anbieter=a["anbieter"], anzahl=anzahl,
                                    stueck_cent=a["cent"], summe_cent=betrag, quelle=a["quelle"]))
                je_anbieter[a["anbieter"]] += betrag
                cent += betrag
                rest -= anzahl
            if not rest:
                break
        if rest:
            ohne_preis[e] = rest
    return dict(stand=katalog["stand"], hinweis=katalog.get("hinweis", ""),
                teile=mengen.total(), sorten=len(mengen), vollstaendig=not (ohne_preis or ohne_masse),
                masse_mg=None if ohne_masse else mg, preis_cent=None if ohne_preis else cent,
                bekannt_mg=mg, bekannt_cent=cent, ohne_masse=ohne_masse, ohne_preis=ohne_preis,
                einkauf=einkauf, anbieter_cent=dict(je_anbieter))


def kurzbericht(r):
    def wert(zahl, stellen, einheit, fehlt):
        a, b = divmod(zahl, 10**stellen)
        text = f"{a},{b:0{stellen}} {einheit}"
        if fehlt:
            return f"Teilsumme {text} · offen {sum(fehlt.values())} Teile in {len(fehlt)} Sorten"
        return text

    return "\n".join(filter(None, [
        f"{r['teile']} Teile in {r['sorten']} Sorten · Stand {r['stand']}",
        "Katalogmasse · " + wert(r["bekannt_mg"], 3, "g", r["ohne_masse"]),
        "Warenwert ohne Versand und Gebühren · " + wert(r["bekannt_cent"], 2, "EUR", r["ohne_preis"]),
        r["hinweis"],
    ]))
