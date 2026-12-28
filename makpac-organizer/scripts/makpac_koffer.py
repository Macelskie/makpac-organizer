#!/usr/bin/env python3
"""Koffergeometrie MAKPAC Größe 1 bis 4.

  makpac_koffer.py masse
  makpac_koffer.py netz      --groesse 3 --teil komplett --aus koffer3.stl
  makpac_koffer.py kontur    --groesse 2 --z 20 --abstand 0.5 --aus kontur.svg
  makpac_koffer.py passprobe --groesse 2 --aus passprobe
  makpac_koffer.py pruefe    --groesse 2 einsatz.stl

Koordinaten in mm: Mitte des Koffers x=y=0, vorn (Verschlüsse) ist -y, Scharnier +y, z=0 auf dem Boden
zwischen den Rippen. Woher die Maße kommen, steht in references/masse.md.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz

KOFFER = Path(__file__).resolve().parents[1] / "assets" / "koffer"
# Boden = z der Bodenfläche im verdoppelten Original; deckel = tiefste Stelle des Deckels über dem Boden
GROESSEN = {
    1: dict(nummer="821549-5", aussen=(395, 295, 105), innen=(377, 277, 72), boden=3.6, rand=80.2, deckel=75.9),
    2: dict(nummer="821550-0", aussen=(395, 295, 157), innen=(377, 277, 124), boden=-48.9, rand=132.7, deckel=128.4),
    3: dict(nummer="821551-8", aussen=(395, 295, 210), innen=(375, 277, 176), boden=-101.4, rand=185.2, deckel=180.9),
    4: dict(nummer="821552-6", aussen=(395, 295, 315), innen=(360, 277, 281), boden=-206.4, rand=290.2, deckel=285.9),
}
MODELL_INNEN = (383.0, 283.0)  # lichte Weite des Nachbaus in der Mitte
RIPPE_H = 2.8  # Höhe der Bodenrippen, aus der passenden Bodenplatte (Oberkante bündig mit den Rippen)
_K = [(87.2, -143.9), (135.1, -143.9), (135.1, -128.8), (175.5, -128.8), (175.5, -121.8), (193.4, -121.8), (193.4, -117.9),
      (190.4, -117.9), (190.4, 49.4), (193.4, 49.4), (193.4, 75.9), (178.4, 75.9), (178.4, 116.9), (175.4, 116.9), (175.4, 141.9)]
# Umriss einer gut bewerteten Bodenplatte für echte MAKPAC, auf die Koffermitte ausgerichtet
BELEGT = np.array([(87.2, -140.8)] + _K + [(-x, y) for x, y in _K[::-1]] + [(-87.2, -140.8)], float)
_R = [(144.2, 87.2), (144.2, 116.1), (60, 57.6)]
# Rippenkreuz im echten Koffer, aus den Aussparungen derselben Platte. Es sitzt rund 3 mm Richtung Scharnier versetzt.
RIPPEN = [np.array([(70.4, 35.4)] + _R + [(-x, y) for x, y in _R[::-1]] + [(-70.4, 35.4), (-70.4, -34.5), (-144.2, -85.3), (-144.2, -115), (-55.5, -53.8),
                   (55.5, -53.8), (144.2, -115), (144.2, -85.3), (70.4, -34.5)], float),
          np.array([(-47.3, -30), (47.7, -30), (47.7, 35), (-47.3, 35)], float)]


def unterteil(g):
    return netz.lies(KOFFER / f"unterteil_{g}.3mf") * 2 - [197.5, 147.5, GROESSEN[g]["boden"]]


def deckel(g):
    d = netz.lies(KOFFER / "deckel.3mf") * 2
    return np.stack([d[:, :, 0] - 197.5, 143 - d[:, :, 1], 191.3975 - d[:, :, 2] - GROESSEN[g]["boden"]], 2)


def beschlaege(g, fuesse_mit=True):
    """(am Deckel, am Unterteil): Griff mit Stiften | Verschlüsse, Scharnierstifte und Füße in Einbaulage."""
    mitte, seite = (netz.lies(KOFFER / f"griff_{n}.3mf") * 2 for n in ("mitte", "seite"))
    h = GROESSEN[g]["rand"] - GROESSEN[2]["rand"]
    m = np.stack([mitte[:, :, 0] - 197.5, 141.5 - mitte[:, :, 2], mitte[:, :, 1] - 48.6 + h], 2)
    s1 = np.stack([seite[:, :, 2] - 280.5, seite[:, :, 1] - 191, 200.9 - seite[:, :, 0] + h], 2)
    s2 = np.stack([280.5 - seite[:, :, 2], seite[:, :, 1] - 191, seite[:, :, 0] + 85.9 + h], 2)
    v = netz.lies(KOFFER / "verschluss.3mf") * 2
    klappe = [np.stack([x - v[:, :, 0] + 21.9, -144.6 + v[:, :, 2], v[:, :, 1] + 174.8 + h], 2) for x in (-158.5, 158.5)]
    # Stifte: Sie halten Griff und Deckel in ihren Drehpunkten, je zwei Stück
    p = netz.lies(KOFFER / "stift_griff.3mf") * 2
    griffstifte = [np.stack([-88.7 - (p[:, :, 2] - 353), p[:, :, 1] - 147.5, 143.4 + p[:, :, 0] + 26.5 + h], 2),
                   np.stack([88.7 + (p[:, :, 2] - 353), p[:, :, 1] - 147.5, 143.4 - p[:, :, 0] - 26.5 + h], 2)]
    p = netz.lies(KOFFER / "stift_deckel.3mf") * 2
    scharnier = [np.stack([-197.4 + (p[:, :, 2] - 65.5), p[:, :, 1] - 147.5, 114.9 - p[:, :, 0] + 2.5 + h], 2),
                 np.stack([197.4 - (p[:, :, 2] - 65.5), p[:, :, 1] - 147.5, 114.9 + p[:, :, 0] - 2.5 + h], 2)]
    fuesse = []
    for n in ("vorn", "hinten"):
        f = netz.lies(KOFFER / f"fuss_{n}.3mf") * 2
        links = np.stack([f[:, :, 0] - 197.5, -f[:, :, 1] - 147.5, 163.3 - f[:, :, 2]], 2)
        fuesse += [links, links + [317, 0, 0]]
    return np.concatenate([m, s1, s2] + griffstifte), np.concatenate(klappe + scharnier + (fuesse if fuesse_mit else []))


def nutzkontur(luft=.6):
    """Umriss des Nutzraums. Dieselben Zahlen stehen in assets/3d_builds/basis/freiraum.part.txt, ein Test vergleicht beide."""
    bx, vorn, hinten, vx1, vy1, vx2, vy2, sx, sy = (v - luft for v in (190.4, 140.8, 141.5, 135.1, 128.7, 175.5, 121.8, 175.4, 75.7))
    k = [(vx1, -vorn), (vx1, -vy1), (vx2, -vy1), (vx2, -vy2), (bx, -vy2), (bx, sy), (sx, sy), (sx, hinten)]
    return np.array(k + [(-x, y) for x, y in k[::-1]])


class Raster:
    """Ebene Flächen als Bild, damit Versatz und Abstand ohne CAD-Bibliothek gehen."""

    def __init__(self, mm=.2, halb=(205, 155)):
        import cv2
        self.cv2, self.mm, self.halb = cv2, mm, np.array(halb, float)
        self.form = (int(2 * halb[1] / mm), int(2 * halb[0] / mm))

    def bild(self, konturen):
        b = np.zeros(self.form, np.uint8)
        p = [np.round((k + self.halb) / self.mm * 16).astype(np.int32) for k in konturen]
        if p:
            self.cv2.fillPoly(b, p, 255, shift=4)
        return b

    def nach_innen(self, b, abstand):
        b = self.cv2.copyMakeBorder(b, 1, 1, 1, 1, self.cv2.BORDER_CONSTANT, value=0)
        d = self.cv2.distanceTransform(b, self.cv2.DIST_L2, 5)[1:-1, 1:-1] * self.mm
        return (d > abstand).astype(np.uint8) * 255

    def konturen(self, b, genau=.12):
        k, _ = self.cv2.findContours(b, self.cv2.RETR_CCOMP, self.cv2.CHAIN_APPROX_NONE)
        aus = []
        for q in k:
            q = self.cv2.approxPolyDP(q, genau / self.mm, True)[:, 0].astype(float)
            if len(q) > 2:
                aus.append(q * self.mm - self.halb)
        return aus


def freiraum(g, r, z=5., breite=None, tiefe=None, eng=True):
    """Bild des Innenraums aus dem 3D-Modell. eng=True schneidet ihn zusätzlich mit dem Umriss der Bodenplatte."""
    treffer = [k for k in netz.schnitt(unterteil(g), min(max(z, 3.), GROESSEN[g]["rand"] - 6)) if netz._drin((.3, .2), k)]
    modell = min(treffer, key=lambda q: abs(netz.flaeche(q)))
    f = [(w / m if w else 1.) for w, m in zip((breite, tiefe), MODELL_INNEN)]
    bild = r.bild([modell * f])
    return bild & r.bild([BELEGT * f]) if eng else bild


def svg(pfad, konturen):
    p = np.concatenate(konturen)
    a, b = p.min(0) - 2, p.max(0) + 2
    d = " ".join("M" + " L".join(f"{x:.3f},{-y:.3f}" for x, y in k) + "Z" for k in konturen)
    Path(pfad).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{b[0]-a[0]:.2f}mm" height="{b[1]-a[1]:.2f}mm" viewBox="{a[0]:.2f} {-b[1]:.2f} {b[0]-a[0]:.2f} {b[1]-a[1]:.2f}"><path fill-rule="evenodd" d="{d}"/></svg>\n')


def passprobe(ordner, g, breite, tiefe, band=9., dicke=1.2):
    """Flacher Rahmen aus vier Ecken. Liegt er im echten Koffer sauber an, stimmt die Kontur."""
    r = Raster(.1)
    voll = freiraum(g, r, 5, breite, tiefe)
    voll = r.nach_innen(voll, .5)
    ring = voll & ~r.nach_innen(voll, band)
    h, b = ring.shape
    Path(ordner).mkdir(parents=True, exist_ok=True)
    for name, ys, xs in (("hinten_links", slice(h // 2, h), slice(0, b // 2)), ("hinten_rechts", slice(h // 2, h), slice(b // 2, b)),
                         ("vorn_links", slice(0, h // 2), slice(0, b // 2)), ("vorn_rechts", slice(0, h // 2), slice(b // 2, b))):
        teil = np.zeros_like(ring)
        teil[ys, xs] = ring[ys, xs]
        d = netz.extrudiere(r.konturen(teil), 0, dicke)
        if not netz.dicht(d):
            raise SystemExit(f"{name}: Netz nicht dicht")
        q = d.reshape(-1, 3)
        d = d - [*((q.min(0) + q.max(0)) / 2)[:2], 0]
        netz.schreibe_stl(Path(ordner) / f"passprobe_{name}.stl", d)
        print(name, (q.max(0) - q.min(0)).round(1).tolist(), "mm")


def pruefe(g, dateien, breite, tiefe, hoehe, versatz, schritt=2.):
    e = np.concatenate([netz.lies(f) for f in dateien]) + versatz
    p = e.reshape(-1, 3)
    u, o = p.min(0), p.max(0)
    print(f"Einsatz: x {u[0]:.1f}..{o[0]:.1f}  y {u[1]:.1f}..{o[1]:.1f}  z {u[2]:.1f}..{o[2]:.1f} mm")
    fehler, hinweise = [], []
    bett = netz.bett()
    for f in dateien:
        m = np.ptp(netz.lies(f).reshape(-1, 3), 0)
        if m[0] > bett[0] or m[1] > bett[1] or m[2] > bett[2]:
            fehler.append(f"{Path(f).name}: {m[0]:.0f} x {m[1]:.0f} x {m[2]:.0f} mm passt nicht aufs Bett ({bett['modell']})")
    if o[2] > hoehe:
        fehler.append(f"Höhe {o[2]:.1f} mm ist größer als {hoehe} mm innen, der Deckel kann aufliegen")
    r, eng = Raster(.25), (np.inf, None)
    wand = 255 - freiraum(g, r, 5, breite, tiefe, eng=False)
    ecken = 255 - freiraum(g, r, 5, breite, tiefe) & ~wand
    in_ecke = 0.
    abstand = r.cv2.distanceTransform(255 - wand, r.cv2.DIST_L2, 5) * r.mm
    rippe = r.bild(RIPPEN)
    tief, auf_rippe = 0., 0.
    aussen = r.cv2.distanceTransform(wand, r.cv2.DIST_L2, 5) * r.mm
    for z in np.arange(max(u[2], 0) + .15, o[2], schritt):
        teil = r.bild(netz.schnitt(e, z))
        if not teil.any():
            continue
        if z < RIPPE_H:
            auf_rippe = max(auf_rippe, np.count_nonzero(teil & rippe) * r.mm ** 2)
        if np.count_nonzero(teil & wand) * r.mm ** 2 > 1:
            tief = max(tief, float(aussen[teil > 0].max()))
        in_ecke = max(in_ecke, np.count_nonzero(teil & ecken) * r.mm ** 2)
        abst = float(abstand[teil > 0].min())
        if abst < eng[0]:
            eng = (abst, z)
    if tief > .3:
        fehler.append(f"ragt bis zu {tief:.1f} mm über den Innenumriss hinaus")
    elif tief:
        hinweise.append(f"liegt bis zu {tief:.1f} mm am Umriss an, wird stramm")
    else:
        print(f"Engste Stelle zur Wand: {eng[0]:.1f} mm bei z={eng[1]:.0f}")
    if in_ecke > 3:
        hinweise.append("nutzt in den Ecken den letzten Millimeter: Eine passende Bodenplatte ist dort bis 7 mm kleiner. Ecken zur Sicherheit etwas kürzen")
    if auf_rippe > 3:
        fehler.append(f"{auf_rippe:.0f} mm² liegen auf den Bodenrippen. Der Einsatz steht dann bis {RIPPE_H - max(u[2], 0):.1f} mm höher (Oberkante {o[2] + RIPPE_H - max(u[2], 0):.1f} mm)")
    if o[1] - u[1] > 255:
        hinweise.append("tiefer als 255 mm: nur in Teilen unter die Scharnierschiene schieben, Verbinder erst im Koffer stecken")
    hinten = e[(e[:, :, 1].max(1) > 112) & (e[:, :, 2].max(1) > hoehe - 30)]
    if len(hinten):
        hinweise.append(f"hinten oben (y > 112, z > {hoehe - 30:.0f}) liegt die Scharnierschiene, dort Platz lassen")
    for f in fehler:
        print("FEHLER:", f)
    for h in hinweise:
        print("HINWEIS:", h)
    print("ERGEBNIS:", "passt nicht" if fehler else "passt in den Innenumriss")
    return not fehler


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="was", required=True)
    s.add_parser("masse")
    for n in ("netz", "kontur", "passprobe", "pruefe"):
        q = s.add_parser(n)
        q.add_argument("--groesse", type=int, choices=GROESSEN, default=2)
        if n != "netz":
            q.add_argument("--breite", type=float, help="gemessene lichte Breite in der Mitte, sonst belegter Umriss")
            q.add_argument("--tiefe", type=float, help="gemessene lichte Tiefe in der Mitte, sonst belegter Umriss")
        if n != "pruefe":
            q.add_argument("--aus", required=True)
        if n == "netz":
            q.add_argument("--teil", choices=("unterteil", "deckel", "komplett"), default="unterteil")
        if n == "kontur":
            q.add_argument("--z", type=float, default=5)
            q.add_argument("--abstand", type=float, default=.5, help="Luft zur Wand in mm")
        if n == "pruefe":
            q.add_argument("dateien", nargs="+")
            q.add_argument("--hoehe", type=float)
            q.add_argument("--versatz", type=float, nargs=3, default=(0, 0, 0), help="verschiebt die Dateien in Kofferkoordinaten")
    o = a.parse_args()
    if o.was == "masse":
        print(json.dumps({g: {k: v for k, v in m.items() if k != "boden"} for g, m in GROESSEN.items()}, ensure_ascii=False, indent=1))
        return
    innen = GROESSEN[o.groesse]["innen"]
    if o.was == "netz":
        t = {"unterteil": [unterteil], "deckel": [deckel], "komplett": [unterteil, deckel]}[o.teil]
        netz.schreibe_stl(o.aus, np.concatenate([f(o.groesse) for f in t]))
        print("geschrieben:", o.aus)
        return
    echt = netz.einstellungen("koffer")["gemessen_mm"][str(o.groesse)]
    b, t = o.breite or echt["breite"], o.tiefe or echt["tiefe"]
    if o.was == "kontur":
        r = Raster(.1)
        k = r.konturen(r.nach_innen(freiraum(o.groesse, r, o.z, b, t), o.abstand))
        k = [max(k, key=lambda q: abs(netz.flaeche(q)))]
        svg(o.aus, k) if o.aus.endswith(".svg") else Path(o.aus).write_text(json.dumps([q.round(3).tolist() for q in k]))
        print(f"{o.aus}: {np.ptp(k[0], 0).round(1).tolist()} mm, {len(k[0])} Punkte")
    elif o.was == "passprobe":
        passprobe(o.aus, o.groesse, b, t)
    else:
        sys.exit(0 if pruefe(o.groesse, o.dateien, b, t, o.hoehe or echt["hoehe"] or innen[2], o.versatz) else 1)


if __name__ == "__main__":
    main()
