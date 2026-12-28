#!/usr/bin/env python3
"""Fertigen Startentwurf für 3D Builds anlegen: Koffer, Einsatz, drei Schilder, Ansichten.

  makpac_vorlage.py --groesse 3 --titel "Akkuschrauber" --text "Akku-" "schrauber" --symbol akkuschrauber --ziel ordner/project

Danach in einsatz.part die Fächer festlegen (laengs_y, quer_x und eigene Aufnahmen).
"""
import argparse
import json
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import makpac_koffer as mk
import netz

WURZEL = Path(__file__).resolve().parents[1]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--groesse", type=int, choices=mk.GROESSEN, required=True)
    a.add_argument("--titel", required=True)
    a.add_argument("--text", nargs="+", required=True, help="Zeilen für das Schild vorn")
    a.add_argument("--symbol", required=True, help="Symbol für die Seitenschilder")
    a.add_argument("--ziel", required=True, help="leerer project-Ordner des Entwurfs")
    o = a.parse_args()
    if Path(o.ziel).exists() and any(Path(o.ziel).glob("*.asm.txt")):
        raise SystemExit("Im Zielordner liegt schon ein Entwurf.")
    with tempfile.TemporaryDirectory() as tmp:             # erst fertig bauen, dann kopieren. Bricht etwas ab, bleibt nichts Halbes liegen
        lege_an(Path(tmp) / "project", o)
        shutil.copytree(Path(tmp) / "project", o.ziel, dirs_exist_ok=True)
    print("Entwurf angelegt:", o.ziel, "-", len(list(Path(o.ziel).iterdir())), "Dateien. Als Nächstes die Fächer in einsatz.part festlegen, dann bauen.")


def lege_an(ziel, o):
    g = o.groesse
    ziel.mkdir()
    farben = {"@EINSATZ@": netz.filamentfarbe("einsatz"), "@SCHRIFT@": netz.filamentfarbe("schild_schrift"),
              "#d97757": netz.filamentfarbe("kleinteile"), "#1e1e1e": netz.filamentfarbe("schild_platte")}
    for f in sorted((WURZEL / "assets/3d_builds/basis").glob("*.txt")):
        t = f.read_text(encoding="utf8")
        for alt, neu in farben.items():
            t = t.replace(alt, neu.lower())
        t = t.replace("param groesse: count = 2 in", f"param groesse: count = {g} in")
        t = t.replace('assembly "MAKPAC-Einsatz"', f'assembly "{o.titel}"') if f.name == "main.asm.txt" else t
        (ziel / f.name).write_text(t, encoding="utf8")
    for n, q in (("unterteil", g), ("deckel", 2), ("griff", 2), ("verschluesse", 2), ("fuesse", 2)):
        shutil.copy(WURZEL / f"assets/3d_builds/koffer/ref_{n}_g{q}.stl.txt", ziel / f"ref_{n}.stl.txt")
    with tempfile.TemporaryDirectory() as tmp:
        netz.starte("makpac_schild.py", "--groesse", g, "--text", *o.text, "--symbol", o.symbol, "--aus", tmp)
        for s in ("vorn", "seite"):
            shutil.copy(next(Path(tmp).glob(f"*_{s}_*_motiv.svg")), ziel / f"schild_{s}.svg.txt")
    d = netz.einstellungen("drucker")
    (ziel / "printer.txt").write_text(json.dumps({"name": d["modell"], "bed": [f"{m} mm" for m in d["bett_mm"]]}))
    (ziel / "plates.txt").write_text('{"byColor": true}\n')
    h = mk.GROESSEN[g]
    schnitt = round((h["innen"][2] + 3.6) / (h["rand"] + 20.7 + 3.6), 3)
    (ziel / "saved-views.json").write_text(json.dumps({"views": [
        {"name": "MAKPAC zu", "look": "home"},
        {"name": "Offen von oben", "look": "top", "section": {"axis": "z", "at": schnitt}},
        {"name": "Schnitt", "look": "right", "section": {"axis": "x", "at": .45}}]}, ensure_ascii=False))
    (ziel / "design.json").write_text(json.dumps({"v": 1, "createdOnFiles": {"v": 1, "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
        "title": f"MAKPAC {g} {o.titel}", "units": "metric", "up": "z", "couldInjure": True, "risks": [],
        "suggest": [{"title": "Try it", "about": "Koffer packen und Deckel schließen"}, {"title": "Build it", "about": "Drucken, verbinden, einlegen"}]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
