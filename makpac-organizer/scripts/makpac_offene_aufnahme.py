#!/usr/bin/env python3
"""Aus einem 3D-Modell eine passgenaue Aufnahme im Einsatz machen.

  Gerät:   makpac_offene_aufnahme.py --modell schleifer.stl --name schleifer --projekt entwurf/project --mitte 0 -20
  Einlage: makpac_offene_aufnahme.py --modell fremde_einlage.stl --art einlage --name schleifer --projekt entwurf/project

  --art geraet   Das Modell ist das Gerät. Die Tasche folgt seiner Form und bleibt nach oben offen.
  --art einlage  Das Modell ist ein vorhandener Einsatz oder ein Tiefziehteil. Seine Mulden werden übernommen.
  --nur-messen   zeigt nur Maße, passende Koffergröße und Lagevorschläge.

Liest STL und 3MF. STEP vorher in 3D Builds importieren und als STL ausgeben.
"""
import argparse
import base64
import re
import sys
from pathlib import Path

import cv2
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import makpac_koffer as mk
import netz

BODEN, AUFLAGE, DECKELLUFT = 3.2, 3.0, 2.0


def drehmatrix(grad):
    x, y, z = np.radians(grad)
    X = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    Y = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    Z = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return Z @ Y @ X


def kleinste_groesse(h):
    for g, m in mk.GROESSEN.items():
        if h + BODEN + AUFLAGE + DECKELLUFT <= m["innen"][2]:
            return g


def scheibe(e_mm, r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * max(1, round(e_mm / r.mm)) + 1,) * 2)


def dehnen(b, e_mm, r):
    """Fläche rundum vergrößern. 0.25 mm Zuschlag gleichen Raster und Konturglättung aus, damit das Spiel nie kleiner wird als verlangt."""
    return (cv2.distanceTransform(255 - b, cv2.DIST_L2, 5) * r.mm <= e_mm + .25).astype(np.uint8) * 255


def gefuellt(r, konturen):
    """Alle Schnittkonturen als volle Fläche, Hohlräume im Gerät zählen als Gerät."""
    b = np.zeros(r.form, np.uint8)
    for k in konturen:
        b |= r.bild([k])
    return b


def ebenen(d, art, r, luft, schicht, hoehe):
    """[(z, Bild)] von unten nach oben, jede Ebene enthält die darunter. So geht alles senkrecht heraus."""
    zs = np.arange(0, hoehe, schicht)
    if art == "geraet":
        summe, aus = np.zeros(r.form, np.uint8), []
        for z in zs:
            for t in np.linspace(z + .05, min(z + schicht, hoehe) - .05, 3):
                summe |= gefuellt(r, netz.schnitt(d, t))
            glatt = cv2.morphologyEx(cv2.copyMakeBorder(summe, 9, 9, 9, 9, cv2.BORDER_CONSTANT), cv2.MORPH_CLOSE, scheibe(1.5, r))[9:-9, 9:-9]
            aus.append((z, dehnen(glatt, luft, r) if luft else glatt))
        return aus
    schnitte = [r.bild(netz.schnitt(d, z + schicht / 2)) for z in zs]
    umriss = np.zeros(r.form, np.uint8)
    for s in schnitte:
        umriss |= s
    k, _ = cv2.findContours(umriss, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(umriss, k, -1, 255, -1)
    aus, ueber = [], np.zeros(r.form, np.uint8)
    for z, s in list(zip(zs, schnitte))[::-1]:
        ueber |= s
        offen = cv2.morphologyEx(umriss & ~ueber, cv2.MORPH_OPEN, scheibe(1.2, r))
        aus.append((z, offen))
    aus = aus[::-1]
    return [(z, b) for z, b in aus if b.any()]


def lies_block(pfad):
    """Umrisse aus einer früher geschriebenen block_*.svg.txt."""
    t = re.search(r' d="([^"]*)"', Path(pfad).read_text()).group(1)
    return [np.array([[float(v) for v in q.split(",")] for q in re.findall(r"-?[\d.]+,-?[\d.]+", teil)]) * [1, -1] for teil in t.split("Z") if teil.strip()]


def saeulen_verschieben(s, belegt, r):
    """Fachwände mit Verbindern so rücken, dass keine Säule in einer Aufnahme steht."""
    zahlen = lambda n: [float(v) for v in re.findall(r"-?[\d.]+", re.search(rf"let {n} = \[(.*?)\]", s).group(1))]

    def geht(x, y, b, h):
        i = lambda v, k: int(round((v + r.halb[k]) / r.mm))
        return not belegt[i(y - h / 2, 1):i(y + h / 2, 1) + 1, i(x - b / 2, 0):i(x + b / 2, 0) + 1].any()
    aus, hinweis = s, []
    for name, laengs, grenze in (("laengs_y", True, 118), ("quer_x", False, 172)):
        neu = []
        for v in zahlen(name):
            for ab in np.arange(0, 180, 1.):
                k = [w for w in (v + ab, v - ab) if 12 < abs(w) < grenze and np.sign(w) == np.sign(v)
                     and geht(*((0, w, 19.2, 12.8) if laengs else (w, 0, 12.8, 19.2)))]
                if k:
                    neu.append(float(k[0]))
                    break
            else:
                neu.append(v)
                hinweis.append(f"Kein Platz für den Verbinder bei {name} = {v:g}. Aufnahme verschieben oder drehen.")
        if neu != zahlen(name):
            print(f"Fachwände {name} verschoben auf", neu)
        aus = re.sub(rf"let {name} = \[.*?\]", f"let {name} = [" + ", ".join(f"{v:g} mm" for v in neu) + "]", aus)
    for h in hinweis:
        print("FEHLER:", h)
    return aus


def b64(pfad, d):
    Path(pfad).write_text(base64.b64encode(netz.stl_bytes(d)).decode())


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--modell", nargs="+", required=True, help="eine oder mehrere Dateien in gemeinsamer Lage")
    a.add_argument("--art", choices=("geraet", "einlage"), default="geraet")
    a.add_argument("--name", default="geraet")
    a.add_argument("--projekt", help="project-Ordner aus makpac_vorlage.py")
    a.add_argument("--groesse", type=int, choices=mk.GROESSEN, help="sonst aus dem Projekt oder kleinste passende")
    a.add_argument("--skala", type=float, default=1., help="z. B. 25.4 bei Zoll, 1000 bei Metern")
    a.add_argument("--drehen", type=float, nargs=3, default=(0, 0, 0), metavar=("X", "Y", "Z"), help="Grad, bis es so liegt wie im Koffer")
    a.add_argument("--mitte", type=float, nargs=2, default=(0, 0), metavar=("X", "Y"), help="Mitte der Aufnahme im Koffer")
    a.add_argument("--luft", type=float, default=.8, help="Spiel rundum in mm, nur bei geraet")
    a.add_argument("--versenkt", type=float, help="so tief sitzt das Gerät im Block, Standard 60 Prozent seiner Höhe")
    a.add_argument("--wand", type=float, default=3.)
    a.add_argument("--schicht", type=float, default=2., help="Stufenhöhe der Tasche")
    a.add_argument("--ohne-griff", action="store_true", help="keine Griffmulden")
    a.add_argument("--nur-messen", action="store_true")
    o = a.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", o.name):
        a.error("--name nur aus Kleinbuchstaben, Ziffern und _")
    roh = np.concatenate([netz.lies(f) for f in o.modell]) * o.skala
    if o.nur_messen:
        print("Lage          Breite x Tiefe x Höhe    kleinster Koffer")
        for n, w in (("wie Datei", (0, 0, 0)), ("90 um X", (90, 0, 0)), ("90 um Y", (0, 90, 0))):
            m = np.ptp((roh @ drehmatrix(w).T).reshape(-1, 3), 0)
            dreh = m[0] < m[1]
            m = m[[1, 0, 2]] if dreh else m
            g = kleinste_groesse(m[2]) if m[0] < 374 and m[1] < 262 else None
            print(f"{n:12s}  {m[0]:6.1f} x {m[1]:6.1f} x {m[2]:6.1f}    {'Größe ' + str(g) if g else 'passt so nicht'}{'  (zusätzlich 90 um Z)' if dreh else ''}")
        print("Dreiecke:", len(roh), " dicht:", netz.dicht(roh))
        return
    d = roh @ drehmatrix(o.drehen).T
    p = d.reshape(-1, 3)
    d = d - [*(p.min(0) + p.max(0))[:2] / 2, p[:, 2].min()] + [*o.mitte, 0]
    m = np.ptp(p, 0)
    print(f"Modell: {m[0]:.1f} x {m[1]:.1f} x {m[2]:.1f} mm")
    if m.max() < 12 or m.max() > 900:
        raise SystemExit("Die Größe wirkt falsch. Einheit prüfen und --skala setzen.")
    projekt = Path(o.projekt) if o.projekt else None
    g = o.groesse
    if projekt and not g:
        g = int(re.search(r"param groesse: count = (\d)", (projekt / "main.asm.txt").read_text(encoding="utf8")).group(1))
    g = g or kleinste_groesse(m[2] if o.art == "geraet" else 0)
    if not g:
        raise SystemExit("So liegend passt es in keinen MAKPAC. Mit --nur-messen andere Lagen ansehen.")
    innen = mk.GROESSEN[g]["innen"][2]
    if o.art == "geraet" and m[2] + BODEN + AUFLAGE + DECKELLUFT > innen:
        raise SystemExit(f"Zu hoch für Größe {g}: {m[2]:.0f} mm plus {BODEN + AUFLAGE + DECKELLUFT:.0f} mm für Boden, Rippen und Deckel sind mehr als {innen} mm. Kleinste passende: {kleinste_groesse(m[2])}")
    r = mk.Raster(.25)
    block_h = min(o.versenkt or (.6 * m[2] if o.art == "geraet" else m[2]), innen - BODEN - AUFLAGE - DECKELLUFT)
    lagen = ebenen(d, o.art, r, o.luft, o.schicht, m[2] if o.art == "einlage" else block_h)
    if not lagen:
        raise SystemExit("Keine Mulde gefunden. Liegt die Einlage richtig herum (Mulden nach oben)? Sonst --drehen 180 0 0")
    basis = lagen[0][0] if o.art == "einlage" else 0.
    if o.art == "einlage":
        block_h = min(block_h, m[2]) - basis
        lagen = [(z - basis, b) for z, b in lagen if z - basis < block_h]
        print(f"Tiefste Mulde beginnt {basis:.1f} mm über der Unterseite, ganze Muldentiefe {block_h:.1f} mm")
    if o.art == "geraet" and not o.ohne_griff:
        oben = lagen[-1][1]
        ys, xs = np.nonzero(oben)
        quer = np.ptp(xs) >= np.ptp(ys)
        mx, my = np.median(xs), np.median(ys)
        spalte = ys[np.abs(xs - mx) < 2] if quer else xs[np.abs(ys - my) < 2]
        for rand in (spalte.min(), spalte.max()):
            c = (int(mx), int(rand)) if quer else (int(rand), int(my))
            lagen = [(z, cv2.circle(b.copy(), c, int(14 / r.mm), 255, -1) if z >= .35 * block_h else b) for z, b in lagen]
    frei = mk.freiraum(g, r, 5)
    block = dehnen(lagen[-1][1], o.wand, r)
    if projekt:
        for f in projekt.glob("block_*.svg.txt"):
            if f.name != f"block_{o.name}.svg.txt" and np.count_nonzero(gefuellt(r, lies_block(f)) & lagen[-1][1]) * r.mm ** 2 > 5:
                raise SystemExit(f"Die Aufnahme überschneidet {f.name.split('.')[0]}. --mitte ändern.")
    raus = np.count_nonzero(lagen[-1][1] & ~r.nach_innen(frei, .6 + 1.2)) * r.mm ** 2
    if raus > 5:
        weit = cv2.distanceTransform(255 - r.nach_innen(frei, 1.8), cv2.DIST_L2, 5)[lagen[-1][1] > 0].max() * r.mm
        raise SystemExit(f"Die Aufnahme ragt bis {weit:.0f} mm in die Kofferwand. --mitte oder --drehen ändern.")
    netze, vorher, n = [], None, 0
    oberkante = innen
    for z, b in lagen:
        if vorher is not None and np.count_nonzero(b ^ vorher) * r.mm ** 2 < 4:
            continue
        k = [q for q in r.konturen(b, .12) if abs(netz.flaeche(q)) > 6]
        if k:
            netze.append(netz.extrudiere(k, z, oberkante + n * .01))  # versetzte Oberkanten, damit keine Flächen aufeinanderliegen
            vorher, n = b, n + 1
    tasche = np.concatenate(netze)
    umriss = [q for q in r.konturen(block, .15) if abs(netz.flaeche(q)) > 6]
    pb = np.concatenate(umriss)
    print(f"Koffer Größe {g}, Aufnahme {np.ptp(pb[:, 0]):.0f} x {np.ptp(pb[:, 1]):.0f} mm, Block {block_h:.0f} mm hoch, {n} Stufen")
    if not projekt:
        netz.schreibe_stl(f"tasche_{o.name}.stl", tasche + [0, 0, AUFLAGE + BODEN])
        mk.svg(f"block_{o.name}.svg", umriss)
        print(f"geschrieben: tasche_{o.name}.stl, block_{o.name}.svg (Kofferkoordinaten)")
        return
    b64(projekt / f"tasche_{o.name}.stl.txt", tasche)
    u = pb.min(0) - 2
    mk.svg(projekt / f"block_{o.name}.svg.txt", umriss)
    text = f'''  // Aufnahme {o.name}: Block mit Tasche aus dem 3D-Modell, {"nach oben offen" if o.art == "geraet" else "Mulden aus der vorhandenen Einlage"}.
  sketch block_{o.name}_plan on xy(z0) {{
    datei_{o.name} = import("block_{o.name}.svg")
    form_{o.name} = move(datei_{o.name}, by: [{u[0]:.3f} mm, {u[1]:.3f} mm])
  }}
  block_{o.name} = extrude(block_{o.name}_plan, boden + {block_h:.1f} mm)
'''
    schnitt = f'  tasche_{o.name} = cut(import: "tasche_{o.name}.stl", origin: [0, 0, -(z0 + boden)])\n'
    q = projekt / "einsatz.part.txt"
    s = q.read_text(encoding="utf8")
    if f"block_{o.name}_plan" in s:
        s = re.sub(rf"  // Aufnahme {o.name}:.*?\n  block_{o.name} = [^\n]*\n", "", s, flags=re.S)
        s = re.sub(rf"  tasche_{o.name} = [^\n]*\n", "", s)
    marke = "  // Säulen an den Trennfugen"
    s = s.replace(marke, text + marke, 1)
    s = s.replace("  frame ursprung", schnitt + "  frame ursprung", 1)
    belegt = np.zeros(r.form, np.uint8)
    for f in projekt.glob("block_*.svg.txt"):
        belegt |= gefuellt(r, lies_block(f))
    s = saeulen_verschieben(s, belegt, r)
    q.write_text(s, encoding="utf8")
    if o.art == "geraet":
        b64(projekt / f"geraet_{o.name}.stl.txt", d + [0, 0, AUFLAGE + BODEN])
        (projekt / f"ref_{o.name}.part.txt").write_text(f'''partdown 3
part "{o.name.replace("_", " ").capitalize()}" {{
  material "PC-ABS" (density: 1200 kg/m3)
  color "#e08a2e"
  bought
  // Das Gerät, nur zur Ansicht und für die Prüfung.
  netz = import("geraet_{o.name}.stl")
  frame ursprung = place(origin: [0, 0, 0], z: [0, 0, 1], x: [1, 0, 0])
}}
''', encoding="utf8")
        q = projekt / "main.asm.txt"
        s = q.read_text(encoding="utf8")
        if f"ref_{o.name}.part" not in s:
            s = s.rstrip().removesuffix("}") + f'  use geraet_{o.name} = part("ref_{o.name}.part")\n  joint liegt_{o.name} = fixed(vorn_links.ursprung, geraet_{o.name}.ursprung, same_way: true)\n}}\n'
            q.write_text(s, encoding="utf8")
    print("eingebaut in", projekt, "- jetzt bauen und Überschneidungen von Gerät und Einsatz prüfen")


if __name__ == "__main__":
    main()
