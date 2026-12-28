# Filament sparen

Eine Einlage für Größe 2 brauchte als Block mit 8 % Gyroid 934 g, jetzt 550 g, bei gleichem Aussehen. Über ein Kilo für einen Kofferinhalt ist zu viel, Festigkeit geht trotzdem vor den letzten Gramm. Alle Werte stehen an einer Stelle, in `einstellungen/druckwerte.json`.

## Was bringt wie viel

Vier Module der DBO180-Einlage, mit PrusaSlicer gerechnet, 1,24 g/cm³:

| Variante | Gewicht |
|---|---:|
| Gyroid 8 %, unten 3 Schichten | 934 g |
| Support Cubic 8 %, unten 2 | 792 g |
| Gyroid 4 %, oben 5, unten 2 | 768 g |
| Lightning 10 %, unten 3 | 590 g |
| **Lightning 10 %, Hohlkehlen, dünnere Trennwände, unten 2** | **550 g** |

Druckzeit der vier Module: 31 auf 20 Stunden. Fünf statt vier Schichten oben kosten 31 g und senken die Spannung nur um rund 10 %, mehr Lightning-Dichte bringt fast nichts.

## So baut der Skill

- **Lightning-Füllung** wächst nur dort, wo oben etwas aufliegt. Eine Einlage liegt im Koffer auf, die Füllung muss vor allem die Decke beim Drucken stützen.
- **Hohlkehlen** in den Seitenwänden (15 mm breit, 3,2 mm tief, alle 21 mm) ersetzen die Stütze, die der Wand ohne Füllung fehlt. Sie kosten fast nichts, enden 11 mm unter der Oberkante und sind im Koffer nicht zu sehen. `makpac_einlage.py` setzt sie selbst, `"kehlen": false` im Plan schaltet sie ab.
- **Dünne Stege auf ganze Linien** legen: 0,84 oder 1,26 mm, nicht 1,6.
- **Wenige große Module.** Jede Fuge kostet zwei Wände.
- Adapter, Verbinder und alles unter Last behält 4 Wandlinien. Mehr Wände helfen je Gramm mehr als mehr Füllung.
- Der Boden bleibt mit 2 Schichten geschlossen, sonst steht die Unterkante der dünnen Wände frei.

## Grenze

Gerechnet ist die Decke bis 27 mm Radius freie Fläche. 5 kg auf eine Daumenfläche ergeben dort rund 0,5 mm Durchbiegung und 21 bis 24 MPa, einzelne Spitzen mehr. PLA verträgt grob 30 MPa auf Zug. Das reicht für normales Einräumen, ist aber keine große Reserve. `makpac_einlage.py` nennt die größte freie Fläche. Darüber das betroffene Modul mit `--fest` drucken (Gyroid 8 %) oder die Fläche mit einem genannten Teil belegen. Stürze, Dauerlast und Wärme sind nicht gerechnet, gedruckt ist noch nichts. Das so sagen.

## Was du dazusagen musst

**Lightning steht nur in der Bambu-Datei.** Die Druckdatei aus „Build it" in 3D Builds kennt es nicht und braucht deutlich mehr, also immer die Bambu-Datei geben. Wer STL druckt, stellt selbst ein: Lightning 10 %, 2 Wände, 4 Schichten oben, 2 unten. Gramm und Stunden nennt `makpac_gewicht.py`, siehe `ausgabe.md`. Die Tabelle oben rechnet mit 1,24 g/cm³, Bambu PLA Matte hat 1,32 und wiegt rund 6 % mehr.
