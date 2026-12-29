# Masse und Warenwert aus dem Bauplan bestimmen

[Zurück zum Toolset](README.md) · [Berechnung](skyline/kosten.py) · [Tests](tests/test_kosten.py)

Das Werkzeug zählt alle Vorkommen im Plan, einschließlich mehrerer Blätter desselben Bauschritts. Die Form bestimmt die geschätzte Masse. Für den Preis zählt die vollständige Elementnummer einschließlich Farbe. Die Rechnung arbeitet offline mit einem datierten Profil. Damit bleibt der damalige Vergleich von zwei Entwürfen auch bei späteren Preisänderungen nachvollziehbar.

## Beispiel aus dem Repository

Die folgenden Angaben sind **synthetische Testdaten**. Die beiden Zielpfade müssen neu sein.

```sh
python3 -m skyline entwurf tests/daten/raster.json --katalog tests/daten/katalog.json --ziel ausgabe/muster
python3 -m skyline kosten --plan ausgabe/muster/plan.json --katalog tests/daten/kosten.json --json ausgabe/kosten.json --streng
```

Der Katalog beim Entwurf beschreibt Geometrie und Farbe. Beim Befehl `kosten` ist `--katalog` das separate [Preis- und Massenprofil](tests/daten/kosten.json). Es kann für alle Varianten eines Modells wiederverwendet werden.

## Profil und Einheiten

So lassen sich mehrere Angebote für dieselbe Sorte eintragen. Im Beispiel gibt es zwei Stück aus dem eigenen Vorrat und eine weitere Bezugsquelle. Alle Zahlen dieses Beispiels sind frei gewählt.

```json
{
  "stand": "2026-01-01",
  "hinweis": "Rechenbeispiel mit einem kleinen Vorrat",
  "formen": {
    "3023": {"mg": 370, "quelle": "Testwert"}
  },
  "angebote": {
    "302328": [
      {"anbieter": "Vorrat", "cent": 0, "limit": 2, "quelle": "Testbestand"},
      {"anbieter": "A", "cent": 10, "quelle": "Testangebot"}
    ]
  }
}
```

- `stand` bezeichnet den Stichtag, `hinweis` ist optional. Jede Masse und jedes Angebot hat eine eigene Quellenangabe.
- `formen` verwendet den LDraw-Schlüssel aus dem vierten Feld des Katalogeintrags im Plan, einschließlich etwaiger Buchstaben. `mg` ist die Masse eines vollständigen Teils in positiven ganzzahligen Milligramm. Ein Stein über drei Plattenlagen zählt einmal. Ein Wert je Form vernachlässigt Unterschiede durch Fertigungsvarianten, Pigmente und Messfehler.
- `angebote` enthält je Elementnummer eine Liste von Anbietern. `cent` bezeichnet den Stückpreis in ganzen Eurocent. Ein Nullpreis ist erlaubt, etwa für den Vorrat. `limit` begrenzt die verfügbare Menge dieses Angebots im gesamten Modell. Ohne Angabe nimmt die Rechnung für den Bedarf eine ausreichende Stückzahl an. Mit `limit: 0` lässt sich ein Angebot deaktivieren.
- Eine fehlende Masse oder ein fehlendes Angebot bleibt offen. Gleich große Teile anderer Farben erhalten keine stillschweigende Freigabe. Die Masse bezieht sich auf das gesamte gebaute Modell, auch wenn Teile schon im Vorrat liegen.

## Wie die Optimierung arbeitet

Für jede Sorte deckt das Werkzeug zunächst möglichst viele Teile und minimiert dabei den Warenwert. Es nutzt zuerst das billigste Angebot bis zur jeweiligen Mengengrenze. Bei gleichem Preis entscheidet die Reihenfolge der Anbieternamen. Solange Stückpreise konstant und Mengen je Angebot unabhängig sind, ist diese Lösung optimal. Jedes teurere Stück ließe sich sonst zum günstigeren Preis beziehen. Die Geometrie bleibt unverändert.

Für drei grüne Platten aus dem Beispiel würden zuerst die beiden vorhandenen Stücke verbraucht und dann zehn Cent für eine weitere Platte angesetzt. Ein zusätzliches weißes Exemplar derselben Form wäre bei der Masse erfasst, preislich aber offen.

Versand, Servicegebühren, Staffelpreise, Gesamtlimits je Anbieter, Verpackung, Mindestbestellwerte und Liefertermine bleiben außen vor. Die Zuordnung ist eine Rechengrundlage für den Angebotsvergleich. Sie löst keine Bestellung aus.

## Lücken erkennen und Beträge nachrechnen

`preis_cent` und `masse_mg` enthalten unabhängige Gesamtsummen. Wenn Daten fehlen, ist die betroffene Summe `null`. Die Teilsummen stehen in `bekannt_cent` und `bekannt_mg`, die ungedeckten Stückzahlen je Element in `ohne_preis` und `ohne_masse`. Die Liste `einkauf` nennt die Herkunft, Stückzahl und Kosten jeder Zuordnung. `anbieter_cent` fasst diese Beträge je Anbieter zusammen.

Mit `--streng` ergibt eine Datenlücke den Rückgabecode 1. Der JSON-Bericht wird auch dann geschrieben. Ohne diese Option bleibt der Rückgabecode bei Lücken 0. Ungültige Eingaben führen zu Code 2.

## Ein reales Profil aktualisieren

1. Den Bauplan und die bisher verwendete Profildatei aufbewahren. Einen neuen Stichtag für den Abruf festhalten.
2. Die Formnummer mit dem Teilekatalog abgleichen. Beim [Beispiel einer Platte 1 × 2](https://www.bricklink.com/v2/catalog/catalogitem.page?P=3023) die Angabe „Weight“ in Gramm mit 1.000 multiplizieren. Bei zusammengefassten Varianten die gewählte Entsprechung im Hinweis festhalten. Das Umrechnen in Milligramm erhöht die Genauigkeit der Quelldaten nicht.
3. Im [deutschen Pick-a-Brick-Katalog](https://www.lego.com/de-de/pick-and-build/pick-a-brick?designNumber=3023) alle Farben dieser Form öffnen. Die Elementnummer und Farbe mit dem Plan abgleichen und den Eurobetrag der konkreten Variante in Cent übernehmen. Die Preisspanne für die ganze Form reicht dafür nicht aus. Markt, URL, Stichtag und bekannte Mengengrenzen festhalten. Bei fehlender Verfügbarkeit das Angebot auslassen oder sperren.
4. Beide Entwürfe mit demselben Profil und `--streng` auswerten. Vor einem Kauf tatsächlichen Bestand, lieferbare Mengen, Gesamtpreis und Versand erneut prüfen.
