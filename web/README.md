# Bestandsabgleich im Browser

Das eigenständige ES-Modul verarbeitet CSV-Text im Arbeitsspeicher. Es benötigt weder einen Server für die Berechnung noch weitere Bibliotheken. Die einbindende Seite stellt den vollständigen Bedarf als `Map` mit Elementnummern als Zeichenketten bereit. Aktive Suchfilter dürfen diese Referenz nicht verändern.

```js
import { bestellungLesen, abgleichen, fehlendeCsv } from './bestellung.mjs';

const soll = new Map([['346028', 24], ['6250216', 13]]);
const ist = bestellungLesen('elementId,quantity\n346028,21\n6250216,13');
const { fehlt, uebrig, fremd } = abgleichen(soll, ist);
console.log(fehlendeCsv(fehlt));  // Drei Stück von 346028 fehlen.
```

Bestätigte Mengen oder gezählten Bestand verwenden. Jede Elementnummer darf pro Datei nur einmal vorkommen. Eine fehlende Zeile zählt als null. Fehlerlisten und Zusatzspalten werden abgewiesen. Für große Listen die Aufteilung in getrennte Bestellungen mit der Python-CLI prüfen. Der Browserexport schreibt eine einzelne CSV.

Die automatischen Tests laufen im Projektverzeichnis mit `node --test web/*.test.mjs`.
