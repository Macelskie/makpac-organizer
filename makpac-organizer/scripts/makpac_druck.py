#!/usr/bin/env python3
"""Bambu-Studio-Projekt mit Druckerprofil, Filamenten, Platten und Einstellungen je Teil. Alles aus einstellungen/.

  makpac_druck.py --einsatz vl.stl vr.stl hl.stl hr.stl --kleinteile keil.stl \\
      --schilder vorn.3mf seite.3mf seite.3mf --aus MAKPAC_3_Akkuschrauber.3mf

Einsatzteile bekommen je eine Platte, Kleinteile teilen sich eine, Schilder kommen zweifarbig auf
eigene Platten. STL müssen mit der Druckseite nach unten liegen. Es wird nicht gesliced.
"""
import argparse
import json
import math
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz
from makpac_ansichten import zeichne


def objektwerte(art):
    """Was je Objekt vom Projekt abweicht. Lightning stützt nur, was oben aufliegt, siehe references/filament.md"""
    w = netz.druckwerte(art)
    return {"layer_height": f"{w['schicht']:g}", "wall_loops": str(w["waende"]), "top_shell_layers": str(w["oben"]), "top_shell_thickness": "0.8", "bottom_shell_layers": str(w["unten"]),
            "sparse_infill_pattern": w["muster"], "sparse_infill_density": f"{w['fuellung']}%", **({"brim_type": "outer_only", "brim_width": f"{w['brim']}"} if w["brim"] else {"brim_type": "no_brim"})}


CORE = 'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"'
esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")


def profil(filamente, platten):
    """Projektprofil des Druckers auf die eigenen Filamente erweitern."""
    q = json.loads(netz.projektprofil().read_text(encoding="utf8"))
    p, n = q["profil"], len(filamente)
    je = len(p.get("filament_self_index", [1]))                  # Düsenvarianten je Filament
    for k in q["je_filament"] + q["je_variante"]:
        p[k] = p[k] * n
    p["filament_colour"] = [f["farbe"] for f in filamente]
    if "filament_multi_colour" in p:
        p["filament_multi_colour"] = [f["farbe"] for f in filamente]
    p["filament_settings_id"] = [f["profil"] for f in filamente]
    p["filament_self_index"] = [str(i + 1) for i in range(n) for _ in range(je)]
    hell = [sum(int(f["farbe"][i:i + 2], 16) * w for i, w in ((1, .3), (3, .59), (5, .11))) for f in filamente]
    # Von Dunkel nach Hell muss mehr gespült werden als umgekehrt
    p["flush_volumes_matrix"] = [str(0 if i == j else int(round(200 + 450 * max(0, hell[j] - hell[i]) / 255))) for i in range(n) for j in range(n)]
    p["flush_volumes_vector"] = ["140"] * (2 * n)
    p["inherits_group"] = [""] * (n + 2)
    p["different_settings_to_system"] = p["different_settings_to_system"][:1] + [""] * (n + 1)
    p["wipe_tower_x"], p["wipe_tower_y"] = [str(int(netz.bett()[0] - 56))] * platten, [str(int(netz.bett()[1] - 66))] * platten
    return p


def lies_schild(pfad):
    """Platte und Schrift aus der 3MF des Schildgenerators."""
    d = netz.lies(pfad)
    z = np.unique(d[:, :, 2].round(3))
    if len(z) != 4:
        raise SystemExit(f"{pfad} ist kein Schild aus dem Schildgenerator")
    s = np.isin(d[:, :, 2].round(3), z[[1, 3]]).all(1)
    return d[~s], d[s]


def mitte(d):
    q = d.reshape(-1, 3)
    return np.array([*(q.min(0) + q.max(0))[:2] / 2, q[:, 2].min()])


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--einsatz", nargs="*", default=[])
    a.add_argument("--fest", nargs="*", default=[], help="Module mit großer freier Fläche, dichter gefüllt")
    a.add_argument("--kleinteile", nargs="*", default=[])
    a.add_argument("--schilder", nargs="*", default=[], help="3MF aus dem Schildgenerator, Seitenschild zweimal angeben")
    a.add_argument("--aus", required=True)
    o = a.parse_args()
    k, bett = netz.einstellungen("filamente"), netz.bett()
    if not netz.projektprofil():
        raise SystemExit("Für diesen Drucker ist kein Projektprofil hinterlegt. Bambu-Drucker: makpac_drucker.py --aus-3mf projekt.3mf. Sonst die STL slicen, Werte in einstellungen/druckwerte.json.")
    zwecke = ["einsatz", "kleinteile", "schild_platte", "schild_schrift"]
    namen = list(dict.fromkeys(k["verwendung"][z] for z in zwecke))
    slot = {z: namen.index(k["verwendung"][z]) + 1 for z in zwecke}

    platten = []  # (Name, [(Objektname, Art, [(Teilname, Filament, Netz)], (x, y))])
    passt = lambda b, h, was: b <= bett[0] - 2 and h <= bett[1] - 2 or sys.exit(f"{was}: {b:.0f} x {h:.0f} mm passt nicht aufs Bett")
    for f, art in [(f, "einsatz") for f in o.einsatz] + [(f, "fest") for f in o.fest]:
        d = netz.lies(f)
        d = d - mitte(d)
        b, h = np.ptp(d.reshape(-1, 3), 0)[:2]
        passt(b, h, f)
        platten.append((Path(f).stem, [(Path(f).stem, art, [(Path(f).stem, slot["einsatz"], d)], (bett[0] / 2, bett[1] / 2))]))
    if o.kleinteile:
        teile, x, y, zeile = [], 30., 40., 0.
        for f in o.kleinteile:
            d = netz.lies(f)
            d = d - mitte(d)
            b, h = np.ptp(d.reshape(-1, 3), 0)[:2]
            if x + b > bett[0] - 12:
                x, y, zeile = 30., y + zeile + 14, 0.
            if y + h > bett[1] - 12:
                raise SystemExit("Die Kleinteile passen nicht auf eine Platte, bitte aufteilen.")
            teile.append((Path(f).stem, "kleinteile", [(Path(f).stem, slot["kleinteile"], d)], (x + b / 2, y + h / 2)))
            x, zeile = x + b + 14, max(zeile, h)
        platten.append(("Kleinteile", teile))
    y, offen = None, None
    for i, f in enumerate(o.schilder):
        platte, schrift = lies_schild(f)
        m = mitte(platte)
        platte, schrift = platte - m, schrift - m
        b, h = np.ptp(platte.reshape(-1, 3), 0)[:2]
        passt(b, h, f)
        if offen is None or y + 6 + h > bett[1] - 3:
            y = max(30., (bett[1] - h) / 2 if h > 120 else 30.) if h < 220 else (bett[1] - h) / 2
            offen = [f"Schilder {sum(p[0].startswith('Schilder') for p in platten) + 1}", []]
            platten.append(offen)
        else:
            y += 6
        # Links bleibt Platz für die Sperrecke vorn, rechts für den Reinigungsturm
        offen[1].append((Path(f).stem, "schild", [("Platte", slot["schild_platte"], platte), ("Motiv", slot["schild_schrift"], schrift)], (22 + b / 2, y + h / 2)))
        y += h
    if not platten:
        a.error("Nichts zu drucken angegeben")

    spalten = math.ceil(math.sqrt(len(platten)))
    filamente = [k["filamente"][n] for n in namen]
    res, bau, cfg, pl, rel, dateien, oid, kennung = [], [], [], [], [], {}, 1, 100
    for pi, (pname, objekte) in enumerate(platten):
        ox, oy = pi % spalten * bett[0] * 1.2, -(pi // spalten) * bett[1] * 1.2
        inst = []
        for oname, art, teile, (px, py) in objekte:
            x, tcfg, ids, flaechen = [], [], [], 0
            for tname, fil, d in teile:
                v, t = netz.verschweisst(d)
                x.append(f'<object id="{oid}" type="model"><mesh><vertices>' + "".join(f'<vertex x="{p[0]:.4f}" y="{p[1]:.4f}" z="{p[2]:.4f}"/>' for p in v)
                         + "</vertices><triangles>" + "".join(f'<triangle v1="{q[0]}" v2="{q[1]}" v3="{q[2]}"/>' for q in t) + "</triangles></mesh></object>")
                tcfg.append(f'<part id="{oid}" subtype="normal_part"><metadata key="name" value="{esc(tname)}"/><metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/><metadata key="extruder" value="{fil}"/>'
                            f'<mesh_stat face_count="{len(t)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/></part>')
                ids.append(oid)
                flaechen += len(t)
                oid += 1
            pfad = f"3D/Objects/object_{len(rel) + 1}.model"
            rel.append(pfad)
            dateien[pfad] = f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {CORE}><metadata name="BambuStudio:3mfVersion">1</metadata><resources>{"".join(x)}</resources><build/></model>'
            u = f"{oid:08x}"
            res.append(f'<object id="{oid}" p:UUID="{u}-61cb-4c03-9d28-80fed5dfa1dc" type="model"><components>'
                       + "".join(f'<component p:path="/{pfad}" objectid="{i}" p:UUID="{i:08x}-b206-40ff-9872-83e8017abed1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' for i in ids) + "</components></object>")
            bau.append(f'<item objectid="{oid}" p:UUID="{u}-b1ec-4553-aec9-835e5b724bb4" transform="1 0 0 0 1 0 0 0 1 {px + ox:.4f} {py + oy:.4f} 0" printable="1"/>')
            cfg.append(f'<object id="{oid}"><metadata key="name" value="{esc(oname)}"/><metadata key="extruder" value="{teile[0][1]}"/>'
                       + "".join(f'<metadata key="{a}" value="{b}"/>' for a, b in objektwerte(art).items()) + f'<metadata face_count="{flaechen}"/>' + "".join(tcfg) + "</object>")
            kennung += 1
            inst.append(f'<model_instance><metadata key="object_id" value="{oid}"/><metadata key="instance_id" value="0"/><metadata key="identify_id" value="{kennung}"/></model_instance>')
            oid += 1
        n = pi + 1
        bild = zeichne([(d + [px, py, 0], filamente[f - 1]["farbe"]) for _, _, teile, (px, py) in objekte for _, f, d in teile], (0, -.6, 1), (0, 1, 0), 512, 512)
        dateien[f"Metadata/plate_{n}.png"] = cv2.imencode(".png", bild)[1].tobytes()
        dateien[f"Metadata/plate_{n}_small.png"] = cv2.imencode(".png", cv2.resize(bild, (128, 128), interpolation=cv2.INTER_AREA))[1].tobytes()
        pl.append(f'<plate><metadata key="plater_id" value="{n}"/><metadata key="plater_name" value="{esc(f"{n:02d} {pname}")}"/><metadata key="locked" value="false"/><metadata key="bed_type" value="Textured PEI Plate"/>'
                  f'<metadata key="filament_map_mode" value="Auto For Flush"/><metadata key="gcode_file" value=""/><metadata key="thumbnail_file" value="Metadata/plate_{n}.png"/>' + "".join(inst) + "</plate>")
        print(f"Platte {n}: {pname} -", ", ".join(f"{q[0]} ({' + '.join(dict.fromkeys(filamente[t[1] - 1]['name'] for t in q[2]))})" for q in objekte))
    kopf = '<?xml version="1.0" encoding="UTF-8"?>\n'
    R = "http://schemas.openxmlformats.org/package/2006/relationships"
    M = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
    dateien["3D/3dmodel.model"] = (kopf + f'<model unit="millimeter" xml:lang="en-US" {CORE}><metadata name="Application">BambuStudio-02.09.02.65</metadata><metadata name="BambuStudio:3mfVersion">1</metadata>'
                                   f'<metadata name="Title">{esc(Path(o.aus).stem)}</metadata><resources>{"".join(res)}</resources><build>{"".join(bau)}</build></model>')
    dateien["3D/_rels/3dmodel.model.rels"] = kopf + f'<Relationships xmlns="{R}">' + "".join(f'<Relationship Target="/{q}" Id="rel-{i + 1}" Type="{M}"/>' for i, q in enumerate(rel)) + "</Relationships>"
    dateien["_rels/.rels"] = (kopf + f'<Relationships xmlns="{R}"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="{M}"/><Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="{R}/metadata/thumbnail"/>'
                              '<Relationship Target="/Metadata/plate_1.png" Id="rel-4" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-middle"/><Relationship Target="/Metadata/plate_1_small.png" Id="rel-5" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-small"/></Relationships>')
    dateien["[Content_Types].xml"] = kopf + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="png" ContentType="image/png"/><Default Extension="gcode" ContentType="text/x.gcode"/></Types>'
    dateien["Metadata/model_settings.config"] = kopf + "<config>" + "".join(cfg) + "".join(pl) + "<assemble></assemble></config>"
    dateien["Metadata/project_settings.config"] = json.dumps(profil(filamente, len(platten)), ensure_ascii=False, indent=4)
    dateien["Metadata/slice_info.config"] = kopf + '<config><header><header_item key="X-BBL-Client-Type" value="slicer"/><header_item key="X-BBL-Client-Version" value="02.09.02.65"/></header></config>'
    with zipfile.ZipFile(o.aus, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(dateien, key=lambda q: q != "[Content_Types].xml"):
            z.writestr(n, dateien[n])
    print("geschrieben:", o.aus)
    print("Menge vorher prüfen: scripts/makpac_gewicht.py --einsatz ... --kleinteile ... --schilder ...")


if __name__ == "__main__":
    main()
