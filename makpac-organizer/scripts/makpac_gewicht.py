#!/usr/bin/env python3
"""Filament und Druckzeit vor dem Druck bestimmen, mit denselben Einstellungen wie die Bambu-Datei.

  makpac_gewicht.py --einsatz modul_1.stl modul_2.stl --kleinteile adapter.stl verbinder.stl --schilder schild_vorn.3mf
  makpac_gewicht.py --einsatz modul_1.stl --vergleich      dazu dieselben Teile mit 8 % Gyroid

STL in Drucklage. Nutzt PrusaSlicer, wenn vorhanden (apt-get install prusa-slicer), sonst eine Näherung.
Die Zahlen von Bambu Studio weichen etwas ab, vor allem die Zeiten.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz



def werte(art):
    w = netz.druckwerte("schild" if art == "schilder" else art)
    return tuple(w[k] for k in ("waende", "oben", "unten", "muster", "fuellung", "schicht"))


def slicer(datei, art, dichte):
    w, o, u, muster, fuell, schicht = werte(art)
    with tempfile.TemporaryDirectory() as tmp:
        stl, gc = Path(tmp) / "teil.stl", Path(tmp) / "teil.gcode"
        netz.schreibe_stl(stl, netz.lies(datei))
        r = subprocess.run(["prusa-slicer", "-g", str(stl), "-o", str(gc), *netz.slicer_bett(), "--filament-diameter", "1.75", "--filament-density", str(dichte),
                            "--layer-height", str(schicht), "--first-layer-height", str(schicht),
                            "--extrusion-width", "0.45", "--external-perimeter-extrusion-width", "0.42", "--perimeters", str(w), "--top-solid-layers", str(o), "--bottom-solid-layers", str(u),
                            "--fill-pattern", muster, "--fill-density", f"{fuell}%", "--skirts", "0", "--perimeter-speed", "200", "--external-perimeter-speed", "150", "--infill-speed", "220",
                            "--solid-infill-speed", "200", "--top-solid-infill-speed", "150", "--travel-speed", "400", "--bridge-speed", "40", "--max-volumetric-speed", "20", "--default-acceleration", "8000",
                            "--machine-max-acceleration-x", "10000", "--machine-max-acceleration-y", "10000", "--machine-max-acceleration-extruding", "10000", "--machine-max-feedrate-x", "500",
                            "--machine-max-feedrate-y", "500", "--machine-limits-usage", "time_estimate_only", "--temperature", "220", "--bed-temperature", "55"], capture_output=True, text=True)
        if r.returncode or not gc.exists():
            raise SystemExit(f"{Path(datei).name}: Slicer bricht ab. {r.stderr[-300:]}")
        t = gc.read_text(errors="ignore")
    g = float(re.search(r"total filament used \[g\] = ([\d.]+)", t).group(1))
    z = re.search(r"estimated printing time \(normal mode\) = (.*)", t).group(1)
    std = sum(float(n) * {"d": 24, "h": 1, "m": 1 / 60, "s": 1 / 3600}[e] for n, e in re.findall(r"(\d+)([dhms])", z))
    return g, std


def naeherung(datei, art, dichte):
    """Hülle aus der Oberfläche, Füllung nach Anteil. An vier Modulen gegen den Slicer abgeglichen, auf rund 20 % genau."""
    w, o, u, muster, fuell, schicht = werte(art)
    d = netz.lies(datei)
    n = np.cross(d[:, 1] - d[:, 0], d[:, 2] - d[:, 0]) / 2
    f = np.linalg.norm(n, axis=1)
    nz = n[:, 2] / np.maximum(f, 1e-12)
    wand = f[np.abs(nz) < .7].sum() * w * .435
    oben, unten = np.abs(n[nz >= .7, 2]).sum() * o * schicht, np.abs(n[nz <= -.7, 2]).sum() * u * schicht
    v = abs(netz.volumen(d))
    huelle = min(wand + oben + unten, v)
    return (huelle + (v - huelle) * (.018 if muster == "lightning" else fuell / 100)) / 1000 * dichte, None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ("einsatz", "fest", "kleinteile", "schilder"):
        a.add_argument("--" + n, nargs="*", default=[])
    a.add_argument("--dichte", type=float, help="g/cm³ für alles, sonst je Filament aus einstellungen/filamente.json")
    a.add_argument("--vergleich", action="store_true", help="Einsatz zusätzlich mit 8 %% Gyroid rechnen")
    a.add_argument("--ohne-slicer", action="store_true")
    o = a.parse_args()
    echt = shutil.which("prusa-slicer") and not o.ohne_slicer
    rechne = slicer if echt else naeherung
    print("Mit PrusaSlicer gerechnet" if echt else "Näherung ohne Slicer, nur als Größenordnung nennen")
    summe, zeit, alt = 0., 0., 0.
    for art in ("einsatz", "fest", "kleinteile", "schilder"):
        for f in getattr(o, art):
            dichte = o.dichte or netz.dichte("einsatz" if art in ("einsatz", "fest") else "kleinteile" if art == "kleinteile" else "schild_platte")
            g, h = rechne(f, art, dichte)
            summe, zeit = summe + g, zeit + (h or 0)
            extra = ""
            if o.vergleich and art == "einsatz":
                ga, _ = rechne(f, "vergleich", dichte)
                alt += ga
                extra = f"   mit 8 % Gyroid {ga:.0f} g"
            print(f"  {Path(f).name:42s} {g:6.0f} g" + (f"  {h:5.1f} h" if h else "") + extra)
    print(f"Zusammen {summe:.0f} g" + (f", reine Druckzeit {zeit:.0f} h" if echt else "") + (f". Einsatz mit 8 % Gyroid: {alt:.0f} g" if o.vergleich else ""))


if __name__ == "__main__":
    main()
