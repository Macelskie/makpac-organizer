# makpac-organizer

**Sag Claude, was in deinen MAKPAC soll, und du bekommst eine druckfertige Einlage:** jedes Teil in einer Mulde nach seiner Form, Schilder für außen, Bambu-Studio-Projekt, Gramm und Druckzeit.

*[English version](README.en.md)*

![Geöffneter Koffer mit Exzenterschleifer, Schleifscheiben, Staubbox und Adapter in passenden Mulden](docs/bilder/koffer_werkbank.jpg)

> **Stand: noch nicht gedruckt.** Alles hier ist am 3D-Modell geprüft, aber noch keine Einlage lag in einem echten Koffer. Miss vor dem Druck nach oder druck zuerst das kleinste Modul. Hast du eine gedruckt? [Schreib ein Issue](../../issues), auch wenn sie klemmt.

Das ist ein **Skill**, also eine Anleitung mit Werkzeugen für [Claude](https://claude.ai). Die Skripte laufen auch ohne Claude auf der Kommandozeile.

## Was herauskommt

- **Einlage** aus vier Modulen, die aufs Druckbett passen und im Koffer verbunden werden. Rundum geschlossen, wie ein Tiefziehteil
- **Drei Schilder**, zweifarbig: vorn Text, an den Seiten ein Symbol
- **Bambu-Studio-Projekt** mit benannten Platten, Farben und Einstellungen je Teil, dazu STL
- **Gewicht und Druckzeit** vor dem Druck, Ansichten aus zwölf Richtungen

Das Beispiel im Bild, Größe 2 mit Makita DBO180: rund 750 g PLA und 27 Stunden, davon knapp 600 g für die Einlage.

![Ansichten des fertigen Koffers](docs/bilder/ansichten.jpg)

## Loslegen

### Mit Claude

1. Unter [Releases](../../releases) `makpac-organizer.skill` herunterladen. Gibt es noch keines: den Ordner `makpac-organizer` als ZIP packen.
2. In Claude bei den Skills hochladen. In Claude Code genügt es, den Ordner nach `~/.claude/skills/` zu legen.
3. Zum Beispiel schreiben: *„Bau mir eine Einlage Größe 3 für meine Stichsäge, das 3D-Modell hängt an."*

Bietet dein Claude den Artefakt-Typ „3D Builds" an, entsteht dort ein Entwurf, den du drehen, öffnen und ändern kannst, mit Druckreihenfolge und Druckübersicht:

| Editor | Bauen | Druckübersicht |
|---|---|---|
| ![Koffer im Editor, Deckel offen](docs/bilder/koffer_offen.jpg) | ![Druck aller Teile, Schritt 1 von 3](docs/bilder/3d_builds_bauen.jpg) | ![Filament und Zeit je Platte](docs/bilder/3d_builds_druckuebersicht.jpg) |

### Ohne Claude

```sh
cd makpac-organizer
pip install -r requirements.txt
python3 scripts/makpac_einlage.py assets/beispiele/exzenterschleifer_g2.json --aus ~/koffer
```

Braucht Python ab 3.11. Für genaue Gramm- und Zeitangaben zusätzlich PrusaSlicer. Eigene Einlagen beschreibst du in einer kurzen JSON-Datei, siehe [einlage.md](makpac-organizer/references/einlage.md). Mit `--nur-planen` siehst du nach Sekunden, ob alles hineinpasst:

<img src="docs/bilder/plan.jpg" alt="Draufsicht mit Mulden, Fugen und Verbindern" width="480">

## An dich anpassen

Alles Persönliche steht in [`makpac-organizer/einstellungen/`](makpac-organizer/einstellungen), eine Datei je Thema. An die Skripte musst du dafür nicht.

| Datei | Darin |
|---|---|
| `drucker.json` | Modell, Bett, Düse, Farbwechsler |
| `filamente.json` | deine Rollen und wofür sie da sind |
| `druckwerte.json` | Schichthöhe, Wände, Füllung |
| `gestaltung.json` | Rand, Blockhöhe, Schilder, Schrift |
| `koffer.json` | eigene Koffermaße, falls du nachgemessen hast |

Ab Werk ist ein Bambu Lab P1S eingetragen. Einen anderen Bambu-Drucker mit einer Düse übernimmst du aus einem beliebigen gespeicherten Projekt:

```sh
python3 scripts/makpac_drucker.py --aus-3mf mein_projekt.3mf
```

Andere Marken bekommen STL statt eines Projekts. Getestet ist nur das Profil des P1S. Das Bett sollte mindestens etwa 235 × 235 mm haben.

## Symbole

![Elf Werkzeugsymbole](docs/bilder/symbole.jpg)

Fehlt eines, zeichnet der Symbolgenerator es aus einfachen Formen, aus dem 3D-Modell des Geräts oder aus einer SVG. Anleitung in [schilder.md](makpac-organizer/references/schilder.md).

## Was du wissen solltest

- Der Innenumriss stammt aus einem Koffermodell, das sein Autor selbst nicht maßstäblich nennt. Er ist an drei veröffentlichten Inlays für echte Koffer gegengeprüft. Rippenhöhe, Scharnierschiene und die Unterseite des Deckels sind abgeleitet oder geschätzt, siehe [masse.md](makpac-organizer/references/masse.md).
- Beim DBO180 sind Schleifer und Staubbox nach Bildern nachgebaut, nicht am Gerät gemessen.
- Vor dem Druck Gerät und Scheiben an ihre Stelle in den leeren Koffer stellen und den Deckel schließen.
- PLA wird ab etwa 60 °C weich, also nicht im Sommer im Auto lassen.

## Mitmachen

Am meisten helfen Rückmeldungen aus echten Koffern, neue Gerätemodelle in `assets/geraete/` und Symbole. Vor einem Pull Request: `pip install pytest`, dann `python -m pytest tests`.

## Dank und Lizenzen

**Danke an [suit](https://www.printables.com/@suit)** für [Makita MAKPAC Mini; Size 1, 2, 3 and 4](https://www.printables.com/model/493109-makita-makpac-mini-size-1-2-3-and-4-50-scale). Ohne dieses Koffermodell gäbe es keine Ansichten und keine Passungsprüfung. Schau vorbei und lass ein Like da, den kleinen Koffer kann man dort auch drucken.

| Was | Lizenz |
|---|---|
| Skripte, Anleitungen, Symbole, Gerätemodelle | [MIT](LICENSE) |
| Koffermodell und alle Bilder, die es zeigen | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.de), suit. **Nicht kommerziell**, laut Autor für private Nutzung |
| Schrift Barlow Condensed | [SIL Open Font License 1.1](makpac-organizer/assets/schrift/OFL.txt) |

Einzelheiten in [ATTRIBUTION.md](ATTRIBUTION.md). Die Schrift auf den Schildern im ersten Bild ist [La Femme Makita](https://www.dafont.com/de/la-femme-makita.font) von Eliot Truelove. Sie liegt nicht bei. Lade sie dort herunter und leg sie in den [Schriftordner](makpac-organizer/assets/schrift/LIESMICH.md), dann wird sie automatisch benutzt.

Privates Projekt, keine Verbindung zu Makita, Tanos, Bambu Lab oder Anthropic. MAKPAC, Makita und Systainer sind Marken ihrer Inhaber.
