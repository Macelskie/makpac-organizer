# Offene Fächer in 3D Builds

Für Kleinkram ohne eigene Form und um ein Modell zu vermessen. Für alles andere ist die geschlossene Einlage aus `makpac_einlage.py` die bessere Wahl. Dieser Weg braucht den Artefakt-Typ „3D Builds", STL schreibt er nicht.

`makpac_vorlage.py` legt Koffer, Einsatz mit offenen Fächern, Schilder, Farben, Ansichten und Drucker in einem Schritt an. Danach in `einsatz.part` die Fächer festlegen (`laengs_y`, `quer_x`).

## Einzelnes Gerät in die Vorlage setzen

Gibt die Person ein 3D-Modell (STL, 3MF, oder STEP über den Import von 3D Builds) oder ein Inlay eines anderen, entsteht daraus die Aufnahme:

```sh
python3 scripts/makpac_offene_aufnahme.py --modell schleifer.stl --nur-messen
python3 scripts/makpac_vorlage.py --groesse 2 --titel "Exzenterschleifer" --text "Exzenter-" "schleifer" --symbol exzenterschleifer --ziel entwurf/project
python3 scripts/makpac_offene_aufnahme.py --modell schleifer.stl --name schleifer --projekt entwurf/project --mitte -30 -5
python3 scripts/makpac_offene_aufnahme.py --modell fremdes_inlay.stl --art einlage --name akkus --projekt entwurf/project --mitte 90 0
```

1. **Messen und ansehen.** `--nur-messen` nennt Maße, kleinste Koffergröße und Lagen. Rendere das Modell einmal und prüfe, ob es so liegt, wie man es ablegen würde, sonst `--drehen X Y Z`. Vergleiche die Länge mit dem Datenblatt: Viele Modelle aus dem Netz sind in Zoll, verkleinert oder nur ähnlich. Dann `--skala` setzen oder es sagen.
2. **Art wählen.** `geraet`: Das Modell ist das Gerät selbst. `einlage`: Das Modell ist ein Einsatz mit Mulden, die Mulden werden übernommen und in unseren Koffer mit unserem Boden, Rand und Verbindern gesetzt. Mehrteilige Inlays gemeinsam angeben (`--modell a.stl b.stl`), aber nur, wenn die Dateien schon zusammengesetzt liegen. Bei einem Inlay für einen anderen Koffer nur die Mulde des Geräts nehmen, nicht dessen Rand.
3. **Platzieren.** `--mitte` schiebt die Aufnahme, das Skript bricht ab, wenn sie in Wand oder Nachbar ragt oder zu hoch ist. Fachwände und Verbinder weichen von selbst aus. Für jedes weitere Gerät noch einmal mit anderem `--name` aufrufen, gleicher Name ersetzt die alte Aufnahme.
4. **Verfeinern.** `--versenkt` ist die Tiefe im Block (Standard 60 % der Höhe), `--luft` das Spiel (0,8 mm für exakte Modelle, 1,5 bis 2 mm für Modelle unbekannter Herkunft). Kabel, Stecker, Akku und Staubbeutel fehlen in Modellen oft: nachfragen oder Platz lassen. Restliche Fächer in `einsatz.part` für Zubehör einteilen.
5. **Prüfen.** Nach dem Bauen darf das Gerät (`geraet_NAME`) keinen Einsatz und keinen Verbinder überschneiden. Dann weiter mit `pruefe`.

Die Tasche wird von unten nach oben nie enger, das Gerät lässt sich also immer senkrecht herausheben. Zwei Griffmulden sitzen quer zur langen Seite, `--ohne-griff` lässt sie weg. Fremde Inlays haben eigene Lizenzen: für den eigenen Koffer in Ordnung, vor dem Weitergeben die Lizenz lesen und das der Person sagen.
