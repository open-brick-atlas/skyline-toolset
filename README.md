# Skyline Toolset

[Open Brick Atlas](https://github.com/open-brick-atlas) · [Juist](https://github.com/uwarring82/juist-skyline) · [Ibiza](https://github.com/open-brick-atlas/ibiza-skyline)

Mit dem Toolset lassen sich Klemmbausteinmodelle aus Farbrastern entwerfen, Bestelllisten gegen den Bauplan prüfen und größere zusammenhängende Platten oder Steine finden. Modell, Teilekatalog und Bestand bleiben im jeweiligen Projekt.

## Ein Maßstab für Grundriss und Relief

Für neue geografische Modelle von Open Brick Atlas gilt **Höhenfaktor 1×**. Eine Platte ist 3,2 mm hoch, der Noppenabstand beträgt 8 mm. Eine Platte bildet daher genau zwei Fünftel der Strecke einer Noppe ab. Der horizontale Maßstab kann je nach Landschaft variieren.

| Gebiet | Noppe | Platte | Maßstab |
|---|---:|---:|---:|
| [Eivissa](https://open-brick-atlas.github.io/ibiza-skyline/) | 400 m | 160 m | 1 ∶ 50.000 |
| [Metro Vancouver](https://open-brick-atlas.github.io/vancouver-skyline/) | 400 m | 160 m | 1 ∶ 50.000 |
| [Juist, geografische Referenz](https://uwarring82.github.io/juist-skyline/) | 180 m | 72 m | 1 ∶ 22.500 |

`python3 -m skyline massstab --plan plan.json` prüft die beiden positiven Zahlen `massstab.meter_pro_noppe` und `massstab.meter_pro_platte` und scheitert bei fehlender Angabe oder Überhöhung. Der Test eignet sich auch für andere horizontale Maßstäbe. Ältere freie Entwürfe können die übrigen Prüfungen weiterhin ohne geografische Metadaten nutzen.

[skyline.massstab](skyline/massstab.py) berechnet die vertikale Stufe und rundet Höhen ab dem Wasserspiegel auf die nächste Platte. Bei halben Stufen wird aufgerundet. Flache Landzellen dürfen bündig mit Wasser liegen. Die Modellprojekte überprüfen zusätzlich die tatsächliche Lage der Teile gegenüber dem Höhenraster. Sockel und symbolisch vergrößerte Bauwerke zählen nicht zur Geländehöhe.

## Erster Durchlauf

Python ab 3.12 genügt. Die Befehle funktionieren direkt aus diesem Verzeichnis. Für den Aufruf aus anderen Projekten kann man das Paket in einer virtuellen Umgebung mit `python3 -m pip install -e .` installieren. Der Befehl `skyline` entspricht dann `python3 -m skyline`.

```sh
python3 -m skyline entwurf tests/daten/raster.json --katalog tests/daten/katalog.json --ziel ausgabe/test
python3 -m skyline pruefen --plan ausgabe/test/plan.json --ldraw ausgabe/test/modell.ldr
python3 -m skyline abgleich --plan ausgabe/test/plan.json ausgabe/test/pick-a-brick.csv
python3 -m skyline verbund --plan ausgabe/test/plan.json --json ausgabe/varianten.json
python3 -m skyline kosten --plan ausgabe/test/plan.json --katalog tests/daten/kosten.json --streng
python3 -m unittest discover -s tests -v
```

Der [Testentwurf](tests/daten/raster.json) ergibt sechs Bauteile in drei Schritten. Zwei quer verlegte Platten überbrücken die Fuge im Boden. Darüber stehen zwei weiße Steine. Die [fiktiven Prüfdaten](tests/daten/kosten.json) setzen für jedes Teil genau ein Gramm und einen Cent an. Die Befehle legen Ausgabedateien und Zielordner neu an. Zum Wiederholen einen freien Namen wählen.

## Eigener Entwurf

Im [Raster](tests/daten/raster.json) entspricht jedes Zeichen einer Noppe, ein Punkt einer freien Stelle. Die Lagen folgen von unten nach oben. Jede Lage besteht aus Platten (`Plate`) oder Steinen (`Brick`) und benötigt oberhalb der ersten Lage volle Auflage. Der [Katalog](tests/daten/katalog.json) ordnet jeder Elementnummer eine Liste aus Bezeichnung, Farbe, Hex-Farbwert und LDraw-Formnummer zu. Die Farben müssen in der [Farbzuordnung](skyline/ldrawfarben.json) stehen. Als Katalog eignet sich auch ein vorhandener Bauplan mit `parts`.

Die Belegung beginnt an der ersten freien Zelle und wählt das größte passende Rechteck. Bei gleicher Fläche entscheiden überbrückte Fugen und dann die kompaktere Form. Die Suche korrigiert frühere Entscheidungen nicht. Fehlt eine passende Restform, bricht sie ab. Das LDraw-Modell setzt die lange Kante der Standardteile entlang der lokalen X-Achse voraus.

`plan.json` enthält `parts` und `pages`. Jede Seite hat einen Abschnitt `name`, eine Schrittnummer `s` ab eins und `items`. Ein Eintrag beginnt mit Elementnummer als Zeichenkette, x, y, Breite, Tiefe und Oberkante in Plattenhöhen. Die Rasterkoordinaten x und y beginnen bei null. Eine Platte auf dem Tisch endet in Lage 1. Ein Stein mit Oberkante 5 belegt die Lagen 3, 4 und 5. Der Entwurf ergänzt die lokalen Noppenpositionen und ein leeres Feld für Richtungspfeile. `pruefen` vergleicht direkte LDraw-Teilezeilen nach Schritt, Form und Farbe. Die räumliche Passung und die Zuordnung der Elementnummern zum Händler sind gesondert zu prüfen.

## Einkauf prüfen

Für eigene Webseiten steht der [Bestandsabgleich als lokales JavaScript-Modul](web/README.md) bereit.

```sh
python3 -m skyline export --plan plan.json --pakete ausgabe/einkauf
python3 -m skyline abgleich --plan plan.json privat/paket1.csv privat/paket2.csv --fehlteile privat/nachkauf.csv
```

- Der Export zählt die tatsächlichen Verbaupositionen je Elementnummer einschließlich Farbe. Für eine Einzeldatei `--pakete` weglassen und die Standardausgabe verwenden. Das Tool verwendet je Datei höchstens 200 Sorten und 999 Stück pro Sorte. Bei größeren Mengen verteilt `--pakete` die Positionen auf mehrere Dateien und prüft beim Wiedereinlesen die Summen.
- Für den Abgleich bestätigte Mengen oder gezählte Bestände einschließlich bereits verbauter Teile als UTF-8-CSV verwenden. Die Kopfzeile lautet `elementId,quantity` oder `Elementnummer;Anzahl`. Je Element eine positive ganze Menge pro Datei, bei null die Zeile weglassen. Mehrere Dateien werden addiert. Bestellung und zugehörige Lieferung deshalb getrennt prüfen.
- Der erste Engpass folgt aus der Bauschrittfolge. Nur positive Fehlmengen kommen in die Nachkaufliste. Für mehrere Nachkaufdateien `--pakete` anstelle von `--fehlteile` wählen. Die Verzeichnisse `privat/` und `ausgabe/` sind in Git ignoriert.
- Ab Version 0.3.0 berechnet `python3 -m skyline kosten --plan plan.json --katalog kosten.json` [Gewicht und Preis](KOSTEN.md) mit einem eigenen Datenkatalog. Mit `--streng` führen fehlende Angaben zu Rückgabecode 1.

## Größere Teile prüfen

`verbund` sucht gleichfarbige Standardteile derselben Art, Höhe und desselben Abschnitts, die gemeinsam ein vollständiges Rechteck bilden. Ersatzteile stammen aus dem Plan und optional aus `--katalog`. Mit `--ohne ELEMENTNUMMER` lässt sich ein Ersatz sperren. Sonderformen, Dachgruppen und versetzte Teile ohne passendes Raster bleiben ausgenommen.

Die JSON-Ausgabe enthält alle `kandidaten`. Die nullbasierten Indizes in `auswahl` bezeichnen Vorschläge innerhalb desselben Schritts ohne doppelte Verwendung von Ausgangsteilen. Vorrang haben Fugen, die sich direkt oben oder unten fortsetzen, danach die Zahl der ersetzten Teile, die gesamte Fugenlänge und die Fläche. `auflage` zählt Noppen auf Standardteilen, die vor dem frühesten betroffenen Schritt verbaut sind. Die Auswahl ist eine Heuristik. Montagefolge, Verbindung aller Baugruppen und Festigkeit am Modell prüfen.

Für CI liefert der Abgleich bei jeder Mengenabweichung Code 1, ebenso `verbund --streng` bei mindestens einem ausgewählten Vorschlag. Erfolgreiche Läufe liefern Code 0, ungültige Daten oder fehlerhafte Aufrufe Code 2.

## Sockel und Gesamtmodell untersuchen

Die erste Prüfung umfasst standardmäßig die beiden Sockellagen. Die zweite bezieht auch die beiden Steine im [Testentwurf](tests/daten/raster.json) ein. Sie haben je eine einzige Verbindungsnoppe. Entsprechend steigt die Zahl kritischer Kontakte von null auf zwei.

```sh
python3 -m skyline stabilitaet --plan ausgabe/test/plan.json --bis 2 --json ausgabe/kontakte.json
python3 -m skyline stabilitaet --plan ausgabe/test/plan.json --gesamt --volle-auflage --zusammenhaengend --max-fugen 0 --max-engstellen 2 --max-abtrennbar 1
```

[Die Analyse](skyline/stabilitaet.py) berücksichtigt rechteckige Platten, glatte Fliesen und ab Version 0.3.0 auch rechteckige Standardsteine. `--gesamt` bzw. `stabilitaet.analysiere(plan, bis=None)` ermittelt die höchste Oberkante im gesamten Plan. Das bleibt gültig, wenn der letzte Bauabschnitt niedriger ist als ein bereits fertiges Dach. `--bis N` beschränkt die Auswertung auf die ersten N Plattenlagen. Schneidet die Grenze einen Stein, wird er ab seiner ersten belegten Lage einmal gezählt. Die Kontakte darüber bleiben außerhalb der Auswahl.

An jeder Schnittstelle zählen nur tatsächliche Ober- und Unterseiten. Im Inneren eines Steins entstehen keine zusätzlichen Noppenkontakte, Fugen oder Zellen ohne Auflage. Eine Fuge ist die Kante zwischen zwei benachbarten, unterschiedlichen Teilen derselben Lage. Ein Abschnitt ist einen Noppenabstand lang. Ein durchgehendes Teil der Gegenlage überbrückt die Fuge, wenn es an beiden Seiten Kontakt hat. Getrennte Teile beiderseits derselben Kante ergeben einen deckungsgleichen Abschnitt. Fehlt auf einer Seite der Kontakt, ist der Abschnitt offen. Die beiden Richtungen werden getrennt gezählt. Der Grenzwert für deckungsgleiche Abschnitte zählt jede Kante nur einmal je Lagenpaar.

Jedes Teil ist ein Knoten, jeder vertikale Noppenkontakt eine Verbindung. Eine **kritische Noppe** ist die einzige Verbindung zwischen zwei Teilgruppen. Das Entfernen dieses einen Kontakts trennt die Gruppe. Zwei Noppen am selben Teilepaar schützen gegen diesen Einzelausfall. Die JSON-Datei enthält die Rasterkoordinaten, die Teilezahl der kleineren Seite und die Länge der gemeinsamen Fugen. Bei deckungsgleichen Plattenlagen zeigt sie auch Randspitzen, die für vollständigen Fugenversatz eine 1 × 1-Platte benötigen. Diese Untergrenze gilt für das isolierte Lagenpaar. Weitere Lagen können Kontakte überbrücken.

`--max-engstellen` begrenzt die Zahl kritischer Noppen. `--max-abtrennbar` begrenzt die größte dabei abtrennbare Teilgruppe in Stück. Die Kontakte entlang desselben Turms können ineinander verschachtelte Gruppen trennen. Ihre Größen lassen sich daher nicht zu einer Zahl gefährdeter Bauteile addieren. `--volle-auflage` verlangt an jeder Unterseite über dem Boden durchgehend greifende Noppen. Diese Prüfung betrachtet die fertige Geometrie unabhängig von der Montagefolge.

Schlägt eine der gewählten Prüfungen fehl, liefert das Programm Code 1. Bei ungültigen Plänen oder nicht unterstützten Teilen in den untersuchten Lagen gilt Code 2. Die Tests simulieren unter anderem jeden möglichen Einzelkontaktverlust für 484 Paare kleiner Plattenbelegungen und für alle 244 Mischungen aus Platten und Steinen auf zwei Noppen mit sechs Lagen.

### Sockel abschnittsweise aufbauen

Die Funktion [`skyline.baufolge.verriegeln(unten, oben, lose)`](skyline/baufolge.py) plant für zwei deckungsgleiche Lagen die Reihenfolge der Montage. Jede Lage enthält die Platten als `[Elementnummer, x, y, Breite, Tiefe]`. `lose` begrenzt, wie viele neue Grundplatten vor einer Deckplatte auf dem Tisch ausgerichtet werden müssen. Jeder zurückgegebene Eintrag enthält zunächst die Liste dieser Grundplatten und danach die vollständig unterstützte Deckplatte. Ab der zweiten Deckplatte bleibt der bis dahin montierte Sockel nach jedem solchen Vorgang zusammenhängend. Bleibt die Suche für alle möglichen Startplatten erfolglos, meldet die Funktion einen Fehler. Die Rechnung prüft keine Greifräume und keine Klemmkräfte.

### Platten neu anordnen

```sh
python3 -m skyline sockel --plan plan.json --katalog katalog.json --json ausgabe/sockel.json
```

Die optionale [Suche](skyline/optimierung.py) benötigt g++ mit C++17. Sie kompiliert den mitgelieferten [Quelltext](skyline/sockelsuche.cpp) in einem temporären Verzeichnis. Sie erwartet zwei zusammenhängende, deckungsgleiche Lagen aus einfarbigen Standardplatten mit ganzzahligen, nichtnegativen Koordinaten. Ein vorhandener Aufbau in der dritten Lage bleibt fest. Auch die Unterseiten dort beginnender Steine gehen in die Fugenbewertung ein. Aktuelle Grenzen sind 1.024 × 1.024 Rasterplätze, 4.000 Sockelplatten, 1.024 orientierte Formate und positive 32-Bit-Elementnummern mit Vorzeichen.

Kleine Ausschnitte werden bevorzugt an Schwachstellen geöffnet und in wechselnden Richtungen neu belegt. Simuliertes Abkühlen erlaubt vorübergehend auch schlechtere Lösungen. Die Auswahl beschränkt sich auf zusammenhängende Belegungen mit höchstens der ursprünglichen Teilezahl. Die beiden Listen im Ergebnis enthalten je Platte `[Elementnummer, x, y, Breite, Tiefe]`. Der ursprüngliche Plan bleibt unverändert. Vor der Übernahme müssen die neuen Bauschritte, die LDraw-Datei und die Bestellliste im Modellprojekt gemeinsam neu erzeugt und geprüft werden.

Optional nimmt `--laeufe datei.json` eine Liste von Suchläufen entgegen. Ein Beispiel für einen Lauf ist `[[1, 200000, 0.6, 1.35, 1.4, 0.4]]`. Die sechs Werte sind Startwert, Zahl der Versuche, Kosten je Platte, Kosten je kritischer Noppe, Starttemperatur und Kosten je deckungsgleichem Abschnitt zwischen zweiter und dritter Lage. Die Kosteneinheit ist ein deckungsgleicher Abschnitt im Sockel. Weitere Strafkosten gelten für größere abtrennbare Zweige, getrennte Gruppen und Budgetüberschreitungen. Die heuristische Suche kann je nach Startwert und Plattform unterschiedliche Lösungen finden. Der zuletzt geprüfte Vorschlag sollte deshalb im Modellprojekt versioniert werden.

### Biegung vergleichen

```sh
python3 -m pip install ".[mechanik]"
python3 -m skyline stabilitaet --plan plan.json --biegung --json ausgabe/biegung.json
```

Das optionale [Federmodell](skyline/biegung.py) betrachtet zwei zusammenhängende, deckungsgleiche Plattenlagen. Die Funktion `skyline.biegung.vergleiche(alt, neu)` verlangt denselben Umriss in beiden Plänen. Jede Platte ist ein starrer Körper mit einer vertikalen Verschiebung und zwei Neigungen. Jede Noppe koppelt die beiden Platten durch eine vertikale Feder und zwei Drehfedern. Ein Paar entgegengesetzter Einheitsmomente belastet die äußeren Fünftel der Fläche in x- bzw. y-Richtung. Die Referenzplatte entfernt die drei starren Bewegungen. Die Rechnung prüft das Kräfte- und Momentengleichgewicht im vollständigen System sowie die Reziprozität.

Die dimensionslose Nachgiebigkeit ist die Arbeit des Lastvektors an der berechneten Verschiebung, also das Doppelte der gespeicherten Energie. Kleinere Werte bedeuten bei derselben Last weniger Verformung. Mit Noppenabstand a, vertikaler Steifigkeit k und Drehsteifigkeit kᵣ ist β = kᵣ/(k a²). Die Werte 0,01, 0,1 und 1 dienen der Sensitivitätsanalyse. Sie sind frei gewählt. Die Rechnung erfasst weder die Biegung einzelner Platten noch Spiel, Abrutschen, Ablösen, das Gewicht des Aufbaus oder die Transportbedingungen. Eine Traglast oder Bruchgrenze lässt sich daraus nicht ableiten.

## Herkunft

Die Version 0.1.0 entstand aus den [Werkzeugen für Juist](https://github.com/uwarring82/juist-skyline/tree/d069e19c19f277ee49dd6ceb98892684ab22859b/werkzeuge/skyline). Die Tests dieses Repositorys arbeiten mit einem kleinen eigenen Raster. Die Modelle prüfen ihre Baupläne getrennt mit einer im jeweiligen Workflow festgelegten Werkzeugversion.

[MIT-Lizenz](LICENSE) · © 2026 uwarring82
