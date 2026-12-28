"""Schreibt eine geplante Einlage als Entwurf für den Artefakt-Typ „3D Builds“. Wird von makpac_einlage.py benutzt."""
import base64
import re
from pathlib import Path

import numpy as np

import netz
from einlage_geometrie import BODEN, FUGE, NUTGRUND, PASSUNG, X_, Y_, dreiecke, inhalt_von


def b64(pfad, d):
    Path(pfad).write_text(base64.b64encode(netz.stl_bytes(d)).decode())


def scheiben_text(s):
    n, mx, my, dm, tw, r, z, fz, innen, wand, faecher, mitten = (s[k] for k in ("name", "mx", "my", "dm", "tw", "r", "z", "fz", "innen", "wand", "faecher", "mitten"))
    oben = s["oben"]
    # Ist der Block höher als die Scheibenmitte, muss der Trog darüber gerade nach oben offen sein, sonst gehen sie nicht hinein.
    offen = f"  sketch {n}_offen_plan on xy(oben) {{ o = rect({innen:.2f} mm, {2 * r:.2f} mm, center: [{mx:.2f} mm, {my:.2f} mm]) }}\n  {n}_offen = cut({n}_offen_plan, depth: {oben - z - r:.2f} mm)\n" if oben > z + r else ""
    return f'''
  // Fächer für Scheiben mit {dm:g} mm: sie stehen aufrecht im runden Trog, die Wände sind in der Mitte zum Greifen niedriger.
  sketch {n}_trog_plan on yz({mx + innen / 2:.2f} mm) {{ rund = circle(r: {r:.2f} mm, center: [{my:.2f} mm, {z + r:.2f} mm]) }}
  {n}_trog = cut({n}_trog_plan, depth: {innen:.2f} mm)
{offen}  sketch {n}_wand_plan on xy(z0 + 0.6 mm) {{ alle = repeat(rect({tw} mm, {2 * r + .8:.2f} mm), at: [{", ".join(f"[{w:.2f} mm, {my:.2f} mm]" for w in wand)}]) }}
  {n}_waende = extrude({n}_wand_plan, oben - z0 - 0.6 mm)
  sketch {n}_griff_plan on xz({-my + 30:.2f} mm) {{ f = rect({innen:.2f} mm, {oben - fz + 10:.2f} mm, center: [{mx:.2f} mm, {(oben + 10 + fz) / 2:.2f} mm]) }}
  {n}_griff = cut({n}_griff_plan, depth: 60 mm)
  sketch {n}_text_plan on xy(oben) {{
''' + "".join(f'    t{i} = text("{re.sub(chr(34), "", a)}", height: 4.6 mm, font: bold, at: [{m:.2f} mm, {my - r - 9:.2f} mm], align: center)\n' for i, ((a, _), m) in enumerate(zip(faecher, mitten))) + f'''  }}
  {n}_text = cut({n}_text_plan, depth: 0.8 mm)
'''


def schreibe_entwurf(ziel, e):
    """e: Ergebnis von makpac_einlage.plane()."""
    plan, g, hoehe, teile, vb, felder, frei, modulmasse = (e[k] for k in ("plan", "groesse", "hoehe", "teile", "verbinder", "felder", "frei", "modulmasse"))
    ziel, w = Path(ziel), netz.druckwerte("einsatz")
    netz.starte("makpac_vorlage.py", "--groesse", g, "--titel", plan["titel"], "--text", *plan["text"], "--symbol", plan["symbol"], "--ziel", ziel)
    farbe = netz.filamentfarbe("einsatz").lower()
    fr = ziel / "freiraum.part.txt"
    s = fr.read_text(encoding="utf8")
    zahl = lambda v: f"{v:.2f} mm"
    s = s.replace("  // Herstellermaß bis zum Deckel", f'''  param boden = {BODEN} mm "Bodendicke der Module"
  param wandhoehe = {hoehe:g} mm "Höhe der Module"
  param fuge = {FUGE:g} mm "Halbe Fuge zwischen den Modulen"
  param passung = {PASSUNG:g} mm "Spiel Verbinder je Seite"
  let oben = auflage + wandhoehe
  // Vier Verbinder über den Fugen, dort wo zwischen den Mulden viel Material steht, und vor der Scharnierschiene.
''' + "".join(f"  let k_{i + 1} = [{zahl(x)}, {zahl(y)}]\n" for i, (_, x, y, _) in enumerate(vb)) + "\n  // Herstellermaß bis zum Deckel", 1)
    fr.write_text(s, encoding="utf8")
    kontur = re.search(r"kontur = (polygon\(.*?corner: 2 mm\))", (ziel / "einsatz.part.txt").read_text(encoding="utf8")).group(1)
    (ziel / "einsatz.part.txt").unlink()
    for q in teile:
        if q["koerper"] is not None:
            b64(ziel / f"tasche_{q['t']['name']}.stl.txt", dreiecke(q["koerper"]))
    nut_an = {}
    for n, u in enumerate(felder, 1):
        drin = inhalt_von(u, teile)
        titel = " und ".join(q["t"].get("titel", q["t"]["name"].replace("_", " ").capitalize()) for q in drin) or "Füllstück"
        nuten = [(i + 1, dr) for i, (_, x, y, dr) in enumerate(vb) if u[0] - 1 < x < u[1] + 1 and u[2] - 1 < y < u[3] + 1]
        kante = lambda v, grenze, z: f"{v:.2f} mm" if abs(v) >= grenze else f"{v:.2f} mm {z} koffer.fuge"
        x0, x1, y0, y1 = kante(u[0], 200, "+"), kante(u[1], 200, "-"), kante(u[2], 150, "+"), kante(u[3], 150, "-")
        b, t = modulmasse[n - 1]
        m = frei & (X_ > u[0]) & (X_ < u[1]) & (Y_[:, None] > u[2]) & (Y_[:, None] < u[3])
        j, i = np.nonzero(m)
        mitte = (X_[i].min() + X_[i].max()) / 2, (Y_[j].min() + Y_[j].max()) / 2
        text = f'''partdown 3
part "Modul {titel}" {{
  material "PLA"
  color "{farbe}"
  made by print(walls: {w['waende']}, infill: {w['fuellung']}, layer: {w['schicht']} mm, supports: false)
  or made by print(walls: {w['waende']}, infill: {w['fuellung']}, layer: {w['schicht']} mm, supports: false), material "PETG"

  use verbinder = part("verbinder.part")
  use koffer = part("freiraum.part", groesse: {g})
  let z0 = koffer.auflage
  let oben = koffer.oben
  let kontur = formula(is: {kontur})
  let x0 = {x0}
  let x1 = {x1}
  let y0 = {y0}
  let y1 = {y1}
  let feld = formula(is: rect(x1 - x0, y1 - y0, center: [(x0 + x1) / 2, (y0 + y1) / 2], corner: 0.6 mm))
  // Massiver Block mit geschlossener Oberseite, nur die Teile selbst haben Mulden.
  sketch block_plan on xy(z0) {{ platte = kontur() & feld() }}
  block = extrude(block_plan, koffer.wandhoehe)
  weich = chamfer(edges(block.top, block.sides), 0.6 mm)
  // Schwalbenschwanznuten für die Verbinder, von oben gesteckt.
  let kb = verbinder.breite / 2
  let kk = verbinder.kopf / 2
  let kt = verbinder.taille / 2
  sketch keilnut_plan on xy(oben) {{
    profil = polygon([[-kb, -kk], [0, -kt], [kb, -kk], [kb, kk], [0, kt], [-kb, kk]])
''' + "".join(f"    n_{i} = move({'turn(' if dr else ''}offset(profil, koffer.passung){', 90 deg)' if dr else ''}, by: koffer.k_{i})\n" for i, dr in nuten) + f'''    form = {" + ".join(f"n_{i}" for i, _ in nuten)}
  }}
  keilnuten = cut(keilnut_plan, depth: koffer.wandhoehe - {NUTGRUND:g} mm)
'''
        for q in drin:
            nm = q["t"]["name"]
            if q["koerper"] is None:
                text += scheiben_text(q["scheiben"])
            else:
                text += f'  // Mulde nach der Form: {q["t"].get("titel", nm)}, {q["t"].get("herkunft", "nach dem gelieferten 3D-Modell")}.\n  mulde_{nm} = cut(import: "tasche_{nm}.stl")\n'
        if e["kehlen"][n - 1] is not None:
            b64(ziel / f"kehlen_{n}.stl.txt", dreiecke(e["kehlen"][n - 1]))
            text += f'  // Hohlkehlen in den Seitenwänden, im Koffer nicht zu sehen. why: Sie machen die dünnen Wände steif, so reicht wenig Füllung.\n  kehlen = cut(import: "kehlen_{n}.stl")\n'
        for i, dr in nuten:
            text += f"  frame nut_{i} = place(origin: [koffer.k_{i}[0], koffer.k_{i}[1], z0 + {NUTGRUND + .05:g} mm], z: [0, 0, 1], x: [{'0, 1' if dr else '1, 0'}, 0])\n"
            nut_an.setdefault(i, n)
        text += f"  frame ursprung = place(origin: [0, 0, 0], z: [0, 0, 1], x: [1, 0, 0])\n  frame print_bed = place(origin: [{mitte[0]:.1f} mm, {mitte[1]:.1f} mm, z0], z: [0, 0, -1], x: [1, 0, 0])\n}}\n"
        (ziel / f"modul_{n}.part.txt").write_text(text, encoding="utf8")
    farben = ["#157f8a", "#2b2f33", "#c9862f", "#8a4b2a", "#5b6b73"]
    gel = ""
    for i, q in enumerate(teile):
        if q["t"].get("art") == "einlage":
            continue
        nm = q["t"]["name"]
        b64(ziel / f"ref_{nm}.stl.txt", q["d"])
        (ziel / f"ref_{nm}.part.txt").write_text(f'''partdown 3
part "{q['t'].get('titel', nm.replace('_', ' ').capitalize())}" {{
  material "PC-ABS" (density: 1200 kg/m3)
  color "{q['t'].get('farbe', farben[i % len(farben)])}"
  bought
  // Inhalt des Koffers, nur zur Ansicht und für die Prüfung.
  netz = import("ref_{nm}.stl")
  frame ursprung = place(origin: [0, 0, 0], z: [0, 0, 1], x: [1, 0, 0])
}}
''', encoding="utf8")
        gel += f'  use {nm} = part("ref_{nm}.part")\n  joint {nm}_heben = prismatic(nach_oben, {nm}.ursprung, same_way: true, limit: 0..150 mm, at: 0 mm)\n'
    q = ziel / "main.asm.txt"
    s = q.read_text(encoding="utf8")
    neu = "  // Vier Module, jedes ein eigenes Druckteil.\n" + "".join(f'  use modul_{n} = part("modul_{n}.part")\n' for n in range(1, 5))
    neu += "  joint sitz_1 = fixed(world, modul_1.ursprung, same_way: true)\n" + "".join(f"  joint sitz_{n} = fixed(modul_1.ursprung, modul_{n}.ursprung, same_way: true)\n" for n in range(2, 5))
    neu += f'  use verbinder = part("verbinder.part", copies: 4, laenge: {hoehe - 14:g} mm)\n' + "".join(f"  joint steck_{i} = fixed(modul_{n}.nut_{i}, verbinder[{i - 1}].fuss, same_way: true)\n" for i, n in sorted(nut_an.items()))
    neu += "\n  // Inhalt, lässt sich einzeln anheben.\n  frame nach_oben = place(origin: [0, 0, 0], z: [0, 0, 1], x: [1, 0, 0])\n" + gel + "\n"
    s = re.sub(r"  use vorn_links = .*?(?=  // Vorhandener Koffer)", lambda _: neu, s, flags=re.S).replace("vorn_links.ursprung", "modul_1.ursprung")
    q.write_text(s, encoding="utf8")
