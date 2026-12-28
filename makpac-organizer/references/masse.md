# Maße MAKPAC Größe 1 bis 4

## Welche Zahl gilt

1. **Am eigenen Koffer gemessen.** Schlägt alles andere.
2. **Umriss innen:** 3D-Modell × 2, in den Ecken auf den Umriss einer veröffentlichten Bodenplatte verkleinert.
3. **Höhe innen:** Händlerangaben (72, 124, 176, 281 mm).
4. **Bodenrippen:** aus der Bodenplatte abgeleitet, nicht aus dem 3D-Modell.

Der Autor des 3D-Modells schreibt, es sei nicht maßstäblich. Der Vergleich mit drei Inlays für echte Koffer zeigt aber, dass der Umriss innen stimmt:

| Inlay | Maß | im Modell |
|---|---|---|
| Akku-Einlage aus vier Vierteln, 90 mm hoch | 380 × 284 | passt auf ganzer Höhe, mindestens 0,6 mm Luft |
| Einlage für Ladegerät und Akku, 46 mm hoch | 380 × 285 | passt, 1,3 mm Luft |
| Bodenplatte aus vier Teilen | 386,8 × 285,8 | folgt allen Absätzen, höchstens 0,4 mm Abweichung |

Die Händlermaße 377 × 277 sind also vorsichtig gerundet, ein Einsatz darf breiter sein. Belegt ist das bis 90 mm Höhe. Darüber und für die 360 mm, die Händler bei Größe 4 nennen, gibt es keinen Beleg. Hohe Einsätze in Größe 4 deshalb über 115 mm Höhe schmaler halten oder dort messen lassen.

## Tabelle (mm)

| | Größe 1 | Größe 2 | Größe 3 | Größe 4 |
|---|---:|---:|---:|---:|
| Teilenummer | 821549-5 | 821550-0 | 821551-8 | 821552-6 |
| Außen B × T × H | 395 × 295 × 105 | 395 × 295 × 157 | 395 × 295 × 210 | 395 × 295 × 315 |
| **Innen B × T × H** | **377 × 277 × 72** | **377 × 277 × 124** | **375 × 277 × 176** | **360 × 277 × 281** |
| Nachbau innen B × T in der Mitte | 383 × 283 | 383 × 283 | 383 × 283 | 383 × 283 |
| Nachbau: Rand über Boden | 80,2 | 132,7 | 185,2 | 290,2 |
| Nachbau: tiefste Stelle des Deckels über Boden | 75,9 | 128,4 | 180,9 | 285,9 |
| Schildfeld, Höhe | 50 | 101 | 154 | 259 |

Außen- und Innenmaße: Händlerangaben bei testberichte.de zu den Teilenummern. Für Größe 2 nennt das Makita-Datenblatt dieselben Innenmaße. Schildfeldhöhen: vom Autor der Schildvorlage an echten Koffern gemessen. Je nach Händler steht außen 5 bis 6 mm mehr Höhe, vermutlich mit Füßen oder Verschluss.

## Form innen (Nachbau × 2, alle Größen gleich)

- Breite 383 mm, bei |y| über etwa 47 mm örtlich 387 mm.
- Scharnierseite (y > 75,7): nur noch 357 mm breit.
- Verschlussseite (y < −128,7): Aussparung für die Verschlüsse außen ab |x| ≈ 137.
- Vordere Ecken: für |x| > 175,5 endet der Boden schon bei y = −121,8 (Bodenplatte), im Modell bei −128,7. Es gilt der engere Wert.
- Bodenrippen: Im echten Koffer **rund 2,8 mm hoch** und das Kreuz etwa 3 mm näher am Scharnier als im Modell, dort sind sie nur 1,2 mm hoch. Deshalb liegt die Unterseite des Einsatzes auf 3 mm (`auflage`).
- **Scharnierschiene:** Querstrebe auf ganzer Breite oben hinten, sie verbindet die Scharniere. Auf Fotos des echten Koffers zu sehen, im 3D-Modell nicht enthalten. Geschätzt: Rohr mit rund 22 mm bei y ≈ 129, die obersten 30 mm hinter y = 112 bleiben frei. Einsätze über 255 mm Tiefe müssen in Teilen unter die Schiene geschoben werden, Verbinder erst im Koffer stecken.
- **Deckelunterseite:** nicht eben. Die Griffmulde hängt in der Mitte am tiefsten, vorn und außen ist im Modell deutlich mehr Platz als die Händlerhöhe sagt. `makpac_einlage.py` nennt die Luft je Teil. Am echten Koffer nicht gemessen.
- Scharnierachse y = 136,5, z = Rand − 17,8.

## Falls jemand messen will

Für den Umriss nicht nötig, er ist an drei veröffentlichten Inlays gegengeprüft. Den größten Nutzen haben Punkt 4 und 5 und der Abstand der Scharnierschiene von der Rückwand, weil diese drei Werte nicht belegt sind. Nicht von sich aus verlangen.

1. Innenbreite in der Mitte, einmal am Boden und einmal auf etwa 50 mm Höhe (Entformungsschräge)
2. Innentiefe in der Mitte, ebenso
3. Innenbreite direkt vor der Scharnierwand
4. Höhe vom Boden bis zur tiefsten Stelle des geschlossenen Deckels. Trick: Knete auf einen Klotz bekannter Höhe setzen und den Deckel schließen
5. Bodenrippen: Höhe, Breite, und ein Foto senkrecht von oben mit Zollstock
6. Eckradius, zum Beispiel mit einer Münze vergleichen

Dann `--breite`, `--tiefe`, `--hoehe` mit dem kleinsten gemessenen Wert an die Skripte geben.

## Passprobe

```sh
python3 scripts/makpac_koffer.py passprobe --groesse 2 --aus passprobe
```

Vier flache Eckwinkel, 1,2 mm dick, zusammen der Umriss am Boden. In den Koffer legen: Liegen alle vier flach und ohne Druck an, stimmt die Kontur. Bodenrippen und Höhe prüft die Probe nicht.

## Quelle der Koffermodelle

[Makita MAKPAC Mini; Size 1, 2, 3 and 4 (50 % scale)](https://www.printables.com/model/493109-makita-makpac-mini-size-1-2-3-and-4-50-scale) von suit, CC BY-NC-SA 4.0. Einzelheiten in `assets/koffer/LIESMICH.md`.
