#!/usr/bin/env python3
"""Reiter „Druckübersicht" für einen 3D-Builds-Entwurf: Zeit, Filament und Einstellungen je Platte, mit Druck-Animation.

  makpac_druckuebersicht.py --projekt entwurf/project --einsatz modul_1.stl modul_2.stl modul_3.stl modul_4.stl \\
      --kleinteile verbinder.stl verbinder.stl verbinder.stl verbinder.stl adapter.stl --schilder vorn.3mf seite.3mf seite.3mf

Dieselben Dateien und dieselbe Reihenfolge wie bei makpac_druck.py, STL in Drucklage. Der Dateiname ohne Endung ist der Name
des Teils im Entwurf. Das Slicen läuft einmal vorab, ein bis drei Minuten. Der Reiter zeigt danach nur feste Zahlen und ist sofort da.
Braucht PrusaSlicer (apt-get install prusa-slicer).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz

ART = {n: tuple(w[k] for k in ("waende", "oben", "unten", "muster", "fuellung", "schicht", "brim")) for n, w in netz.druckwerte().items()}
FEST = ("--use-relative-e-distances --filament-diameter 1.75 --filament-density 1 --extrusion-width 0.45 "
        "--external-perimeter-extrusion-width 0.42 --skirts 0 --perimeter-speed 200 --external-perimeter-speed 150 --infill-speed 220 --solid-infill-speed 200 --top-solid-infill-speed 150 "
        "--travel-speed 400 --bridge-speed 40 --max-volumetric-speed 20 --default-acceleration 8000 --machine-max-acceleration-x 10000 --machine-max-acceleration-y 10000 "
        "--machine-max-acceleration-extruding 10000 --machine-max-feedrate-x 500 --machine-max-feedrate-y 500 --machine-limits-usage time_estimate_only --temperature 220 --bed-temperature 55").split()


def slicen(d, art, verlauf):
    w, o, u, muster, fuell, schicht, brim = ART[art]
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "p.stl", Path(tmp) / "p.gcode"
        netz.schreibe_stl(a, d)
        r = subprocess.run(["prusa-slicer", "-g", str(a), "-o", str(b), *(["--gcode-flavor", "marlin2", "--remaining-times"] if verlauf else []), *netz.slicer_bett(), *FEST, "--layer-gcode", "G92 E0",
                            "--layer-height", str(schicht), "--first-layer-height", "0.2", "--perimeters", str(w), "--top-solid-layers", str(o), "--bottom-solid-layers", str(u),
                            "--fill-pattern", muster, "--fill-density", f"{fuell}%", "--brim-width", str(brim)], capture_output=True, text=True)
        if not b.exists():
            raise SystemExit("Slicer bricht ab: " + r.stderr[-400:])
        t = b.read_text(errors="ignore")
    if not verlauf:
        z = re.search(r"estimated printing time \(normal mode\) = (.*)", t).group(1)
        std = sum(float(n) * {"d": 24, "h": 1, "m": 1 / 60, "s": 1 / 3600}[e] for n, e in re.findall(r"(\d+)([dhms])", z))
        return round(std, 3), round(float(re.search(r"filament used \[cm3\] = ([\d.]+)", t).group(1)), 2)
    z = p = summe = 0.
    punkte, je = [], {}
    for l in t.splitlines():
        if l.startswith("M73 P"):
            p = float(l.split()[1][1:])
        elif l[:2] == "G1":
            q = re.search(r"Z(-?[\d.]+)", l)
            z = float(q.group(1)) if q else z
            e = re.search(r"E(-?[\d.]+)", l)
            if e and re.search(r"[XY]", l):
                summe += float(e.group(1))
                je[round(z, 2)] = je.get(round(z, 2), 0) + float(e.group(1))
                punkte.append((p, z, summe))
    q = np.array(punkte)
    x = np.arange(5, 101, 5)
    letzte = lambda i, k: float(q[q[:, 0] <= max(i, q[0, 0]), k].max())
    return [0.] + [round(letzte(i, 1), 1) for i in x], [0.] + [round(letzte(i, 2) / summe, 3) for i in x], {k: v / summe for k, v in je.items()}


def lagen(dateien, abstand=12.):
    """Teile einer Platte nebeneinander, mittig um 0."""
    aus, x = [], 0.
    for f in dateien:
        t = netz.lies(f)
        p = t.reshape(-1, 3)
        t = t - [p[:, 0].min(), (p[:, 1].min() + p[:, 1].max()) / 2, p[:, 2].min()] + [x, 0, 0]
        x = t[:, :, 0].max() + abstand
        aus.append(t)
    d = np.concatenate(aus)
    return d - [d[:, :, 0].max() / 2, 0, 0]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--projekt", required=True)
    for n in ("einsatz", "fest", "kleinteile", "schilder"):
        a.add_argument("--" + n, nargs="*", default=[])
    a.add_argument("--druckhoehe", nargs="*", default=[], metavar="TEIL=FORMEL", help='Druckrichtung liegender Teile im Koffer, z. B. "adapter=-21 mm - x"')
    a.add_argument("--dichte", type=float, default=netz.dichte("einsatz"), help="g/cm³, sonst aus einstellungen/filamente.json")
    a.add_argument("--preis", type=float, default=20., help="Startwert für Euro je kg, im Reiter verstellbar")
    a.add_argument("--vergleich", action="store_true", help="Ersparnis gegenüber 8 %% Gyroid mitrechnen, dauert doppelt so lang")
    o = a.parse_args()
    if not shutil.which("prusa-slicer"):
        raise SystemExit("PrusaSlicer fehlt: apt-get install prusa-slicer. Ohne ihn keine Druckübersicht bauen, geschätzte Zeiten sind zu ungenau.")
    projekt = Path(o.projekt)
    main_asm = (projekt / "main.asm.txt").read_text(encoding="utf8")
    namen_da = set(re.findall(r"^\s*use (\w+) =", main_asm, re.M))
    richtung = dict(q.split("=", 1) for q in o.druckhoehe)
    fil = netz.einstellungen("filamente")["verwendung"]
    platten = []
    unbekannt = []

    def name(f):
        n = re.sub(r"_?\d+$", "", Path(f).stem) if Path(f).stem not in namen_da else Path(f).stem
        if n not in namen_da:
            unbekannt.append(Path(f).name)
        return n
    for art, liste in (("einsatz", o.einsatz), ("fest", o.fest)):
        for f in liste:
            n = name(f)
            teil = projekt / f"{n}.part.txt"
            titel = re.search(r'part "(?:Modul )?([^"]+)"', teil.read_text(encoding="utf8")).group(1) if teil.exists() else n
            platten.append(dict(titel=titel, art=art, dateien=[f], teile=[(n, fil["einsatz"], "z - 3 mm")]))
    if o.kleinteile:
        t = {name(f): None for f in o.kleinteile}
        platten.append(dict(titel="Kleinteile", art="kleinteile", dateien=o.kleinteile, note="Mit 5 mm Brim.",
                            teile=[(n, fil["kleinteile"], "z - 15.05 mm" if n == "verbinder" else richtung.get(n)) for n in t]))
    if o.schilder:
        ort = [("schild_vorn", "vorn", "-144.5 mm - y"), ("schild_rechts", "rechts", "x - 194.5 mm"), ("schild_links", "links", "-194.5 mm - x")]
        h = np.ptp(netz.lies(o.schilder[0]).reshape(-1, 3)[:, 1])
        je = max(1, int(netz.bett()[1] // (h + 6)))
        for i in range(0, len(o.schilder), je):
            s = ort[i:i + je]
            platten.append(dict(titel="Schild " + ", ".join(q[1] for q in s), art="schild", dateien=o.schilder[i:i + je], note="Schrift ab 2 mm Höhe.",
                                teile=[(f"{n}.{k}", fil[z], w) for n, _, w in s for k, z in (("platte", "schild_platte"), ("motiv", "schild_schrift"))]))
    if unbekannt:
        raise SystemExit(f"Diese Dateien heißen nicht wie ein Teil im Entwurf: {', '.join(unbekannt)}. Teile dort: {', '.join(sorted(namen_da))}")

    def rechne(p):
        if p["art"] == "schild":                          # zwei Schilder übereinander, sonst passen sie nicht aufs Bett
            d = [lagen([f]) for f in p["dateien"]]
            hh = np.ptp(d[0].reshape(-1, 3)[:, 1]) + 6
            d = np.concatenate([q + [0, i * hh, 0] for i, q in enumerate(d)])
        else:
            d = lagen(p["dateien"])
        p["std"], p["cm3"] = slicen(d, p["art"], False)
        p["hoehe"], p["anteil"], je_z = slicen(d, p["art"], True)
        farben = list(dict.fromkeys(q[1] for q in p["teile"]))
        unten = sum(v for k, v in je_z.items() if k <= 2.001) if p["art"] == "schild" else 1.
        p["farben"] = dict(zip(farben, [round(p["cm3"] * unten, 2), round(p["cm3"] * (1 - unten), 2)] if len(farben) == 2 else [p["cm3"]]))
        if o.vergleich and p["art"] == "einsatz":
            p["vergleich"] = slicen(d, "vergleich", False)[1]
        print(f"{p['titel']}: {p['cm3'] * o.dichte:.0f} g, {p['std']:.1f} h", flush=True)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(rechne, platten))

    komma = lambda v: f"{v:g}".replace(".", ",")
    uhr = lambda v: f"{int(v * 60 + .5) // 60}:{int(v * 60 + .5) % 60:02d} h"
    let, s = {}, 0.
    kurz = {f: f"c{i}" for i, f in enumerate(dict.fromkeys(q[1] for p in platten for q in p["teile"]))}
    for i, p in enumerate(platten, 1):
        let[f"f{i}"] = f"min(max((zeit - {s:.3f} h) / {p['std']:.3f} h, 0), 1)"
        s += p["std"]
        for c, v in p["farben"].items():
            let[f"g{i}{kurz[c]}"] = f"{v} cm3 * dichte"
        let[f"g{i}"] = " + ".join(f"g{i}{kurz[c]}" for c in p["farben"])
    let["alles"] = " + ".join(f"g{i}" for i in range(1, len(platten) + 1))
    let["fertig"] = " + ".join(f"g{i} * anteil({i}, f{i})" for i in range(1, len(platten) + 1))
    for c, k in kurz.items():
        let["summe_" + k] = " + ".join(f"g{i}{k}" for i, p in enumerate(platten, 1) if c in p["farben"])
    maps = [{"name": "Noch nicht gedruckt", "parts": [n], "range": [0, 1], "colors": ["#cdd5d6"], "value": f"if(max({w} >= hoch({i}, f{i}) + 0.01 mm, f{i} <= 0), 1)"}
            for i, p in enumerate(platten, 1) for n, _, w in p["teile"] if w]
    zeilen = [{"name": "Druckzeit", "slider": "zeit", "range": [0, f"{s:.3f} h"], "start": 0, "step": "0.05 h", "shownAs": "time (h)", "play": True}]
    for c, k in kurz.items():
        q = netz.einstellungen("filamente")["filamente"][c]
        zeilen.append({"name": q["name"], "parts": list(dict.fromkeys(n for p in platten for n, f, _ in p["teile"] if f == c)), "color": q["farbe"].lower(), "value": "{summe_%s as mass}" % k})
    for i, p in enumerate(platten, 1):
        w, ob, un, muster, fuell, schicht, _ = ART[p["art"]]
        note = f"{w} Wände, {fuell} % {muster.capitalize()}, {ob} Schichten oben, {un} unten, Schicht {komma(schicht)} mm." + (" " + p["note"] if p.get("note") else "")
        if p.get("vergleich"):
            note += " Mit 8 % Gyroid wären es {" + str(p["vergleich"]) + " cm3 * dichte as mass}."
        zeilen.append({"name": f"{i} {p['titel']}", "parts": [q[0] for q in p["teile"]], "value": "{g%d as mass}, %s" % (i, uhr(p["std"])), "bar": f"f{i}", "note": note, "zoom": True})
    if any(p.get("vergleich") for p in platten):
        let["vergleich"] = " + ".join(f"{p.get('vergleich', p['cm3'])} cm3 * dichte" for p in platten)
        zeilen.append({"name": "Gespart", "value": "{vergleich - alles as mass}", "note": "Gegenüber 8 % Gyroid in den Einlage-Teilen."})
    d = netz.einstellungen("drucker")
    zeilen += [{"name": "Drucker", "value": f"{d['modell']}, {komma(d['duese_mm'])} mm", "note": ("Mit Farbwechsler, " if d.get("farbwechsler") else "") + "PEI-Platte, ohne Stützen."},
               {"name": "Dichte", "slider": "dichte", "range": ["1.2 g/cm3", "1.4 g/cm3"], "start": f"{o.dichte:g} g/cm3", "step": "0.01 g/cm3", "shownAs": "density (g/cm3)", "note": "PLA Matte hat etwa 1,32, normales PLA 1,24."},
               {"name": "Preis je kg", "slider": "preis", "range": [10, 40], "start": o.preis, "step": 1, "note": "In Euro, Startwert ist angenommen. Zieh ihn auf deinen Preis."},
               {"name": "Filamentkosten", "value": "{alles / 1 kg * preis:2} €"}]
    gedruckt = {q[0].split(".")[0] for p in platten for q in p["teile"]}
    tab = {"title": "Druckübersicht", "about": "Zeit, Filament und Einstellungen je Platte", "show": "model", "format": "4.160", "headline": "{alles as mass}, " + f"{s:.0f} h Druckzeit",
           "note": "Mit PrusaSlicer gerechnet, ohne Aufheizen und Farbwechsel. Bambu Studio weicht etwas ab.", "look": [-.8, -1.3, 1.1], "hide": sorted(namen_da - gedruckt), "let": let, "rows": zeilen, "maps": maps,
           "charts": [{"name": "Filament über die Zeit", "shownAs": "mass", "x": "zeit", "label": "Druckzeit", "lines": [{"name": "Verbraucht", "y": "fertig"}, {"name": "Gesamt", "y": "alles", "dashed": True}]}]}
    (projekt / "druckuebersicht.tab.txt").write_text(json.dumps(tab, ensure_ascii=False, indent=1), encoding="utf8")
    n, x = list(range(1, len(platten) + 1)), [round(k * .05, 2) for k in range(21)]
    tabellen = projekt.parent / "tabellen.json"
    tabellen.write_text(json.dumps({"hoch": {"axes": [n, x], "values": [p["hoehe"] for p in platten], "units": [None, None, "length (mm)"]},
                                    "anteil": {"axes": [n, x], "values": [p["anteil"] for p in platten], "units": [None, None, None]}}))
    print(f"\nZusammen {sum(p['cm3'] for p in platten) * o.dichte:.0f} g, {s:.0f} h reine Druckzeit")
    print("Jetzt mit dem 3D-Builds-Befehl packen, beide Dateien druckuebersicht.* speichern:")
    print(f"  $cad {projekt} --tables {tabellen} --tab druckuebersicht " + " ".join(f"--uses {t}" for t in sorted(gedruckt)))


if __name__ == "__main__":
    main()
