---
name: makpac-organizer
description: Baut druckfertige Einlagen, Schilder und Ansichten für Makita MAKPAC Koffer Größe 1 bis 4 (auch Mbox oder baugleiche Systainer). Nutze diesen Skill immer, wenn es um MAKPAC, Makpac, Macpac, Mbox oder Systainer geht, zum Beispiel Einlage, Einsatz, Inlay, Formmulde wie bei einem Tiefziehteil, passgenaue Aufnahme aus dem 3D-Modell eines Geräts oder aus einem fremden Inlay, Fächer, Sortierung, Werkzeug und Zubehör im Koffer verstauen, Staubsaugeradapter für ein Gerät im Koffer, Kofferbeschriftung, Schild mit Text oder Symbol, eigenes Symbol zeichnen, Innenmaße oder ein 3D-Modell der Box, auch wenn nur "der Koffer" oder "die Box" gemeint ist und vorher vom MAKPAC die Rede war.
---

# MAKPAC-Organizer

Ziel ist ein druckfertiger, aufgeräumter Koffer: Einlage mit Formmulden, passende Schilder, Bambu-Projekt und Ansichten, bei jeder Größe nach demselben Aufbau.

Antworte in der Sprache der Person. Sie will Ergebnisse sehen, keine Dateinamen und Befehle erklärt bekommen.

**Noch keine Einlage aus diesem Skill wurde im echten Koffer geprüft.** Sag deshalb nie „passt", sondern „passt ins Modell mit diesen Innenmaßen", und nenne vor dem Druck, was die Person am leeren Koffer ausprobieren soll.

## Schnellstart

```sh
pip install -r requirements.txt                                          # einmal, Datei liegt neben dieser hier
python3 scripts/makpac_einlage.py plan.json --nur-planen                 # Sekunden: Abstände, Fugen, Deckel, plan.png
python3 scripts/makpac_einlage.py plan.json --aus koffer                 # zwei Minuten: STL, Schilder, Bambu-Projekt, Gewicht, Ansichten
```

Der Plan ist eine kurze JSON-Datei: was hinein soll, welches 3D-Modell, welche Lage. Fertiges Beispiel: `assets/beispiele/exzenterschleifer_g2.json`. Felder und Gestaltung: `references/einlage.md`, vor der ersten Einlage lesen.

## Ablauf

1. **Klären.** Koffergröße, Inhalt. Gerätemaße selbst nachschlagen, geschätzte als geschätzt nennen. Fehlt die Größe, die kleinste nehmen, in die alles mit Luft passt. Nur fragen, wenn der Inhalt selbst unklar ist, Annahmen in einem Satz nennen.
2. **Einstellungen ansehen** mit `makpac_drucker.py`, siehe unten.
3. **Planen.** Plan schreiben, mit `--nur-planen` und `--ausgleichen` anordnen, `plan.png` ansehen. Erst bauen, wenn Tabelle und Bild stimmen.
4. **Bauen.**
   - Gibt es den Artefakt-Typ „3D Builds", dorthin: `--ziel` auf den leeren Projektordner des Entwurfs, den Anleitungen des Typs folgen. Die Person kann dann drehen, öffnen und ändern. Aus dem Entwurf exportierte STL gehen in die Skripte unter `references/ausgabe.md`.
   - Sonst `--aus`, das macht Schritt 5 bis 7 gleich mit.
5. **Prüfen.** `makpac_koffer.py pruefe --groesse N` mit den Teilen in Einbaulage. Fehler zuerst sagen.
6. **Ansichten ansehen**, dann erst abgeben. Sieht etwas falsch aus, stimmt meistens die Einbaulage nicht.
7. **Abgeben.** Zuerst, was vor dem Druck zu tun ist, dann Bilder, Bambu-Projekt, Gramm und Stunden. In 3D Builds dazu die Druckübersicht.

Schnell etwas zeigen: Die Draufsicht aus dem Plan ist nach Sekunden da, also gleich mitschicken, statt auf das Ganze warten zu lassen. Mehrere Koffer nacheinander mit gleicher Farbe und gleichem Schildstil bauen, zum Schluss das Stapelbild.

## So sieht eine gute Einlage aus

- Jedes Teil in einer **Mulde nach seiner Form**, auch Zubehör, wie bei einem Tiefziehteil
- Alles andere **oben geschlossen**: kleine Restfächer sammeln Staub, leere Kisten verschenken Platz
- **Rund 12 mm Rand** außen und zwischen den Mulden, darunter wirkt es gedrängt
- Fugen **zwischen den Mulden durch**, versetzt und ungleich ist in Ordnung
- Nur einpacken, was genannt wurde. Mitgelieferte Einsätze vollständig übernehmen
- **Sparsam gedruckt**, rund 550 g für Größe 2. Festigkeit geht vor den letzten Gramm
- **Keine Passprobe**, wenn mitgelieferte Teile schon passen und das Maß vorgeben

Das sind Vorgaben, keine Gesetze: Wünscht die Person es anders, gilt das.

## Einstellungen

Alles, was von Person zu Person verschieden ist, steht in `einstellungen/`, je Thema eine Datei:

| Datei | Darin |
|---|---|
| `drucker.json` | Modell, Bett, Düse, Farbwechsler, Projektprofil |
| `filamente.json` | vorhandene Rollen und welche wofür |
| `druckwerte.json` | Schichthöhe, Wände, Füllung je Teileart |
| `gestaltung.json` | Rand, Blockhöhe, Verteilung und Schrift der Schilder |
| `koffer.json` | selbst gemessene Koffermaße |

`makpac_drucker.py` ohne Angaben zeigt, womit gerade gebaut wird. Lies das am Anfang und frag nichts davon noch einmal ab. Steht dort „noch nicht bestätigt", frag **einmal** nach Drucker, Filamentfarben und Farbwechsler und trag es ein. Kommt keine Antwort, mit den Startwerten weitermachen und das dazusagen.

**Etwas ändern:** die eine passende Datei, nie die Skripte. Will die Person es dauerhaft, die Datei im Skill-Ordner ändern. Ist er schreibgeschützt, den ganzen Skill kopieren, dort ändern und als Paket zurückgeben, sonst ist die Änderung im nächsten Chat weg. Nur für jetzt: einen Ordner `makpac_einstellungen/` im aktuellen Ordner anlegen, gleiche Dateinamen, nur die geänderten Felder. Er gewinnt gegen den Skill.

**Anderer Drucker:** Bambu mit einer Düse über `makpac_drucker.py --aus-3mf projekt.3mf`, dafür genügt ein beliebiges in Bambu Studio gespeichertes Projekt. Andere Marken mit `--modell` und `--bett`, dann entstehen STL statt eines Projekts. Getestet ist nur der P1S.

## Koordinaten

Gelten überall: Millimeter, x = y = 0 in der Koffermitte, z = 0 auf dem Kofferboden zwischen den Rippen. **Vorn (Verschlüsse) ist −y, das Scharnier ist +y**, von vorn gesehen zeigt +x nach rechts. Der Umriss innen ist nicht symmetrisch, am Scharnier ist er schmaler. Was oft gebraucht wird, gehört nach vorn.

## Wo was steht

| Aufgabe | Skript | Dazu lesen |
|---|---|---|
| Einlage mit Formmulden, **der Normalfall** | `makpac_einlage.py` | `references/einlage.md` |
| Schilder | `makpac_schild.py` | `references/schilder.md` |
| Neues Symbol zeichnen oder aus einem 3D-Modell ableiten | `makpac_symbol.py` | `references/schilder.md` |
| Bambu-Projekt, Gewicht, Ansichten, Stapelbild, Druckübersicht | `makpac_druck.py`, `makpac_gewicht.py`, `makpac_ansichten.py`, `makpac_druckuebersicht.py` | `references/ausgabe.md` |
| Drucker übernehmen, Einstellungen zeigen | `makpac_drucker.py` | Abschnitt „Einstellungen" |
| Füllung, Wände, Festigkeit | Werte in `einstellungen/druckwerte.json` | `references/filament.md` |
| Rohradapter für Staubsauger | `makpac_adapter.py` | `references/einlage.md` |
| Offene Fächer für Kleinkram, nur 3D Builds | `makpac_vorlage.py`, `makpac_offene_aufnahme.py` | `references/offene_faecher.md` |
| Innenmaße, Kontur, Passprobe, Passungsprüfung | `makpac_koffer.py` | `references/masse.md` |
| Wände, Verbinder, Bauregeln | | `references/einsatz.md` |

Jedes Skript erklärt sich mit `--help`. Fertige Gerätemodelle liegen in `assets/geraete/`.

## Rechte

Das Koffermodell in `assets/koffer/` und `assets/3d_builds/koffer/` ist von suit und steht unter CC BY-NC-SA 4.0: Autor nennen, nicht kommerziell. Das gilt auch für Bilder, die den Koffer zeigen. Laut Autor ist es für private Nutzung gedacht. Einlagen, Schilder und Symbole aus den Skripten enthalten es nicht. Fremde Inlays und Gerätemodelle haben eigene Lizenzen. Will die Person etwas veröffentlichen oder verkaufen, sag das dazu. Quellen: `assets/koffer/LIESMICH.md`.
