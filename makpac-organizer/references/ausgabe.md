# Ansichten, Druckdatei, Druckübersicht

`makpac_einlage.py --aus` ruft Schilder, Druckdatei, Gewicht und Ansichten selbst auf. Einzeln braucht man sie nach Änderungen oder mit STL aus 3D Builds.

Zwei Lagen auseinanderhalten: Ansichten und Passungsprüfung brauchen **Einbaulage** (3D Builds: Export ohne `--on-bed`), Druckdatei, Gewicht und Druckübersicht **Drucklage** (`--stl DATEI --body NAME --on-bed`).

## Ansichten

```sh
python3 scripts/makpac_ansichten.py --groesse 2 --einsatz einbau/modul_*.stl --kleinteile einbau/verbinder_*.stl --inhalt einbau/inhalt_*.stl \
  --schild schilder/schild_g2_vorn_X.3mf --schild-seite schilder/schild_g2_seite_X.3mf --aus ansichten
```

01 fertig von vorn · 02 fertig von hinten · 03 Front · 04 Seite · 05 offen mit Inhalt · 06 offen ohne Inhalt · 07 oben mit Inhalt · 08 oben ohne Inhalt · 09 Einsatz bestückt · 10 Einsatz allein · 11 Explosion · 12 Schnitt, dazu `uebersicht.png`. Immer dieselben, damit Koffer vergleichbar bleiben.

Der Person die Übersicht zeigen und einzeln 01, 05 und 11. `--nur 01 05` rendert nur diese, `--einsatz-blick 1` zeigt den Einsatz von der Scharnierseite. Alle zwölf dauern etwa eine Minute.

Mehrere Koffer als Stapel, von unten nach oben:

```sh
python3 scripts/makpac_ansichten.py --stapel 3:vorn3.3mf:seite3.3mf 2:vorn2.3mf:seite2.3mf --aus ansichten
```

In 3D Builds bringt die Vorlage „MAKPAC zu", „Offen von oben" und „Schnitt" mit, der Deckel klappt über das Gelenk `deckel_auf`.

## Druckdatei

```sh
python3 scripts/makpac_druck.py --einsatz stl/modul_*.stl --kleinteile stl/verbinder_*.stl stl/adapter.stl \
  --schilder schild_vorn.3mf schild_seite.3mf schild_seite.3mf --aus MAKPAC_2_Stichsaege_P1S.3mf
```

Ein Bambu-Studio-Projekt für den Drucker aus `drucker.json`: Filamente aus `filamente.json`, jede Platte benannt, Schilder zweifarbig, Einstellungen je Teil aus `druckwerte.json`. Gesliced ist es nicht. Module mit großer freier Fläche als `--fest` statt `--einsatz` angeben, `makpac_einlage.py --aus` macht das selbst.

Sag dazu: In Bambu Studio öffnen, die Farben im AMS zuordnen, slicen, Vorschau ansehen, drucken. Das Profil stammt aus Bambu Studio 2.9.2. `profil` je Filament in `filamente.json` ist der Name der Voreinstellung dort, bei anderer Marke anpassen. Andere Drucker: `makpac_drucker.py`, siehe `SKILL.md`. Ohne Projektprofil die STL geben und die Druckwerte dazuschreiben.

## Gewicht und Zeit

```sh
python3 scripts/makpac_gewicht.py --einsatz stl/modul_*.stl --kleinteile stl/verbinder_*.stl --schilder vorn.3mf seite.3mf seite.3mf
```

Vor dem Abgeben immer rechnen und Gramm und Stunden nennen. Mit PrusaSlicer (`apt-get install prusa-slicer`) sind es echte Slicer-Werte, Bambu Studio weicht etwas ab, vor allem bei der Zeit. Ohne Slicer ist es eine Näherung auf rund 20 %, dann als Schätzung nennen. Die Dichte kommt je Filament aus `filamente.json`, `--dichte` überschreibt sie.

## Druckübersicht in 3D Builds

Ein Reiter im Entwurf mit Zeit, Filament und Einstellungen je Platte, der Druck läuft als Animation.

```sh
python3 scripts/makpac_druckuebersicht.py --projekt entwurf/project --einsatz modul_1.stl ... --kleinteile verbinder.stl ... --schilder schild_vorn.3mf schild_seite.3mf schild_seite.3mf
```

Dieselben Dateien und Reihenfolge wie bei der Druckdatei, die Dateinamen müssen wie die Teile im Entwurf heißen. Danach den ausgegebenen Befehl ausführen und beide Dateien `druckuebersicht.*` speichern. Erst den Entwurf fertig machen, dann einmal rechnen: Das Slicen dauert zwei bis drei Minuten. Währenddessen schon Dateien und Ansichten abgeben. Ändert sich ein Teil, neu rechnen.
