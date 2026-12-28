# Schilder

## Maße (mm)

| | Größe 1 | Größe 2 | Größe 3 | Größe 4 |
|---|---:|---:|---:|---:|
| vorn | 164 × 49 | 164 × 100 | 164 × 153 | 164 × 253 |
| Seite | 158 × 49 | 158 × 100 | 158 × 153 | 158 × 253 |

Oben Radius 16,5, unten gerade Ecken, bündig mit der Unterkante des Koffers. Platte 2 mm, Schrift 1 mm erhaben, zusammen so tief wie das Feld im Nachbau (3 mm), damit der Koffer stapelbar bleibt. Größe 4 ist oben rund 5 mm kürzer als das Feld, weil sonst das 256er-Bett nicht reicht. Ein kleineres Schild passt auch auf größere Koffer.

**Das Schild folgt der Aussparung.** Am Koffermodell gemessen: Feldgrund vorn 165,0 mm, seitlich 159,0 mm breit, Höhe 100,5 mm in Größe 2, oben Radius 17,0, bei allen Größen gleich. Rundum bleiben 0,5 mm Spalt, deshalb ist der Radius 16,5 um denselben Mittelpunkt. Mit einem anderen Radius klafft es sichtbar in den Ecken. Wer `--breite` ändert, ändert den Radius mit: Radius Feld minus Spalt.

Vorn sitzen Schilder mit 164 × 100 auf Fotos an echten Koffern der Größe 2. Seitlich sind dort nur 156 mm belegt, 158 folgt aus dem Modell. Vor dem Druck die Breite des seitlichen Feldes einmal mit dem Lineal messen lassen: unter 158,5 mm dann `--seite seite --breite` passend wählen. Die anderen Höhen folgen aus gemessenen Feldhöhen minus 1 mm. Größe 1, 3 und 4 vor einer Serie einmal probedrucken.

## Optionen

| Option | Wirkung |
|---|---|
| `--text "A" "B"` | je Angabe eine Zeile, die Größe passt sich an |
| `--erste-groesser` | erste Zeile als Überschrift |
| `--symbol NAME` | akku, akkuschrauber, astsaege, bohrhammer, bohrmaschine, exzenterschleifer, loetkolben, oberfraese, schrauben, stichsaege, winkelschleifer oder eigene JSON |
| `--seite vorn/seite/beide` | Standard beide: vorn Text, Seite Symbol |
| `--beides` | Text und Symbol zusammen auf jedes Schild |
| `--farben "#1E1E1E" "#F4F4F4"` | Platte und Schrift, sonst aus `filamente.json` |
| `--schrift datei.ttf` | andere Schrift |
| `--breite`, `--hoehe`, `--radius`, `--radius-unten` | eigene Form |
| `--i-ohne-punkt` | siehe unten |

Gib immer Text und Symbol an, der Generator verteilt sie nach `gestaltung.json`, ab Werk vorn Text und an den Seiten das Symbol. Beide Seiten haben ein Feld, es gehören also drei Schilder dazu. PNG ansehen, bevor du abgibst. Meldet das Skript eine Versalhöhe unter 6 mm, den Text kürzen oder umbrechen.

## Symbolgenerator

Fehlt ein Symbol, mach eines. Drei Wege, das Ergebnis liegt danach in `assets/symbole/` und ist als `--symbol NAME` da:

```sh
python3 scripts/makpac_symbol.py --formen kreissaege.json --name kreissaege       # aus Formen zeichnen, sieht am besten aus
python3 scripts/makpac_symbol.py --modell geraet.stl --blick vorn --name hobel    # Umriss und Kanten eines 3D-Modells
python3 scripts/makpac_symbol.py --svg eigenes.svg --name logo                    # gefüllte Pfade einer SVG
python3 scripts/makpac_symbol.py --alle                                           # alle neu rechnen und auf einer Tafel zeigen
```

Formen wirken der Reihe nach, `plus` setzt Material, `minus` nimmt welches weg. Der Maßstab ist egal, das Skript passt ein:

```json
{"formen": [
  {"plus": "vieleck", "punkte": [[34,50],[92,50],[98,72],[40,80]], "rund": 3},
  {"plus": "rechteck", "von": [52,2], "bis": [104,16], "rund": 4},
  {"plus": "kreis", "mitte": [16,54], "r": 10},
  {"plus": "linie", "punkte": [[110,48],[122,48],[132,42]], "breite": 4},
  {"minus": "linie", "punkte": [[43,48],[43,82]], "breite": 1.8}
]}
```

`"drehen": Grad` geht bei jeder Form, `"offen": true` lässt Linienenden gerade. Die elf Symbole in `assets/symbole/` zeigen den Stil, sieben davon enthalten ihre Formen zum Abwandeln. Stil: Seitenansicht, eine klare Silhouette, große helle Flächen, dunkle Trennlinien zwischen den Baugruppen, drei Lüftungsschlitze, keine Schrift.

Vorschau immer ansehen. Das Skript meldet Linien und Lücken unter 1,2 mm, sie drucken unsauber. `--modell` taugt für Geräte mit markanter Seitenansicht, die richtige Blickrichtung ausprobieren. Keine fremden Symbole nachzeichnen, bei `--svg` nur eigene oder freie Vorlagen.

## Schrift

Dabei ist Barlow Condensed (SIL Open Font License). Wer es näher an der Werkzeugoptik mag, lädt La Femme Makita selbst herunter, siehe `assets/schrift/LIESMICH.md`. Liegt sie dort, nimmt der Generator sie von allein. Fehlt einer Schrift der Punkt auf dem kleinen i, springt das í ein. Großbuchstaben hintereinander sind schlecht lesbar, also „Akkuschrauber" statt „AKKUSCHRAUBER". Lange Wörter besser trennen: „Winkel-" / „schleifer".

Der Text ist frei. Von sich aus kein Markenlogo auf Schilder setzen, sondern sagen, was im Koffer ist.

## In 3D Builds

`makpac_vorlage.py` legt sie fertig an. Aufbau, falls du etwas änderst:

- `schildplatte.part` in Schwarz, `schild_motiv_vorn.part` und `schild_motiv_seite.part` in Weiß. Die Motive importieren `schild_vorn.svg` und `schild_seite.svg` aus dem Generator (`*_motiv.svg`). Die SVG-Seite ist so groß wie das Schild, das Motiv sitzt dadurch von selbst richtig.
- `schild_vorn.asm`, `schild_rechts.asm`, `schild_links.asm`: Platte und Motiv tragen `multicolor: true, piece: "schild"` und werden als ein Stück gedruckt. Das wirkt nur innerhalb derselben `.asm`.
- Links wird das Seitenschild gedreht, nicht gespiegelt.

## Drucken und kleben

- Am einfachsten über `makpac_druck.py`, dort liegen die Schilder mit P1S-Profil und richtigen Farben auf eigenen Platten. Die einzelne Schild-3MF enthält nur Form und Farben, Platte ist Filament 1, Schrift Filament 2.
- Ohne AMS: Filamentwechsel bei z = 2,0 mm.
- 0,2 mm Schicht, keine Stützen. PLA oder PETG. Bei Größe 4 Brim und Skirt aus.
- Kleben: Feld und Schild entfetten, leicht anschleifen, Sekundenkleber-Gel in kleinen Punkten.

## Quellen

- Symbole: eigene Zeichnungen
- Schrift: Barlow Condensed, The Barlow Project Authors, OFL 1.1
- Feldhöhen: „Editable Makita MakPac / Mbox Labels Type 1-4", JTimmermans, MakerWorld. Nur die Maße, keine Datei
