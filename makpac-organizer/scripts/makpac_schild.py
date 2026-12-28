#!/usr/bin/env python3
"""Schildgenerator für MAKPAC Größe 1 bis 4: zweifarbige 3MF, STL je Farbe, Motiv als SVG und Vorschau.

  makpac_schild.py --groesse 2 --text "Löten" "Pinecil V2" --symbol loetkolben --aus schilder

Standard aus einstellungen/gestaltung.json: vorn der Text, an der Seite das Symbol. --beides setzt beides auf jedes Schild.

Form: oben gerundet, unten links und rechts gerade Ecken. Sitzt bündig an der Unterkante des Koffers.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz

WURZEL = Path(__file__).resolve().parents[1]
# Die erste Schrift der Liste, die im Ordner liegt. La Femme Makita gehört nicht zum Skill, siehe assets/schrift/LIESMICH.md
SCHRIFT = next((q for q in (WURZEL / "assets" / "schrift" / n for n in netz.einstellungen("gestaltung")["schriften"]) if q.is_file()), WURZEL / "assets/schrift/BarlowCondensed-ExtraBoldItalic.ttf")
SYMBOLE = WURZEL / "assets" / "symbole"
# Feldhöhe am echten Koffer (50/101/154/259 mm) minus 1 mm, damit das Schild unten bündig bis zur
# Kofferkante geht. Größe 4 ist auf 253 mm begrenzt, damit es auf ein Bett mit 256 mm passt.
HOEHE = {1: 49., 2: 100., 3: 153., 4: 253.}
# Schildfeld im Koffermodell: vorn 165,0, Seite 159,0 mm breit, oben Radius 17,0. Rundum 0,5 mm Spalt, also Radius 16,5 um denselben Mittelpunkt.
BREITE = {"vorn": 164., "seite": 158.}


def platte(b, h, r_oben, r_unten=0.):
    """Rechteck um (0,0). Radius 0 ergibt eine gerade Ecke."""
    p = []
    for x, y, r, w in ((b/2, -h/2, r_unten, -90), (b/2, h/2, r_oben, 0), (-b/2, h/2, r_oben, 90), (-b/2, -h/2, r_unten, 180)):
        r = min(r, b / 2, h if not r_unten else h / 2)
        if r <= 0:
            p.append((x, y))
            continue
        a = np.radians(np.linspace(w, w + 90, 25))
        p += list(zip(x - np.sign(x) * r + r * np.cos(a), y - np.sign(y) * r + r * np.sin(a)))
    return np.array(p)


class Schrift:
    def __init__(self, pfad):
        from fontTools.ttLib import TTFont
        self.f = TTFont(str(pfad))
        self.g, self.c, self.em = self.f.getGlyphSet(), self.f.getBestCmap(), self.f["head"].unitsPerEm

    def zeile(self, text):
        """Konturgruppen je Zeichen in Em-Einheiten, dazu die Hülle."""
        from fontTools.pens.recordingPen import DecomposingRecordingPen
        fehlt = sorted({z for z in text if ord(z) not in self.c})
        if fehlt:
            raise SystemExit(f"Die Schrift kennt diese Zeichen nicht: {' '.join(fehlt)}")
        x, zeichen = 0., []
        for z in text:
            n = self.c[ord(z)]
            stift = DecomposingRecordingPen(self.g)
            self.g[n].draw(stift)
            k = [q / self.em + [x / self.em, 0] for q in self._flach(stift.value)]
            if k:
                zeichen.append(k)
            # Das Leerzeichen dieser Schrift ist sehr schmal, sonst wird aus '18 V' ein '18V'
            x += max(self.g[n].width, .34 * self.em) if z == ' ' else self.g[n].width
        return zeichen

    def satz(self, text, versal, mitte):
        """Text in mm, waagerecht mittig, Grundlinie so, dass Versalien senkrecht mittig stehen. Je Zeichen eine Konturliste."""
        gruppen = self.zeile(text)
        f = versal / -np.subtract(*huelle(self.zeile("H")))[1]
        u, o = huelle(gruppen)
        return [[(k - [(u[0] + o[0]) / 2, 0]) * f + [mitte[0], mitte[1] - versal / 2] for k in g] for g in gruppen]

    def i_braucht_punkt(self):
        """Manche Schmuckschriften haben ein i ohne Punkt. Dann springt das í ein."""
        return ord("í") in self.c and len(self.zeile("i")[0]) == 1 and len(self.zeile("í")[0]) == 2

    @staticmethod
    def _flach(befehle, n=8):
        aus, k = [], []
        for b, p in befehle:
            p = [np.array(q, float) for q in p if q is not None]
            if b == "moveTo":
                k = [p[0]]
            elif b == "lineTo":
                k.append(p[0])
            elif b == "curveTo":
                a = k[-1]
                k += [(1-t)**3*a + 3*(1-t)**2*t*p[0] + 3*(1-t)*t*t*p[1] + t**3*p[2] for t in np.linspace(0, 1, n+1)[1:]]
            elif b == "qCurveTo":
                ziele = [(p[i], (p[i] + p[i+1]) / 2 if i < len(p) - 2 else p[-1]) for i in range(len(p) - 1)]
                for c, e in ziele:
                    a = k[-1]
                    k += [(1-t)**2*a + 2*(1-t)*t*c + t*t*e for t in np.linspace(0, 1, n+1)[1:]]
            elif b in ("closePath", "endPath"):
                q = np.array(k)
                q = q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-6]
                if len(q) > 2:
                    aus.append(q)
        return aus


def huelle(gruppen):
    p = np.concatenate([k for g in gruppen for k in g])
    return p.min(0), p.max(0)


def lies_symbol(name):
    pfad = Path(name) if Path(name).suffix == ".json" else SYMBOLE / f"{name}.json"
    if not pfad.exists():
        raise SystemExit(f"Kein Symbol '{name}'. Vorhanden: {', '.join(sorted(p.stem for p in SYMBOLE.glob('*.json')))}. Neues mit makpac_symbol.py zeichnen")
    return [[np.array(k, float) for k in json.loads(pfad.read_text())["konturen"]]]


def setze(b, h, zeilen, schrift, symbol, rand, max_versal, erste_groesser):
    """Zeilen und Symbol in die Fläche einpassen. Gibt Konturgruppen in mm zurück."""
    nutz_b, nutz_h, aus = b - 2 * rand, h - 2 * min(rand, h * .12), []
    symbol_h = 0.
    if symbol:
        u, o = huelle(symbol)
        symbol_h = nutz_h * (.62 if zeilen else 1.)
        f = min(nutz_b / (o[0] - u[0]), symbol_h / (o[1] - u[1]))
        symbol_h = f * (o[1] - u[1])
        oben = nutz_h / 2 if zeilen else symbol_h / 2
        aus += [[(k - [(u[0] + o[0]) / 2, o[1]]) * f + [0, oben] for k in g] for g in symbol]
    if zeilen:
        satz = [schrift.zeile(z) for z in zeilen]
        if not all(satz):
            raise SystemExit("Leere Zeilen bitte weglassen.")
        versal = -np.subtract(*huelle(schrift.zeile("H")))[1]
        gew = [1.3 if erste_groesser and i == 0 and len(satz) > 1 else 1. for i in range(len(satz))]
        platz = nutz_h - (symbol_h + 5 if symbol else 0)
        vorschub = 1.38  # Zeilenabstand in Versalhöhen, Unterlängen passen dazwischen
        unten = max(0., -min(huelle(satz[-1])[0][1], 0)) / versal
        hoch = sum(gew) + (vorschub - 1) * sum(gew[1:]) + unten * gew[-1]
        v = min([max_versal, platz / hoch] + [nutz_b / (-np.subtract(*huelle(s))[0]) * versal / g for s, g in zip(satz, gew)])
        block = v * hoch
        y = (nutz_h / 2 - symbol_h - 5 - (platz - block) / 2) if symbol else block / 2
        for i, (s, g) in enumerate(zip(satz, gew)):
            y -= v * g * (1 if i == 0 else vorschub)
            u, o = huelle(s)
            aus += [[(k - [(u[0] + o[0]) / 2, 0]) * v * g / versal + [0, y] for k in q] for q in s]
        print(f"  Versalhöhe {v:.1f} mm" + ("  ACHTUNG: unter 6 mm, besser kürzen oder umbrechen" if v < 6 else ""))
    return aus


def motiv_svg(pfad, b, h, gruppen):
    """Nur das Motiv, für 3D Builds. nonzero, weil sich Buchstaben überlappen."""
    d = " ".join("M" + " L".join(f"{x:.3f},{-y:.3f}" for x, y in k) + "Z" for g in gruppen for k in g)
    Path(pfad).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{b:g}mm" height="{h:g}mm" viewBox="{-b/2:g} {-h/2:g} {b:g} {h:g}"><path fill-rule="nonzero" d="{d}"/></svg>\n')


def vorschau(pfad, form, gruppen, farben, mm=.2):
    import cv2
    a = form.min(0) - 6
    g = (np.ptp(form, 0) + 12) / mm
    bild = np.full((int(g[1]), int(g[0]), 3), 235, np.uint8)
    px = lambda k: np.round(np.column_stack([(k[:, 0] - a[0]) / mm, g[1] - (k[:, 1] - a[1]) / mm]) * 16).astype(np.int32)
    bgr = lambda f: tuple(int(f[i:i+2], 16) for i in (5, 3, 1))
    cv2.fillPoly(bild, [px(form)], bgr(farben[0]), cv2.LINE_AA, 4)
    for q in gruppen:
        cv2.fillPoly(bild, [px(k) for k in q], bgr(farben[1]), cv2.LINE_AA, 4)
    cv2.imencode(".png", bild)[1].tofile(str(pfad))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--groesse", type=int, choices=HOEHE, default=2)
    a.add_argument("--seite", choices=("vorn", "seite", "beide"), default="beide")
    a.add_argument("--text", nargs="*", default=[], help="eine Angabe je Zeile")
    a.add_argument("--symbol", help="Name aus assets/symbole oder eigene JSON-Datei")
    a.add_argument("--beides", action="store_true", help="Text und Symbol zusammen auf jedes Schild")
    a.add_argument("--schrift", default=str(SCHRIFT))
    a.add_argument("--breite", type=float, help="eigenes Maß statt 164/158 mm")
    a.add_argument("--hoehe", type=float, help="eigenes Maß statt 49/100/153/253 mm")
    a.add_argument("--radius", type=float, default=16.5, help="Rundung oben, konzentrisch zum Schildfeld")
    a.add_argument("--radius-unten", type=float, default=0., help="0 = gerade Ecken (Standard)")
    a.add_argument("--dicke", type=float, default=2.)
    a.add_argument("--relief", type=float, default=1.)
    a.add_argument("--rand", type=float, default=10.)
    a.add_argument("--max-versal", type=float, default=22., help="größte Versalhöhe in mm")
    a.add_argument("--erste-groesser", action="store_true", help="erste Zeile als Überschrift")
    a.add_argument("--i-ohne-punkt", action="store_true", help="i wie in der Schrift, ohne Punkt")
    a.add_argument("--farben", nargs=2, default=(netz.filamentfarbe("schild_platte"), netz.filamentfarbe("schild_schrift")), metavar=("PLATTE", "SCHRIFT"), help="sonst aus einstellungen/filamente.json")
    a.add_argument("--aus", default="schilder")
    o = a.parse_args()
    if not o.text and not o.symbol:
        a.error("--text oder --symbol angeben")
    if not all(re.fullmatch(r"#[0-9A-Fa-f]{6}", f) for f in o.farben):
        a.error("Farben als #RRGGBB angeben")
    if not Path(o.schrift).is_file():
        a.error(f"Schrift {o.schrift} gibt es nicht")
    zeilen = [z.replace("i", "í") if not o.i_ohne_punkt and Schrift(o.schrift).i_braucht_punkt() else z for z in o.text]
    ordner = Path(o.aus)
    ordner.mkdir(parents=True, exist_ok=True)
    kern = netz.dateiname(" ".join(o.text or [o.symbol]))
    for seite in ("vorn", "seite") if o.seite == "beide" else (o.seite,):
        b, h = o.breite or BREITE[seite], o.hoehe or HOEHE[o.groesse]
        print(f"{seite}: {b:g} x {h:g} mm")
        art = "beides" if o.beides or not (o.text and o.symbol) else netz.einstellungen("gestaltung")[f"schild_{seite}"]
        if seite == "seite" and not o.symbol and netz.einstellungen("gestaltung")["schild_seite"] == "symbol":
            print("  HINWEIS: Für die Seite ist ein Symbol gewünscht, es fehlt --symbol")
        form = platte(b, h, o.radius, o.radius_unten)
        gruppen = setze(b, h, zeilen if art != "symbol" else [], Schrift(o.schrift), lies_symbol(o.symbol) if o.symbol and art != "text" else None, o.rand, o.max_versal, o.erste_groesser)
        # 0,02 mm überlappen, damit Slicer keinen Spalt sehen
        koerper = netz.extrudiere([form], 0, o.dicke)
        relief = np.concatenate([netz.extrudiere(g, o.dicke - .02, o.dicke + o.relief) for g in gruppen])
        for n, d in (("Platte", koerper), ("Schrift", relief)):
            if not netz.dicht(d):
                raise SystemExit(f"{n}: Netz ist nicht dicht")
        name = f"schild_g{o.groesse}_{seite}_{kern}"
        netz.schreibe_3mf(ordner / f"{name}.3mf", [(name, [("Platte", o.farben[0], koerper), ("Schrift", o.farben[1], relief)])])
        netz.schreibe_stl(ordner / f"{name}_platte.stl", koerper)
        netz.schreibe_stl(ordner / f"{name}_schrift.stl", relief)
        motiv_svg(ordner / f"{name}_motiv.svg", b, h, gruppen)
        u, k = huelle(gruppen)
        print(f"  Motivmitte: x {(u[0] + k[0]) / 2:.3f}, y {(u[1] + k[1]) / 2:.3f} mm")
        vorschau(ordner / f"{name}.png", form, gruppen, o.farben)
        print("  geschrieben:", ordner / f"{name}.3mf")


if __name__ == "__main__":
    main()
