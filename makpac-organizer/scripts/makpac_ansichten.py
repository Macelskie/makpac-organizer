#!/usr/bin/env python3
"""Alle Standardansichten eines MAKPAC als PNG, dazu ein Stapelbild mehrerer Koffer.

  makpac_ansichten.py --groesse 2 --einsatz U1.stl U2.stl --kleinteile keil.stl --inhalt matte.stl \
      --schild vorn.3mf --schild-seite seite.3mf --aus ansichten
  makpac_ansichten.py --stapel 3:vorn3.3mf:seite3.3mf 2:vorn2.3mf:seite2.3mf --aus ansichten

Alle Netze in Kofferkoordinaten, siehe makpac_koffer.py. Schilder dürfen so sein, wie der
Schildgenerator sie schreibt, sie werden selbst platziert (vorn, rechts, links).
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import makpac_koffer as mk
import netz

FARBE = dict(koffer="#2B8C99", deckel="#2B8C99", einsatz=netz.filamentfarbe("einsatz"), kleinteile=netz.filamentfarbe("kleinteile"), platte=netz.filamentfarbe("schild_platte"), schrift=netz.filamentfarbe("schild_schrift"), beschlag="#24282B")
INHALT = ["#E08A2E", "#4C8FD6", "#C9CED3", "#5FB58A", "#D9604A", "#B9A46A"]


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def zeichne(teile, blick, oben=(0, 0, 1), breite=1400, hoehe=1050, rand=.06):
    """Parallelprojektion mit Tiefenpuffer. teile: [(Dreiecke, Farbe)]; blick: Richtung zur Kamera."""
    w = np.array(blick, float) / np.linalg.norm(blick)
    r = np.cross(oben, w)
    r /= np.linalg.norm(r)
    R = np.stack([r, np.cross(w, r), w])
    alles = [t @ R.T for t, _ in teile]
    u = np.min([a.reshape(-1, 3).min(0) for a in alles], 0)
    o = np.max([a.reshape(-1, 3).max(0) for a in alles], 0)
    ss = 2
    W, H = breite * ss, hoehe * ss
    f = min(W * (1 - 2 * rand) / (o[0] - u[0]), H * (1 - 2 * rand) / (o[1] - u[1]))
    P = np.concatenate(alles)
    farbe = np.concatenate([np.tile(rgb(c), (len(t), 1)) for t, c in teile])
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    laenge = np.linalg.norm(n, axis=1)
    gut = laenge > 1e-9
    P, farbe, n = P[gut], farbe[gut], n[gut] / laenge[gut, None]
    vorn = n[:, 2] > 0
    P, farbe, n = P[vorn], farbe[vorn], n[vorn]
    X = (P[:, :, 0] - (u[0] + o[0]) / 2) * f + W / 2
    Y = H / 2 - (P[:, :, 1] - (u[1] + o[1]) / 2) * f
    Z = (o[2] - P[:, :, 2]) / (o[2] - u[2] + 1e-9)
    puffer = np.full(W * H, np.iinfo(np.int64).max, np.int64)
    # Dreiecke abtasten: entlang der längsten Kante und quer dazu getrennt, sonst kosten Splitter Minuten
    seiten = np.stack([np.hypot(X[:, (i + 1) % 3] - X[:, i], Y[:, (i + 1) % 3] - Y[:, i]) for i in range(3)], 1)
    dreh = (seiten.argmax(1)[:, None] + np.arange(3)) % 3
    XYZ = np.stack([np.take_along_axis(q, dreh, 1) for q in (X, Y, Z)], 1)
    lang = seiten.max(1)
    inhalt = np.abs((X[:, 1] - X[:, 0]) * (Y[:, 2] - Y[:, 0]) - (X[:, 2] - X[:, 0]) * (Y[:, 1] - Y[:, 0]))
    stufen = lambda v: np.ceil(np.log2(np.maximum(v * 1.6, 1))).astype(int)
    su, sv = stufen(lang), stufen(inhalt / np.maximum(lang, 1e-9))
    for s in np.unique(su * 64 + sv):
        i, j = np.meshgrid(np.linspace(0, 1, 2 ** (s // 64) + 1), np.linspace(0, 1, 2 ** (s % 64) + 1), indexing="ij")
        i, j = i.ravel(), j.ravel()
        G = np.stack([(1 - j) * (1 - i), (1 - j) * i, j])
        ids = np.flatnonzero(su * 64 + sv == s)
        block = max(1, 4_000_000 // G.shape[1])
        for q in range(0, len(ids), block):
            t = ids[q:q + block]
            p = XYZ[t] @ G
            x, y = p[:, 0].astype(np.int32), p[:, 1].astype(np.int32)
            schl = (p[:, 2] * (1 << 34)).astype(np.int64) << 24 | t[:, None]
            innen = (x >= 0) & (x < W) & (y >= 0) & (y < H)
            np.minimum.at(puffer, y[innen].astype(np.int64) * W + x[innen], schl[innen])
    da = puffer != np.iinfo(np.int64).max
    bild = np.full((W * H, 3), 244.)
    t = (puffer[da] & 0xFFFFFF).astype(int)
    licht = np.array([-.35, .55, .76])
    hell = .42 + .5 * np.clip(n[t] @ (licht / np.linalg.norm(licht)), 0, 1) + .12 * n[t, 2]
    bild[da] = farbe[t] * hell[:, None] + 14 * hell[:, None]
    tiefe = np.where(da, puffer >> 24, 1 << 34).reshape(H, W).astype(np.float32) / np.float32(1 << 34) * np.float32(o[2] - u[2])
    # Ecken und Fächer abdunkeln, damit man die Tiefe lesen kann
    ao = np.clip((tiefe - cv2.GaussianBlur(tiefe, (0, 0), 14 * ss)) / 45, 0, .42)
    kanten = np.clip((np.abs(cv2.Laplacian(tiefe, cv2.CV_32F, ksize=3)) - 2.5) / 10, 0, .45)
    m = np.where(da.reshape(H, W), (1 - ao) * (1 - kanten), 1)
    bild = np.clip(bild.reshape(H, W, 3) * m[:, :, None], 0, 255).astype(np.uint8)[:, :, ::-1]
    return cv2.resize(bild, (breite, hoehe), interpolation=cv2.INTER_AREA)


def schildteile(pfad, seite):
    """Schild hochkant ins Schildfeld setzen, bündig zur Unterkante."""
    t = netz.lies(pfad)
    p = t.reshape(-1, 3)
    grund = p[:, 2] < p[:, 2].max() - .9
    t = t - [(p[:, 0].min() + p[:, 0].max()) / 2, p[:, 1].min(), p[grund, 2].min()]
    # Vier Höhen: Platte unten, Schrift unten (0,02 mm tiefer als Platte oben), Platte oben, Schrift oben
    z = np.unique(t[:, :, 2].round(3))
    schrift = np.isin(t[:, :, 2].round(3), z[[1, 3]]).all(1) if len(z) == 4 else np.zeros(len(t), bool)
    # Unterkante des Schildfelds im Modell bei z=-1,6; das Schild geht bündig bis dorthin
    if seite == "vorn":
        q = np.stack([t[:, :, 0], -144.5 - t[:, :, 2], t[:, :, 1] - 1.6], 2)
    elif seite == "links":
        q = np.stack([-194.5 - t[:, :, 2], -t[:, :, 0] - 35, t[:, :, 1] - 1.6], 2)
    else:                 # rechte Seite, von vorn gesehen (+x), Feldmitte bei y=-35
        q = np.stack([194.5 + t[:, :, 2], t[:, :, 0] - 35, t[:, :, 1] - 1.6], 2)
    return [(q[~schrift], FARBE["platte"]), (q[schrift], FARBE["schrift"])]


def halb(t, farbe, x=0.):
    """Schnitt bei x: die Hälfte x <= 0 behalten und die Schnittfläche schließen."""
    s = t[:, :, 0] <= x
    aus = [t[s.all(1)]]
    for i in np.flatnonzero(s.any(1) & ~s.all(1)):
        p, k = t[i], []
        for a in range(3):
            b = (a + 1) % 3
            if p[a, 0] <= x:
                k.append(p[a])
            if (p[a, 0] <= x) != (p[b, 0] <= x):
                k.append(p[a] + (x - p[a, 0]) / (p[b, 0] - p[a, 0]) * (p[b] - p[a]))
        aus.append(np.array([[k[0], k[j], k[j + 1]] for j in range(1, len(k) - 1)]))
    teile = [(np.concatenate(aus), farbe)]
    deckel = []
    for aussen, loecher in netz.gruppiere(netz.schnitt(t[:, :, [1, 2, 0]], x)):
        try:
            d = netz.dreiecke_2d(aussen, loecher)
        except ValueError:
            continue
        deckel.append(np.concatenate([np.full(d.shape[:2] + (1,), x), d], 2))
    if deckel:
        teile.append((np.concatenate(deckel), "#%02X%02X%02X" % tuple((rgb(farbe) * .45 + 255 * .55).astype(int))))
    return teile


def deckel_offen(t, g, grad=100):
    """Um die Scharnierachse hinten klappen."""
    a, m = -np.radians(grad), np.array([0, 136.5, mk.GROESSEN[g]["rand"] - 17.8])
    R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return (t - m) @ R.T + m


def koffer(g, schild=None, schild_seite=None):
    """(Unterteil mit Anbauteilen, Deckel mit Griff) als Teilelisten."""
    griff, anbau = mk.beschlaege(g)
    # Scharnierschiene: Querstrebe zwischen den Scharnierstiften, nach Fotos geschätzt
    w = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    y, z = 129., mk.GROESSEN[g]["rand"] - 16.7
    schiene = np.concatenate([netz.extrudiere([np.column_stack([11 * np.cos(w), 11 * np.sin(w)])], -170, 170),
                              netz.extrudiere([np.array([(4.5, -20), (9.5, -20), (9.5, 0), (4.5, 0)], float)], -170, 170)])
    schiene = schiene[:, :, [2, 0, 1]] + [0, y, z]
    unten = [(mk.unterteil(g), FARBE["koffer"]), (schiene, FARBE["koffer"]), (anbau, FARBE["beschlag"])]
    if schild:
        unten += schildteile(schild, "vorn")
    if schild_seite:
        unten += schildteile(schild_seite, "rechts") + schildteile(schild_seite, "links")
    return unten, [(mk.deckel(g), FARBE["deckel"]), (griff, FARBE["beschlag"])]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--groesse", type=int, choices=mk.GROESSEN, default=2)
    a.add_argument("--einsatz", nargs="*", default=[], help="Druckteile in Einbaulage")
    a.add_argument("--kleinteile", nargs="*", default=[], help="Verbinder, Achsen usw. in Einbaulage")
    a.add_argument("--inhalt", nargs="*", default=[], help="Werkzeuge in Einbaulage")
    a.add_argument("--schild", help="3MF des vorderen Schilds")
    a.add_argument("--schild-seite", help="3MF des Seitenschilds, kommt rechts und links hin")
    a.add_argument("--einsatz-blick", type=float, choices=(-1, 1), default=-1, help="Einsatz allein von vorn (-1) oder vom Scharnier (1)")
    a.add_argument("--stapel", nargs="*", help="Koffer von unten nach oben als GROESSE:VORN.3mf:SEITE.3mf")
    a.add_argument("--nur", nargs="*", help="nur diese Ansichten, z. B. 01 05")
    a.add_argument("--aus", default="ansichten")
    o = a.parse_args()
    raus = Path(o.aus)
    raus.mkdir(parents=True, exist_ok=True)
    hoch = lambda teile, z: [(t + [0, 0, z], f) for t, f in teile]
    vorn, hinten = (.55, -1., .62), (-.6, 1., .55)
    if o.stapel:
        teile, z = [], 0.
        for eintrag in o.stapel:
            g, *s = eintrag.split(":")
            unten, d = koffer(int(g), *[q or None for q in s])
            teile += hoch(unten + d, z + 3.6)
            z += mk.GROESSEN[int(g)]["aussen"][2]
        cv2.imwrite(str(raus / "stapel.png"), zeichne(teile, (.55, -1., .35), breite=1050, hoehe=1400))
        print(raus / "stapel.png")
        return
    g = o.groesse
    unten, d = koffer(g, o.schild, o.schild_seite)
    einsatz = [(netz.lies(p), FARBE["einsatz"]) for p in o.einsatz] + [(netz.lies(p), FARBE["kleinteile"]) for p in o.kleinteile]
    inhalt = [(netz.lies(p), INHALT[i % len(INHALT)]) for i, p in enumerate(o.inhalt)]
    drin, H = einsatz + inhalt, mk.GROESSEN[g]["rand"]
    offen = [(deckel_offen(t, g), f) for t, f in d]
    oben = ((0, -.001, 1), (0, 1, 0))
    bilder = {"01_fertig": (unten + d, vorn), "02_fertig_hinten": (unten + d, hinten),
              "03_front": (unten + d, (0, -1, .001)), "04_seite": (unten + d, (1, 0, .001))}
    if drin:
        bilder["05_offen"] = (unten + drin + offen, (.4, -1., .85))
        if inhalt and einsatz:
            bilder["06_offen_leer"] = (unten + einsatz + offen, (.4, -1., .85))
        bilder["07_oben"] = (unten + drin, *oben)
        if inhalt and einsatz:
            bilder["08_oben_leer"] = (unten + einsatz, *oben)
            bilder["09_einsatz_bestueckt"] = (drin, (-.5, o.einsatz_blick, .95))
        bilder["10_einsatz"] = (einsatz or drin, (-.5, o.einsatz_blick, .95))
        ez = max(t[:, :, 2].max() for t, _ in drin)
        bilder["11_explosion"] = (unten + hoch(einsatz, H + 25) + hoch(inhalt, H + 25 + .75 * ez) + hoch(d, H + 1.9 * ez + 40), vorn)
    else:
        bilder["05_offen"] = (unten + offen, (.4, -1., .85))
        bilder["07_oben"] = (unten, *oben)
    bilder["12_schnitt"] = ([q for t, f in unten + drin + d if (t[:, :, 0] <= 0).any() for q in halb(t, f)], (1., -.28, .3))
    klein = []
    for n, b in bilder.items():
        if o.nur and n[:2] not in o.nur:
            continue
        q = zeichne(*b)
        cv2.imwrite(str(raus / f"{n}.png"), q)
        klein.append(cv2.resize(q, (700, 525), interpolation=cv2.INTER_AREA))
        print(raus / f"{n}.png")
    while len(klein) % 3:
        klein.append(np.full_like(klein[0], 244))
    cv2.imwrite(str(raus / "uebersicht.png"), np.vstack([np.hstack(klein[i:i + 3]) for i in range(0, len(klein), 3)]))


if __name__ == "__main__":
    main()
