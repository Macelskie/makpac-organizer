# Einlage mit Formmulden

Eine Einlage soll aussehen wie ein Tiefziehteil, nur gedruckt. Die Regeln hier sind an der Einlage für den Makita DBO180 über mehrere Runden entstanden.

## Was eine gute Einlage ausmacht

- **Jedes Teil hat eine Mulde nach seiner Form**, auch Zubehör wie Staubkorb oder Adapter. Rechteckige Fächer für Dinge mit eigener Form wirken wie ein Behelf. Fächer nur für Loses oder für Stapel, zum Beispiel Schleifscheiben.
- **Der Rest ist oben geschlossen.** Kleine Restfächer sind Staubfänger, große leere Fächer verschenkter Platz. Wird irgendwo viel frei, dort eher ein genanntes Teil großzügiger unterbringen als ein leeres Fach lassen.
- **Gleichmäßiger Rand**, 11 bis 14 mm zum Rand der Einlage und zwischen den Mulden. Darunter sieht es gedrängt aus. Wunschwert: `rand_mm` in `einstellungen/gestaltung.json`.
- **Fugen folgen dem Inhalt**, nicht umgekehrt. Erst die Mulden anordnen, dann die Fugen dazwischen durchführen, gern versetzt und mit ungleich großen Modulen. Grenze ist nur das Druckbett.
- **Nur einpacken, was genannt wurde.** Akku und Ladegerät nicht ungefragt einplanen, sie kosten viel Fläche. Einmal fragen, dann danach richten.
- **Liefert die Person einen Einsatz mit, kommt er vollständig hinein**, mit allen Fächern und Beschriftungen. Eine gekürzte Fassung nur, wenn sie das sagt oder der Platz nicht reicht.
- **Greifen:** Flache Teile höher legen, sodass sie etwas herausschauen, dazu zwei Fingermulden.

## Plan schreiben

`makpac_einlage.py` baut aus einer JSON-Datei den ganzen Entwurf: Mulden, geschlossene Module, Fugen, Verbinder, Koffer, Schilder. Vollständiges Beispiel: `assets/beispiele/exzenterschleifer_g2.json`.

| Feld | Bedeutung |
|---|---|
| `groesse`, `titel`, `text`, `symbol` | Koffer und Schilder |
| `rand` | Wunschrand in mm, sonst aus `gestaltung.json` |
| `kehlen` | `false` lässt die Hohlkehlen in den Seitenwänden weg |
| `blockhoehe` | Höhe der Einlage, sonst so hoch wie der Inhalt, höchstens der Wert je Größe aus `gestaltung.json` |
| `fugen` | nur falls die Suche nicht gefällt: `{"achse": "x", "haupt": -13.5, "a": 88, "b": 23.5}`. `achse` x heißt durchgehende Fuge von vorn nach hinten, `a` links davon, `b` rechts |
| `teile` | Liste, siehe unten |

Jedes Teil:

| Feld | Bedeutung |
|---|---|
| `name`, `titel` | `name` nur Kleinbuchstaben, Ziffern, _ |
| `modell` | STL oder 3MF, eine Datei oder Liste. Gesucht wird neben dem Plan, dann in `assets/geraete/` |
| `skala`, `drehen` | Maßstab und Drehung in Grad um X, Y, Z |
| `mitte` | Lage der Mitte im Koffer, vorn ist −y |
| `unten` | Unterkante des Teils über dem Kofferboden. Standard 6,5. Bis 1,2 herunter, wenn die Höhe knapp ist, dann bleibt der Boden darunter offen |
| `luft` | Spiel seitlich, eine Zahl oder `[längs, quer]`. 0,8 für exakte Modelle, 1,6 für nachgebaute, 2,5 bis 4 bei geschätzten Maßen |
| `griff` | `true` setzt zwei Fingermulden, `false` keine, oder eigene `[[x, y, rx, ry, tiefe], ...]` |
| `art` | weglassen für ein Gerät, `"einlage"` für einen fremden Einsatz, dessen Vertiefungen übernommen werden, `"scheiben"` für stehende Scheiben |
| `drucken` | `true`, wenn das Teil selbst mitgedruckt wird, zum Beispiel ein Adapter. Das Modell muss dann so liegen, wie es gedruckt wird, `drehen` betrifft nur die Lage im Koffer |
| `farbe` | Farbe des Teils in 3D Builds |
| `herkunft` | woher die Form stammt, steht später im Entwurf |

`scheiben` braucht `mitte`, `durchmesser` und `faecher` als `[["80", 18], ...]` (Beschriftung, Breite). Körnungen nie raten: aus einem gelieferten Einsatz lesen oder fragen.

```sh
python3 scripts/makpac_einlage.py plan.json --nur-planen                 # Tabelle und plan.png ansehen
python3 scripts/makpac_einlage.py plan.json --ausgleichen --nur-planen   # Abstände gleichmäßig machen, schreibt plan_ausgeglichen.json
python3 scripts/makpac_einlage.py plan.json --aus koffer                 # alles zum Drucken in einen Ordner
python3 scripts/makpac_einlage.py plan.json --ziel entwurf/project       # Entwurf für 3D Builds
```

Planen dauert Sekunden, Bauen Minuten. Also im Plan schieben, bis Tabelle und Bild stimmen, dann erst bauen. `--ausgleichen` schiebt nur, es dreht nicht, und lässt den ursprünglichen Plan unverändert. Bleibt es eng, ein Gerät um 90° drehen und Kleines in den freien Winkel daneben legen. So liegt im Beispiel der Adapter zwischen Gehäuse und Stutzen des DBO180, dort bewusst mit nur 6 mm Abstand.

Das Skript prüft den Plan zuerst und nennt alle Fehler auf einmal, auch vertippte Feldnamen. Es bricht ab, wenn eine Mulde in Wand oder Nachbar ragt, eine Fuge durch eine Mulde läuft, ein Modul nicht aufs Bett passt oder ein Verbinder zu wenig Material hat.

`--aus` schreibt: `stl/` in Drucklage, `einbau/` in Kofferlage für die Prüfung, `schilder/`, das Bambu-Projekt und `ansichten/`.

## Verbinder und Scharnierschiene

Verbinder werden erst im Koffer von oben gesteckt. **Hinter y = 105 geht das nicht**, dort ist die Scharnierschiene im Weg. Die Suche hält das ein, bei Hand-Änderungen selbst prüfen. Reihenfolge für die Person: hintere Module unter die Schiene schieben, vordere einsetzen, dann Verbinder. Teile, die hinter y = 112 ragen, gehen nur gekippt heraus, deshalb davor legen.

## Höhe und Deckel

Die Händlerhöhe (124 mm in Größe 2) ist die engste Stelle. Im Koffermodell ist der Deckel nicht überall gleich tief, am tiefsten hängt die Griffmulde in der Mitte. Die Tabelle nennt die Luft an der jeweiligen Stelle. Ragt ein Teil über die Händlerhöhe, ist das kein Fehler, aber eine Bitte wert: das echte Teil an die Stelle in den leeren Koffer stellen und den Deckel schließen. Das vor allem anderen sagen. Stehende 125er-Scheiben enden bei 129,5 mm.

`makpac_offene_aufnahme.py --nur-messen` rechnet mit geschlossenem Boden und nennt dann manchmal eine Größe zu viel. Der DBO180 kommt dort auf Größe 3, liegt mit `"unten": 1.2` aber in Größe 2, die Makita dafür auch vorsieht.

## Form ohne 3D-Modell

Zuerst `assets/geraete/` ansehen: DBO180 und Staubbox 135246-0 liegen dort, beide aus Bildern nachgebaut. Sonst:

1. Datenblatt, Handbuch und Teileliste. Fehlt ein Maß, nach **baugleichen Teilen mit anderer Nummer** suchen, sie haben oft vollständigere Angaben. Mehrere Händler vergleichen, Verpackungsmaße aussortieren.
2. Herstellerfotos von oben und Zeichnungen aus Patenten liefern die Proportionen. Maßstab über das **größte bekannte Maß** setzen, nie über ein kleines: 1 mm Fehler an einem 22-mm-Stutzen macht an 150 mm Länge schon 7 mm aus. Patentzeichnungen haben keine Millimeter, das auch so sagen.
3. Silhouetten aus zwei oder drei Ansichten zu einem Körper verschneiden, Kanten runden, als STL in den Plan. Luft nach Unsicherheit wählen.
4. Sagen, welches Maß geschätzt ist, und nach genau diesem einen fragen.

Neue Geräte, die so entstehen, gehören in `assets/geraete/`, damit sie beim nächsten Koffer da sind.

## Adapter

```sh
python3 scripts/makpac_adapter.py --messen aufsatz.stl alter_adapter.stl
python3 scripts/makpac_adapter.py --innen 35.5 22.5 --tiefe 46 30 --aus teile --name saugadapter
```

Bringt die Person Teile mit, die schon passen, geben sie das Maß vor. Genau übernehmen und **keine Passprobe** anbieten, die Teile sind der Beweis. Ohne solche Teile nach dem gemessenen Durchmesser fragen, dann ist eine kurze Probe sinnvoll. Die STL kommt als Teil in den Plan (`"drehen": [0, -90, 0]` legt sie hin), die `.part`-Datei als Druckteil in den Entwurf. Farbe `kleinteile`.
