#!/usr/bin/env python3
"""Symbolgenerator für die Schilder. Drei Wege führen zu einer Datei in assets/symbole/:

  makpac_symbol.py --formen kreissaege.json --name kreissaege          aus einfachen Formen zeichnen
  makpac_symbol.py --modell geraet.stl --blick vorn --name hobel       Umriss und Kanten eines 3D-Modells
  makpac_symbol.py --svg eigenes.svg --name logo                       gefüllte Pfade einer SVG
  makpac_symbol.py --alle                                              alle vorhandenen neu zeichnen und zeigen

Prüft, ob sich das Symbol auf einem Seitenschild drucken lässt, und schreibt eine Vorschau als PNG.
Aufbau der Formen: references/schilder.md
"""
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz

try:
    from shapely import affinity
    from shapely.geometry import LineString, Point, Polygon
    from shapely.geometry.polygon import orient
except ImportError as e:
    raise SystemExit(f"{e}. Einmal ausführen: pip install -r requirements.txt")

SYMBOLE = Path(__file__).resolve().parents[1] / "assets" / "symbole"
FLAECHE = (138., 76.)     # Platz für das Symbol auf dem Seitenschild der Größe 2
FEIN = 1.2                # schmalste Linie und schmalste Lücke, die eine 0,4er-Düse sauber druckt
BLICK = {"vorn": ((1, 0, 0), (0, 0, 1)), "hinten": ((-1, 0, 0), (0, 0, 1)), "rechts": ((0, 1, 0), (0, 0, 1)),
         "links": ((0, -1, 0), (0, 0, 1)), "oben": ((1, 0, 0), (0, 1, 0))}
FELDER = {"rechteck": {"von", "bis"}, "kreis": {"mitte", "r"}, "vieleck": {"punkte"}, "linie": {"punkte", "breite"}}
FREI = {"rund", "drehen", "um", "offen"}


def form(f, nr):
    art = f.get("plus") or f.get("minus")
    if art not in FELDER or ("plus" in f) == ("minus" in f):
        raise SystemExit(f"Form {nr}: genau eines von \"plus\" oder \"minus\" mit {', '.join(FELDER)} angeben")
    fehlt, fremd = FELDER[art] - set(f), set(f) - FELDER[art] - FREI - {"plus", "minus"}
    if fehlt or fremd:
        raise SystemExit(f"Form {nr} ({art}): " + "; ".join(([f"es fehlt {', '.join(sorted(fehlt))}"] if fehlt else []) + ([f"unbekannt {', '.join(sorted(fremd))}"] if fremd else [])))
    if art == "rechteck":
        (x0, y0), (x1, y1) = f["von"], f["bis"]
        p = Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    elif art == "kreis":
        p = Point(*f["mitte"]).buffer(f["r"], 48)
    elif art == "vieleck":
        p = Polygon(f["punkte"])
    else:
        p = LineString(f["punkte"]).buffer(f["breite"] / 2, 16, cap_style=2 if f.get("offen") else 1)
    if not p.is_valid:
        raise SystemExit(f"Form {nr} ({art}): die Kontur überschneidet sich selbst")
    r = f.get("rund", 0)
    if r and art in ("rechteck", "vieleck"):
        p = p.buffer(-r, join_style=2).buffer(r, 12).buffer(r, 12).buffer(-r, 12) if art == "vieleck" else p.buffer(-r, join_style=2).buffer(r, 12)
    if f.get("drehen"):
        p = affinity.rotate(p, f["drehen"], origin=tuple(f["um"]) if "um" in f else "centroid")
    return p


def aus_formen(formen):
    g = Polygon()
    for nr, f in enumerate(formen, 1):
        p = form(f, nr)
        g = g.union(p) if "plus" in f else g.difference(p)
    return g


def aus_modell(pfad, blick, linie):
    """Silhouette, dazu dunkle Linien dort, wo die Oberfläche in der Tiefe springt oder abknickt."""
    d = netz.lies(pfad)
    r, o = (np.array(v, float) for v in BLICK[blick])
    d = np.stack([d @ r, d @ o, d @ np.cross(r, o)], 2)
    d = d - d.reshape(-1, 3).min(0)
    b, h, t = d.reshape(-1, 3).max(0)
    f = min(FLAECHE[0] / b, FLAECHE[1] / h)
    mm = .2
    d = d * f / mm
    tiefe = np.full((int(h * f / mm) + 21, int(b * f / mm) + 21), -1., np.float32)
    for q in d[np.argsort(d[:, :, 2].mean(1))]:                         # von hinten nach vorn
        cv2.fillConvexPoly(tiefe, np.round((q[:, :2] + 10) * 16).astype(np.int32), float(q[:, 2].mean() * mm), shift=4)
    voll = (tiefe >= 0).astype(np.uint8)
    voll = cv2.morphologyEx(cv2.morphologyEx(voll, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    glatt = cv2.medianBlur(np.where(tiefe < 0, 0, tiefe).astype(np.float32), 5)
    sprung = cv2.dilate(glatt, np.ones((3, 3))) - cv2.erode(glatt, np.ones((3, 3))) > .05 * t * f
    innen = cv2.erode(voll, np.ones((13, 13), np.uint8))
    kante = (sprung & (innen > 0)).astype(np.uint8)
    n, marke, st, _ = cv2.connectedComponentsWithStats(kante, connectivity=8)
    for i in range(1, n):                                               # Krümel weglassen
        if max(st[i, 2], st[i, 3]) < 40:
            kante[marke == i] = 0
    kante = cv2.dilate(kante, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(linie / mm) | 1,) * 2))
    return aus_maske(voll & ~kante & 1, mm)


def aus_maske(m, mm):
    k, baum = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    g = Polygon()
    for i in sorted(range(len(k)), key=lambda i: baum[0][i][3] >= 0):   # erst außen, dann Löcher
        if len(k[i]) > 8:
            p = Polygon(k[i][:, 0] * mm).buffer(0)
            g = g.union(p) if baum[0][i][3] < 0 else g.difference(p)
    return g.buffer(-.5).buffer(1.).buffer(-.5).simplify(.06)


def aus_svg(pfad):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.svgLib.path import SVGPath

    from makpac_schild import Schrift
    wurzel = ET.parse(pfad).getroot()
    if any("transform" in e.attrib for e in wurzel.iter()):
        print("HINWEIS: Die SVG enthält transform. Sieht die Vorschau falsch aus, in Inkscape „Pfad vereinen“ und neu speichern.")
    stift = DecomposingRecordingPen({})
    SVGPath(str(pfad)).draw(stift)
    ringe = [Polygon(q * [1, -1]).buffer(0) for q in Schrift._flach(stift.value)]
    g = Polygon()
    for p in ringe:                                                      # gerade/ungerade wie bei Symbolen üblich
        g = g.symmetric_difference(p)
    if g.is_empty:
        raise SystemExit("Keine gefüllten Pfade gefunden. Linien vorher in Flächen umwandeln.")
    return g


def einpassen(g):
    """Auf die Fläche des Seitenschilds bringen, Mitte auf 0/0."""
    x0, y0, x1, y1 = g.bounds
    f = min(FLAECHE[0] / (x1 - x0), FLAECHE[1] / (y1 - y0))
    return affinity.scale(affinity.translate(g, -(x0 + x1) / 2, -(y0 + y1) / 2), f, f, origin=(0, 0))


def flaechen(g):
    return [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if isinstance(p, Polygon) and p.area > .5]


def pruefe(g):
    r = FEIN / 2 - .05
    duenn = sum(p.area for p in flaechen(g.difference(g.buffer(-r).buffer(r + .15))))
    eng = sum(p.area for p in flaechen(g.buffer(r).buffer(-r - .15).difference(g)))
    duenn, eng = (v if v > 2 else 0 for v in (duenn, eng))               # darunter sind es nur gerundete Ecken
    if duenn:
        print(f"HINWEIS: {duenn:.0f} mm² sind schmaler als {FEIN} mm und drucken unsauber. Linien verbreitern")
    if eng:
        print(f"HINWEIS: {eng:.0f} mm² Lücken sind schmaler als {FEIN} mm und laufen zu. Abstände vergrößern")
    return not (duenn or eng)


def konturen(g):
    aus = []
    for p in flaechen(g):
        p = orient(p.simplify(.03))
        aus += [np.round(np.array(q.coords)[:-1], 2).tolist() for q in (p.exterior, *p.interiors)]
    return aus


def tafel(symbole, pfad):
    """Alle Symbole hell auf dunkel nebeneinander."""
    aus = []
    for name, k in symbole:
        b = np.full((360, 520, 3), 30, np.uint8)
        cv2.fillPoly(b, [np.round((np.array(q) * [3, -3] + [260, 190]) * 16).astype(np.int32) for q in k], (244, 244, 244), cv2.LINE_AA, 4)
        cv2.putText(b, name, (14, 28), cv2.FONT_HERSHEY_SIMPLEX, .65, (170, 170, 170), 1, cv2.LINE_AA)
        aus.append(b)
    je = min(4, len(aus))
    while len(aus) % je:
        aus.append(np.full_like(aus[0], 30))
    cv2.imencode(".png", np.vstack([np.hstack(aus[i:i + je]) for i in range(0, len(aus), je)]))[1].tofile(str(pfad))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q = a.add_mutually_exclusive_group(required=True)
    q.add_argument("--formen", help="JSON mit der Liste \"formen\"")
    q.add_argument("--modell", help="STL oder 3MF, so gedreht, wie es stehen soll")
    q.add_argument("--svg", help="SVG mit gefüllten Pfaden")
    q.add_argument("--alle", action="store_true", help="alle Symbole mit Formen neu berechnen")
    a.add_argument("--name", help="Kleinbuchstaben, Ziffern und _")
    a.add_argument("--blick", choices=BLICK, default="vorn", help="Blickrichtung auf das Modell")
    a.add_argument("--linie", type=float, default=1.6, help="Breite der dunklen Kantenlinien in mm")
    a.add_argument("--aus", default=str(SYMBOLE), help="Zielordner, Standard assets/symbole")
    a.add_argument("--bild", help="Vorschau als PNG, Standard: symbol_NAME.png im aktuellen Ordner")
    o = a.parse_args()
    if o.alle:
        fertig = []
        for p in sorted(SYMBOLE.glob("*.json")):
            s = json.loads(p.read_text(encoding="utf8"))
            print(p.stem)
            if "formen" in s:
                g = einpassen(aus_formen(s["formen"]))
                pruefe(g)
                s["konturen"] = konturen(g)
                schreibe(p, s)
            k = [np.array(q) for q in s["konturen"]]
            u, v = np.concatenate(k).min(0), np.concatenate(k).max(0)
            fertig.append((p.stem, [(q - (u + v) / 2) * min(FLAECHE / (v - u)) for q in k]))
        tafel(fertig, o.bild or "symbole.png")
        print("geschrieben:", o.bild or "symbole.png")
        return
    if not o.name or not re.fullmatch(r"[a-z][a-z0-9_]*", o.name):
        a.error("--name nur aus Kleinbuchstaben, Ziffern und _")
    if o.formen:
        try:
            s = json.loads(Path(o.formen).read_text(encoding="utf8"))
            s = {"formen": s["formen"]}
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise SystemExit(f"{o.formen}: keine lesbare JSON mit \"formen\" ({e})")
        g = aus_formen(s["formen"])
    else:
        s, g = {}, aus_modell(o.modell, o.blick, o.linie) if o.modell else aus_svg(o.svg)
    if g.is_empty:
        raise SystemExit("Es bleibt nichts übrig. Reihenfolge der Formen prüfen, sie wirken von oben nach unten.")
    g = einpassen(g)
    gut = pruefe(g)
    s["konturen"] = konturen(g)
    ziel = Path(o.aus)
    ziel.mkdir(parents=True, exist_ok=True)
    schreibe(ziel / f"{o.name}.json", s)
    bild = o.bild or f"symbol_{o.name}.png"
    tafel([(o.name, s["konturen"])], bild)
    print(f"geschrieben: {ziel / o.name}.json, Vorschau {bild}" + (", druckbar" if gut else ""))


def schreibe(pfad, s):
    zeilen = []
    if "formen" in s:
        zeilen.append('"formen": [\n  ' + ",\n  ".join(json.dumps(f, ensure_ascii=False) for f in s["formen"]) + "\n]")
    zeilen.append('"konturen": ' + json.dumps(s["konturen"], separators=(",", ":")))
    Path(pfad).write_text("{\n" + ",\n".join(zeilen) + "\n}\n", encoding="utf8")


if __name__ == "__main__":
    main()
