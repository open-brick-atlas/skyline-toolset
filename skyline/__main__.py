"""Kommandozeile für python3 -m skyline."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from .bestand import abgleich, bedarf, bestell_csv, bestellungen, importiere, lesen, summen
from .bericht import kurzbericht
from .entwurf import entwerfe, ldraw
from .pruefung import pruefe_ldraw
from .verbund import analysiere


def argumente():
    parser = argparse.ArgumentParser(description="Skyline-Modelle prüfen und entwerfen")
    befehle = parser.add_subparsers(dest="befehl", required=True)
    pruefen = befehle.add_parser("pruefen", help="Teile je Schritt, Form und Farbe mit LDraw vergleichen")
    pruefen.add_argument("--ldraw", type=Path, required=True, help="Direktes LDraw-Modell (.ldr)")
    vergleichen = befehle.add_parser("abgleich", help="Bestellung oder Bestand mit dem Bauplan vergleichen")
    vergleichen.add_argument("dateien", type=Path, nargs="+", help="getrennte Lieferungen werden addiert")
    ziel = vergleichen.add_mutually_exclusive_group()
    ziel.add_argument("--pakete", type=Path, help="Fehlmengen in neuen Ordner aufteilen")
    ziel.add_argument("--fehlteile", type=Path, help="nur Fehlmengen als Bestell-CSV ausgeben")
    export = befehle.add_parser("export", help="vollständige Bestell-CSV auf stdout ausgeben")
    export.add_argument("--pakete", type=Path, help="Bestelllisten in neuen Ordner aufteilen")
    verbund = befehle.add_parser("verbund", help="Fugen und mögliche Zusammenlegungen prüfen")
    verbund.add_argument("--json", type=Path, help="alle Varianten mit Koordinaten speichern")
    verbund.add_argument("--ohne", action="append", default=[], help="Element als Ersatz ausschließen (wiederholbar)")
    verbund.add_argument("--streng", action="store_true", help="bei Vorschlägen im selben Schritt fehlschlagen")
    entwurf = befehle.add_parser("entwurf", help="Farbraster in Plan, LDraw und Bestellliste umsetzen")
    entwurf.add_argument("raster", type=Path)
    entwurf.add_argument("--ziel", type=Path, default=Path("ausgabe/entwurf"))
    for befehl in (pruefen, vergleichen, export, verbund):
        befehl.add_argument("--plan", type=Path, required=True)
    for befehl in (verbund, entwurf):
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


def main(args):
    if args.befehl in ("pruefen", "entwurf"):
        farben = lesen(Path(__file__).with_name("ldrawfarben.json"))
    if args.befehl in ("verbund", "entwurf"):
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
    if args.befehl == "pruefen":
        mengen = summen(bedarf(plan))
        pruefe_ldraw(plan, args.ldraw.read_text(encoding="utf-8-sig"), farben)
        print(f"LDraw stimmt je Schritt, Form und Farbe überein. {mengen.total()} Teile in {len(mengen)} Sorten.")
        return 0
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
