# Einsätze bauen

Bauregeln für Wände, Verbinder und Druck. Wie die Einlage aussehen soll und wie der Plan geht, steht in `einlage.md`.

Die meisten Zahlen stammen aus der offenen Vorlage in `assets/3d_builds/basis/`, für alle vier Größen gebaut und gegen den Innenumriss geprüft (engste Stelle 0,8 mm). Gedruckt und im echten Koffer probiert ist noch nichts. Zahlen hier sind darum Startwerte.

## Aufteilen

- Hohe und lange Dinge zuerst, dann der Rest in Reihen parallel zur langen Seite.
- Täglich Gebrauchtes nach vorn (−y) und nach oben. Schweres nach unten und in die Mitte.
- Jedes Teil muss sich einzeln greifen lassen: Griffmulde oder Ausschnitt von rund 25 bis 30 mm Breite.
- Luft um Geräte: 0,5 bis 1 mm je Seite bei gemessenen Maßen, 2 mm bei Maßen aus dem Netz.
- Mindestens 2 mm Luft unter dem Deckel. In Größe 2 also höchstens 122 mm hoch. Einzelne Teile dürfen höher ragen, wenn die Deckeltabelle von `makpac_einlage.py` dort Luft zeigt und die Person es am echten Koffer prüft.
- Nur was von oben gehalten wird, bleibt bei umgedrehtem Koffer liegen. Sag das dazu.
- Lötkolben und andere heiße Teile nur kalt einpacken, PLA wird ab etwa 60 °C weich. Akkus so legen, dass kein Metall an die Kontakte kommt.

## Kontur und Boden

- `freiraum.part` gibt den Nutzraum vor: geprüfter Innenumriss mit 0,6 mm Luft, 2 mm unter dem Deckel, hinten oben frei für die Scharnierschiene. Alles wird am Ende darauf zugeschnitten.
- Der Boden ist unten glatt und liegt auf den Rippen auf (`auflage` = 3 mm, Rippen rund 2,8 mm). So ist egal, wie die Rippen im echten Koffer verlaufen, und es druckt ohne Stützen.
- Nutzbare Höhe über dem Einsatzboden, von der Vorlage mit 3,2 mm Boden: Größe 1 63 mm, Größe 2 115 mm, Größe 3 167 mm, Größe 4 272 mm.

## Teilen für das Druckbett

- Ein voller Einsatz misst rund 380 × 281 mm. Halbieren reicht für 256 mm nicht, die Vorlage viertelt darum bei x = 0 und y = 0 mit 0,16 mm Fuge. Ein Einsatz mit höchstens 250 mm Tiefe kommt mit zwei Hälften aus.
- Bei geschlossenen Einlagen legt `makpac_einlage.py` die Fugen zwischen die Mulden, die Viertelung gilt nur für die offene Vorlage.
- Verbinder höchstens bis y = 105 setzen. Dahinter liegt die Scharnierschiene darüber, dann lassen sie sich nicht von oben stecken.
- Über jede Fuge laufen Wände mit Verbinder. Keine Wand genau auf eine Fuge legen.
- Verbinder sind Doppelschwalbenschwänze von oben: 10,8 mm breit, 6,6 mm außen, 3,4 mm in der Mitte, 0,2 mm Spiel je Flanke, in einer 17 mm breiten Säule. In der Vorlage alle gleich lang, dann kann man sie nicht verwechseln.
- Den Einsatz nicht gefüllt an den Wänden herausheben.

## Wände und Druck

| | Startwert |
|---|---|
| Lange Wände | 5,4 mm |
| Querwände | 4,4 mm |
| Trennwände in Köchern | 2,9 mm |
| Schicht | 0,24 mm |
| Wandlinien, Füllung | 2 Linien, 10 % Lightning, siehe `filament.md` |
| Boden, Decke | 2 und 4 Schichten |
| Kleinteile unter Last | 4 Wandlinien |

Zwischen den Aufnahmen Wände absenken und Übergänge abschrägen, das spart gut ein Drittel Material. Lager und Führungen bleiben massiv. Alles so legen, dass es ohne Stützen druckt.

## In 3D Builds

`makpac_vorlage.py` schreibt den fertigen Startentwurf. Darin:

- `freiraum.part`: Nutzraum je Größe. `groesse` wird überall gleich gesetzt.
- `einsatz.part`: die Fächer. `laengs_y`, `quer_x` und `wandhoehe` anpassen, eigene Aufnahmen vor `passform` einfügen. `teil` 0 bis 3 sind die Viertel.
- `verbinder.part`: Länge folgt `keil_laenge`.
- `schild_*.asm`: drei zweifarbige Druckteile, siehe `references/schilder.md`.
- `ref_*.part`: der vorhandene Koffer, `bought`, nie drucken. Deckel und Griff klappen über `deckel_auf` um die Scharnierstifte.
- Im Modell überschneiden sich Koffer, Deckel, Verschlüsse und Stifte untereinander um bis zu 3 mm, in Größe 1 auch die Schilder mit dem Koffer um 1 mm (Feld im Modell 48 mm hoch, am echten Koffer 50). Das sind keine Fehler des Einsatzes. Einsatzteile dürfen dagegen nirgends überschneiden.

## Prüfen vor dem Abgeben

1. `makpac_koffer.py pruefe` ohne FEHLER, Hinweise lesen
2. Jedes Teil dicht, ein Körper, passt aufs Bett, keine Stützen
3. Geräte in Einbaulage ohne Überschneidung, sie lassen sich senkrecht herausnehmen, ohne anzustoßen
4. Standardansichten angesehen
5. Klar gesagt, was geschätzt und was nicht geprüft ist (Festigkeit, Klebung, Sitz im echten Koffer)
