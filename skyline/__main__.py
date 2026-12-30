"""Kommandozeile für python3 -m skyline."""

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from . import stabilitaet
from .bericht import kurzbericht
from .bestand import abgleich, bedarf, bestell_csv, bestellungen, importiere, lesen, summen
from .entwurf import entwerfe, ldraw
from .pruefung import pruefe_ldraw
from .verbund import analysiere


def argumente():
    parser = argparse.ArgumentParser(description="Skyline-Modelle prüfen und entwerfen")
    befehle = parser.add_subparsers(dest="befehl", required=True)
    mass = befehle.add_parser("massstab", help="Gleichen Maßstab in Grundriss und Höhe verlangen")
    mass.add_argument("--plan", type=Path, required=True)
    pruefen = befehle.add_parser("pruefen", help="Teile je Schritt, Form und Farbe mit LDraw vergleichen")
    pruefen.add_argument("--ldraw", type=Path, required=True, help="Direktes LDraw-Modell (.ldr)")
    vergleichen = befehle.add_parser("abgleich", help="Bestellung oder Bestand mit dem Bauplan vergleichen")
    vergleichen.add_argument("dateien", type=Path, nargs="+", help="getrennte Lieferungen werden addiert")
    ziel = vergleichen.add_mutually_exclusive_group()
    ziel.add_argument("--pakete", type=Path, help="Fehlmengen in neuen Ordner aufteilen")
    ziel.add_argument("--fehlteile", type=Path, help="nur Fehlmengen als Bestell-CSV ausgeben")
    export = befehle.add_parser("export", help="vollständige Bestell-CSV auf stdout ausgeben")
    export.add_argument("--pakete", type=Path, help="Bestelllisten in neuen Ordner aufteilen")
    kosten = befehle.add_parser("kosten", help="Gewicht und Kosten aus dem Teilebedarf berechnen")
    kosten.add_argument("--katalog", type=Path, required=True, help="Gewichts- und Preisdaten als JSON")
    kosten.add_argument("--json", type=Path, help="Ergebnis als JSON speichern")
    kosten.add_argument("--streng", action="store_true", help="bei fehlenden Daten fehlschlagen")
    verbund = befehle.add_parser("verbund", help="Fugen und mögliche Zusammenlegungen prüfen")
    verbund.add_argument("--json", type=Path, help="alle Varianten mit Koordinaten speichern")
    verbund.add_argument("--ohne", action="append", default=[], help="Element als Ersatz ausschließen (wiederholbar)")
    verbund.add_argument("--streng", action="store_true", help="bei Vorschlägen im selben Schritt fehlschlagen")
    suche = befehle.add_parser("sockel", help="Anordnung der ersten beiden Plattenlagen optimieren")
    suche.add_argument("--laeufe", type=Path, help="optionale Suchparameter als JSON")
    suche.add_argument("--json", type=Path, required=True, help="Vorschlag für die beiden Lagen")
    halt = befehle.add_parser("stabilitaet", help="Fugen und kritische Noppenkontakte prüfen")
    umfang = halt.add_mutually_exclusive_group()
    umfang.add_argument("--bis", type=int, help="bis einschließlich dieser Plattenlage (Standard 2)")
    umfang.add_argument("--gesamt", action="store_true", help="alle Teile bis zur höchsten Oberkante prüfen")
    halt.add_argument("--json", type=Path, help="Befund inklusive Koordinaten speichern")
    halt.add_argument("--zusammenhaengend", action="store_true", help="eine einzige Baugruppe verlangen")
    halt.add_argument("--volle-auflage", action="store_true", help="unter jeder Zelle über dem Boden Kontakt verlangen")
    halt.add_argument("--max-fugen", type=int, help="erlaubte Summe deckungsgleicher Fugenabschnitte")
    halt.add_argument("--max-engstellen", type=int, help="erlaubte Zahl kritischer Einzelkontakte")
    halt.add_argument("--max-abtrennbar", type=int, help="größte erlaubte Teilgruppe bei Ausfall eines Einzelkontakts")
    halt.add_argument("--biegung", action="store_true", help="Sockelnachgiebigkeit im optionalen Federmodell berechnen")
    entwurf = befehle.add_parser("entwurf", help="Farbraster in Plan, LDraw und Bestellliste umsetzen")
    entwurf.add_argument("raster", type=Path)
    entwurf.add_argument("--ziel", type=Path, default=Path("ausgabe/entwurf"))
    for befehl in (pruefen, vergleichen, export, verbund, halt, suche, kosten):
        befehl.add_argument("--plan", type=Path, required=True)
    for befehl in (verbund, entwurf, suche):
        befehl.add_argument("--katalog", type=Path, required=befehl is entwurf,
                            help="Katalog oder Plan mit parts-Feld")
    return parser.parse_args()


def schreibe(ziel, text):
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with ziel.open("x", encoding="utf-8") as f:
        f.write(text)


def ordner(ziel, dateien):
    if ziel.exists() or ziel.is_symlink():
        raise ValueError("Bitte einen neuen Zielordner wählen")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ziel.parent) as tmp:
        for name, inhalt in dateien.items():
            schreibe(Path(tmp) / name, inhalt)
        Path(tmp).rename(ziel)
    n = sum(name.endswith(".csv") for name in dateien)
    print(f"{n} {'Bestelldatei' if n == 1 else 'Bestelldateien'} in {ziel}")


def als_json(daten):
    return json.dumps(daten, ensure_ascii=False, indent=2) + "\n"


def vergleiche_dateien(plan, args):
    quellen = {p.resolve() for p in args.dateien}
    if len(quellen) != len(args.dateien):
        raise ValueError("Dieselbe Datei wurde mehrfach angegeben")
    if args.fehlteile and args.fehlteile.resolve() in quellen | {args.plan.resolve()}:
        raise ValueError("Ausgabe darf keine Eingabedatei ersetzen")
    ist = Counter()
    for datei in args.dateien:
        ist.update(importiere(datei.read_text(encoding="utf-8-sig")))
    diff = abgleich(plan, ist)
    fehlt = {z["element"]: z["fehlt"] for z in diff if z["fehlt"]}
    print(f"{sum(fehlt.values())} fehlende Teile in {len(fehlt)} Sorten, "
          f"{sum(z['uebrig'] for z in diff)} zusätzliche Teile.")
    for z in diff:
        text = f"fehlen {z['fehlt']} ab Schritt {z['fehlt_ab']}" if z["fehlt"] else f"übrig {z['uebrig']}"
        if not z["soll"]:
            text += " (nicht im Modell)"
        print(f"{z['element']} · {z['name']} · {z['farbe']} · Soll {z['soll']}, Ist {z['ist']} · {text}")
    if args.fehlteile:
        schreibe(args.fehlteile, bestell_csv(fehlt))
    if args.pakete:
        ordner(args.pakete, bestellungen(fehlt))
    return int(bool(diff))


def halt_pruefen(plan, args):
    bedarf(plan)
    if any(n is not None and n < 0 for n in (args.max_fugen, args.max_engstellen, args.max_abtrennbar)):
        raise ValueError("Grenzwerte müssen nichtnegativ sein")
    bis = args.bis if args.bis is not None else 2
    r = stabilitaet.analysiere(plan, bis=None if args.gesamt else bis)
    if args.biegung:
        if r["bis"] != 2:
            raise ValueError("Das Federmodell gilt nur für die ersten beiden Lagen")
        from .biegung import analysiere as biegung
        r["biegung"] = [biegung(plan, beta=b) for b in (0.01, 0.1, 1.0)]
    if args.json:
        schreibe(args.json, als_json(r))
    print(f"{r['teile']} Teile · Baugruppen {r['gruppen']} · {r['kontakte']} Noppenkontakte")
    for f in r["fugen"]:
        z = f["lage"]
        print(f"Lage {z}/{z+1} · {f['durchgehend']} deckungsgleiche Abschnitte · "
              f"längste gemeinsame Fuge {f['laengste']} · {f['ohne_auflage']} Zellen ohne Auflage")
        for seite in ("unten", "oben"):
            a = f[seite]
            print(f"  {seite} · {a['ueberbrueckt']}/{a['gesamt']} überbrückt · {a['offen']} offen")
    print(f"Kritische Einzelkontakte {r['bruecken']} · maximal abtrennbare Teile {r['max_abtrennbar']}")
    for b in r.get("biegung", ()):
        print(f"Dimensionslose Nachgiebigkeit im Modell · β={b['beta']} · x={b['x']:.5g} · y={b['y']:.5g}")
    n = sum(f["durchgehend"] for f in r["fugen"])
    return int((args.zusammenhaengend and r["gruppen"] != 1)
               or (args.volle_auflage and any(f["ohne_auflage"] for f in r["fugen"]))
               or (args.max_engstellen is not None and r["bruecken"] > args.max_engstellen)
               or (args.max_abtrennbar is not None and r["max_abtrennbar"] > args.max_abtrennbar)
               or (args.max_fugen is not None and n > args.max_fugen))


def main(args):
    if args.befehl in ("pruefen", "entwurf"):
        farben = lesen(Path(__file__).with_name("ldrawfarben.json"))
    if args.befehl in ("verbund", "entwurf", "sockel"):
        katalog = lesen(args.katalog) if args.katalog else {}
        if not isinstance(katalog, dict) or not isinstance(katalog.get("parts", katalog), dict):
            raise ValueError("Katalog oder Plan mit parts-Feld erforderlich")
        katalog = katalog.get("parts", katalog)
    if args.befehl == "entwurf":
        plan = entwerfe(lesen(args.raster), katalog)
        modell = ldraw(plan, farben)
        pruefe_ldraw(plan, modell, farben)
        mengen = summen(bedarf(plan))
        dateien = {"plan.json": als_json(plan), "modell.ldr": modell, **bestellungen(mengen)}
        ordner(args.ziel, dateien)
        print(f"{args.ziel} · {len(plan['pages'])} Schritte, {sum(mengen.values())} Teile in {len(mengen)} Sorten.")
        return 0
    plan = lesen(args.plan)
    if args.befehl == "massstab":
        from .massstab import pruefe
        m = pruefe(plan)
        print(f"1× · 1 ∶ {m['nenner']:g} auf allen Achsen · {m['meter_pro_platte']:g} m je Platte")
        return 0
    if args.befehl == "kosten":
        from . import kosten
        r = kosten.analysiere(plan, lesen(args.katalog))
        if args.json:
            schreibe(args.json, als_json(r))
        print(kosten.kurzbericht(r))
        return int(args.streng and not r["vollstaendig"])
    if args.befehl == "pruefen":
        mengen = summen(bedarf(plan))
        pruefe_ldraw(plan, args.ldraw.read_text(encoding="utf-8-sig"), farben)
        print(f"LDraw stimmt je Schritt, Form und Farbe überein. {mengen.total()} Teile in {len(mengen)} Sorten.")
        return 0
    if args.befehl == "sockel":
        from .optimierung import optimiere
        if args.json.exists() or args.json.is_symlink():
            raise ValueError("Bitte eine neue Ausgabedatei wählen")
        lagen = optimiere(plan, katalog, laeufe=lesen(args.laeufe) if args.laeufe else None)
        schreibe(args.json, json.dumps(lagen, separators=(",", ":")) + "\n")
        print(f"Vorschlag für den Sockel · {sum(map(len, lagen))} Platten")
        return 0
    if args.befehl == "stabilitaet":
        return halt_pruefen(plan, args)
    if args.befehl == "abgleich":
        return vergleiche_dateien(plan, args)
    if args.befehl == "export":
        mengen = summen(bedarf(plan))
        if args.pakete:
            ordner(args.pakete, bestellungen(mengen))
        else:
            sys.stdout.write(bestell_csv(mengen))
        return 0
    bedarf(plan)
    r = analysiere(plan, katalog, ohne=args.ohne)
    if args.json:
        if args.json.resolve() in {args.plan.resolve(), (args.katalog or args.plan).resolve()}:
            raise ValueError("Ausgabe darf keine Eingabedatei ersetzen")
        schreibe(args.json, als_json(r))
    print(kurzbericht(r))
    return int(args.streng and bool(r["auswahl"]))


def cli():
    try:
        return main(argumente())
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as fehler:
        print(f"Fehler · {fehler}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(cli())
