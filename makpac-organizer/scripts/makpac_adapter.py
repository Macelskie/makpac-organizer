#!/usr/bin/env python3
"""Rohradapter: Anschlussmaße aus vorhandenen Teilen lesen und zwei Seiten verbinden.

  makpac_adapter.py --messen aufsatz.stl alter_adapter.stl        nennt alle Rohrstücke, innen und außen
  makpac_adapter.py --innen 35.5 22.5 --tiefe 46 30 --aus project --name saugadapter
                                                                 schreibt saugadapter.part.txt und saugadapter.stl
Reihenfolge immer: erst Saugerseite, dann Geräteseite. Teile, die schon passen, geben das Maß vor. Dann keine Passprobe.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz

VORLAGE = Path(__file__).resolve().parents[1] / "assets/3d_builds/bausteine/saugadapter.part.txt"


def rohre(d, runden=4000, saat=1):
    """Zylinderflächen im Netz: [(Fläche, 'innen'|'außen', Durchmesser, Länge)]."""
    z = np.random.default_rng(saat)
    n = np.cross(d[:, 1] - d[:, 0], d[:, 2] - d[:, 0])
    fl = np.linalg.norm(n, axis=1) / 2
    gut = fl > 1e-6
    d, n, fl = d[gut], n[gut] / fl[gut, None] / 2, fl[gut]
    rest, aus, gesamt = np.ones(len(d), bool), [], fl.sum()
    for _ in range(8):
        idx = np.flatnonzero(rest)
        if len(idx) < 12:
            break
        p, beste = fl[idx] / fl[idx].sum(), (0,)
        for i, j in zip(z.choice(idx, runden // 4, p=p), z.choice(idx, runden // 4, p=p)):
            a = np.cross(n[i], n[j])
            l = np.linalg.norm(a)
            if l < .2:
                continue
            a /= l
            u = n[i]
            v = np.cross(a, u)
            e = np.concatenate([d[i], d[j]])                 # Kreis durch die Ecken beider Flächen
            q = np.c_[e @ u, e @ v]
            m, fehl, rang, _ = np.linalg.lstsq(np.c_[2 * q, np.ones(6)], (q ** 2).sum(1), rcond=None)
            rr = np.sqrt(max(m[2] + m[0] ** 2 + m[1] ** 2, 0))
            if rang < 3 or not 3 < rr < 120 or np.abs(np.linalg.norm(q - m[:2], axis=1) - rr).max() > .03:
                continue
            c = m[0] * u + m[1] * v
            s = (c - d[i, 0]) @ n[i]
            w = d[idx] - c
            q = w - (w @ a)[..., None] * a
            rad = np.linalg.norm(q, axis=2)
            ok = (np.abs(rad - rr).max(1) < .06) & (np.abs(n[idx] @ a) < .03)
            summe = fl[idx[ok]].sum()
            if summe > beste[0]:
                beste = (summe, idx[ok], rad[ok], (w @ a)[ok], "innen" if s > 0 else "außen", n[idx[ok]], q[ok])
        if beste[0] < .015 * gesamt:
            break
        rest[beste[1]] = False
        # Winkelabdeckung: nur echte Rohre, keine Ausrundungen
        r0 = beste[6][:, 0] / np.linalg.norm(beste[6][:, 0], axis=1)[:, None]
        if np.linalg.norm(np.average(r0, axis=0, weights=fl[beste[1]])) < .25:
            aus.append((beste[0], beste[4], 2 * float(np.median(beste[2])), min(float(np.ptp(beste[3])), 1.04 * beste[0] / (2 * np.pi * float(np.median(beste[2]))))))
    return aus


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--messen", nargs="+")
    a.add_argument("--innen", type=float, nargs=2, metavar=("SAUGER", "GERAET"))
    a.add_argument("--tiefe", type=float, nargs=2, default=(40, 30))
    a.add_argument("--wand", type=float, nargs=2, default=(3.25, 1.5))
    a.add_argument("--titel", default="Saugadapter")
    a.add_argument("--name", default="saugadapter")
    a.add_argument("--aus", default=".")
    o = a.parse_args()
    for f in o.messen or []:
        print(Path(f).name)
        for _, art, dm, lang in sorted(rohre(netz.lies(f)), key=lambda q: -q[0]):
            print(f"  {art:6s} Ø {dm:5.1f} mm, {lang:5.1f} mm lang")
    if not o.innen:
        return
    (ia, ib), (la, lb), (wa, wb) = o.innen, o.tiefe, o.wand
    ra, rb = ia / 2 + wa, ib / 2 + wb
    konus = max(18., round(abs(ra - rb) * 3.2))                # flach genug für Druck ohne Stützen
    z1 = la + konus
    ende = z1 + lb
    t = VORLAGE.read_text(encoding="utf8")
    for k, v in (("@TITEL@", o.titel), ("@FARBE@", netz.filamentfarbe("kleinteile").lower()), ("@IA@", ia), ("@AA@", 2 * ra), ("@LA@", la), ("@IB@", ib), ("@AB@", 2 * rb), ("@LB@", lb), ("@KONUS@", konus)):
        t = t.replace(k, v if isinstance(v, str) else f"{v:g}")
    ziel = Path(o.aus)
    ziel.mkdir(parents=True, exist_ok=True)
    (ziel / f"{o.name}.part.txt").write_text(t, encoding="utf8")
    p = np.array([(ia / 2 + 1, 0), (ra - .6, 0), (ra, .6), (ra, la + 3), (rb, z1 + 2), (rb, ende - .4), (rb - .4, ende), (ib / 2 + .8, ende), (ib / 2, ende - 1.2), (ib / 2, z1), (ia / 2, la), (ia / 2, 1)])
    w = np.linspace(0, 2 * np.pi, 97)
    q = np.stack([np.stack([p[:, 0] * np.cos(b), p[:, 0] * np.sin(b), p[:, 1]], 1) for b in w])
    q[-1] = q[0]
    d = []
    for i in range(96):
        for j in range(len(p)):
            k = (j + 1) % len(p)
            d += [[q[i, j], q[i + 1, j], q[i + 1, k]], [q[i, j], q[i + 1, k], q[i, k]]]
    d = np.array(d)
    d = d if netz.volumen(d) > 0 else d[:, ::-1]
    netz.schreibe_stl(ziel / f"{o.name}.stl", d)
    print(f"{o.name}: {2 * ra:.1f} mm dick, {ende:.0f} mm lang, dicht: {netz.dicht(d)}")


if __name__ == "__main__":
    main()
