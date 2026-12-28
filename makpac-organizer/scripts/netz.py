"""Kleine Netz-Werkzeuge für den MAKPAC-Skill: 3MF/STL lesen, schneiden, extrudieren, schreiben.

Braucht nur numpy. Keine CAD-Bibliothek nötig.
"""
import difflib
import json
import os
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np

EINHEIT = {"micron": .001, "millimeter": 1., "centimeter": 10., "meter": 1000., "inch": 25.4, "foot": 304.8}


WURZEL = Path(__file__).resolve().parents[1]


SEITEN = {  # Datei in einstellungen/ -> erlaubte Felder
    "drucker": {"eingerichtet", "modell", "bett_mm", "duese_mm", "farbwechsler", "projektprofil"},
    "filamente": {"filamente", "verwendung"},
    "druckwerte": {"arten"},
    "gestaltung": {"rand_mm", "blockhoehe_max_mm", "hohlkehlen", "schild_vorn", "schild_seite", "schriften"},
    "koffer": {"gemessen_mm"},
}


def _drueber(a, b):
    return {**a, **{k: _drueber(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v for k, v in b.items()}}


def eigener_ordner():
    """Einstellungen außerhalb des Skills: $MAKPAC_EINSTELLUNGEN oder makpac_einstellungen/ im aktuellen Ordner."""
    if os.environ.get("MAKPAC_EINSTELLUNGEN"):
        p = Path(os.environ["MAKPAC_EINSTELLUNGEN"])
        if not p.is_dir():
            raise SystemExit(f"{p} aus MAKPAC_EINSTELLUNGEN ist kein Ordner.")
        return p
    p = Path("makpac_einstellungen")
    return p if p.is_dir() else None


@lru_cache(None)
def einstellungen(seite):
    """Eine Datei aus einstellungen/. Liegt außerhalb eine gleichnamige, überschreibt sie die Felder, die darin stehen."""
    aus, eigen = {}, eigener_ordner()
    for p in [WURZEL / "einstellungen" / f"{seite}.json"] + ([eigen / f"{seite}.json"] if eigen else []):
        if not p.exists() and eigen and p.parent == eigen:
            continue
        try:
            d = json.loads(p.read_text(encoding="utf8"))
        except OSError:
            raise SystemExit(f"{p} fehlt.")
        except ValueError as e:
            raise SystemExit(f"{p} ist kein gültiges JSON: {e}")
        d.pop("hinweis", None)
        for k in d.keys() - SEITEN[seite]:
            nah = difflib.get_close_matches(k, SEITEN[seite], 1)
            raise SystemExit(f"{p}: Feld \"{k}\" kenne ich nicht" + (f", gemeint ist wohl \"{nah[0]}\"" if nah else f". Möglich: {', '.join(sorted(SEITEN[seite]))}"))
        aus = _drueber(aus, d)
    if seite == "filamente":
        for zweck, name in aus["verwendung"].items():
            if name not in aus["filamente"]:
                raise SystemExit(f"filamente.json: \"{zweck}\" verweist auf \"{name}\", das unter filamente nicht steht.")
    return aus


def filament(zweck):
    """Filament für einsatz, kleinteile, schild_platte oder schild_schrift."""
    f = einstellungen("filamente")
    return f["filamente"][f["verwendung"][zweck]]


def filamentfarbe(zweck):
    return filament(zweck)["farbe"]


def dichte(zweck):
    return filament(zweck).get("dichte", 1.24)


def druckwerte(art=None):
    """Wände, Schichten und Füllung je Art. Einzige Quelle für Bambu-Projekt, Gewicht und Druckübersicht."""
    w = einstellungen("druckwerte")["arten"]
    return w[art] if art else w


def bett():
    return einstellungen("drucker")["bett_mm"]


def slicer_bett():
    """Bett und Düse als Optionen für PrusaSlicer."""
    x, y = bett()[:2]
    return ["--nozzle-diameter", f"{einstellungen('drucker')['duese_mm']:g}", "--bed-shape", f"0x0,{x}x0,{x}x{y},0x{y}", "--center", f"{x / 2:g},{y / 2:g}"]


def projektprofil():
    """Pfad zum Bambu-Projektprofil des Druckers oder None."""
    n = einstellungen("drucker").get("projektprofil")
    if not n:
        return None
    orte = [o / n for o in (eigener_ordner(), WURZEL / "assets/druck") if o]
    p = next((o for o in orte if o.is_file()), None)
    if not p:
        raise SystemExit(f"drucker.json nennt das Projektprofil {n}, es liegt aber weder in {' noch in '.join(str(o.parent) for o in orte)}.")
    return p


def starte(skript, *werte, leise=True):
    """Ein anderes Skript des Skills aufrufen. Bricht es ab, hat es den Grund schon genannt."""
    sys.stdout.flush()
    r = subprocess.run([sys.executable, "-B", str(WURZEL / "scripts" / skript), *map(str, werte)], stdout=subprocess.DEVNULL if leise else None)
    if r.returncode:
        raise SystemExit(r.returncode)


def dateiname(text):
    t = text.translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}))
    return re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_")[:40]


# ------------------------------------------------------------------ lesen
def _matrix(text):
    if not text:
        return np.eye(3), np.zeros(3)
    v = np.array([float(k) for k in text.split()])
    return v[:9].reshape(3, 3), v[9:]


def lies_3mf(pfad, name=None):
    """Alle Dreiecke (n,3,3) in mm. Löst Komponenten und externe Modellteile auf."""
    teile = lies_3mf_objekte(pfad)
    if name is not None:
        teile = [t for t in teile if name in t[0]]
    if not teile:
        raise ValueError(f"Keine Geometrie in {pfad}")
    return np.concatenate([d for _, d in teile])


def lies_3mf_objekte(pfad):
    with zipfile.ZipFile(pfad) as z:
        wurzeln = {}

        def lade(modell):
            modell = modell.lstrip("/")
            if modell not in wurzeln:
                wurzeln[modell] = ET.fromstring(z.read(modell))
            return wurzeln[modell]

        haupt = [n for n in z.namelist() if n.lower().endswith("3dmodel.model")][0]
        faktor = EINHEIT[lade(haupt).get("unit", "millimeter")]

        def attr(e, endung):
            for k, v in e.attrib.items():
                if k == endung or k.endswith("}" + endung):
                    return v

        def objekt(modell, oid):
            for o in lade(modell).iterfind(".//{*}object"):
                if o.get("id") != oid:
                    continue
                netz = o.find("{*}mesh")
                if netz is not None:
                    v = np.array([[float(q.get(a)) for a in "xyz"] for q in netz.iterfind(".//{*}vertex")])
                    f = np.array([[int(q.get(a)) for a in ("v1", "v2", "v3")] for q in netz.iterfind(".//{*}triangle")])
                    return v[f] if len(f) else np.zeros((0, 3, 3))
                alles = []
                for k in o.iterfind(".//{*}component"):
                    R, t = _matrix(k.get("transform"))
                    alles.append(objekt(attr(k, "path") or modell, k.get("objectid")) @ R + t)
                return np.concatenate(alles) if alles else np.zeros((0, 3, 3))
            raise ValueError(f"Objekt {oid} fehlt in {modell}")

        aus = []
        namen = {o.get("id"): o.get("name") or f"Objekt {o.get('id')}" for o in lade(haupt).iterfind(".//{*}object")}
        for item in lade(haupt).iterfind("./{*}build/{*}item"):
            R, t = _matrix(item.get("transform"))
            aus.append((namen[item.get("objectid")], (objekt(haupt, item.get("objectid")) @ R + t) * faktor))
        return aus


def lies_stl(pfad):
    roh = Path(pfad).read_bytes()
    n = struct.unpack("<I", roh[80:84])[0] if len(roh) >= 84 else -1
    if len(roh) == 84 + 50 * n:
        d = np.frombuffer(roh[84:], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
        return d["v"].reshape(-1, 3, 3).astype(float)
    zahlen = [z.split()[1:] for z in roh.decode("utf8", "replace").splitlines() if z.strip().startswith("vertex")]
    return np.array(zahlen, float).reshape(-1, 3, 3)


def lies(pfad):
    if not Path(pfad).is_file():
        raise SystemExit(f"{pfad} gibt es nicht.")
    if Path(pfad).suffix.lower() not in (".stl", ".3mf"):
        raise SystemExit(f"{pfad}: nur STL und 3MF. STEP vorher umwandeln, zum Beispiel in 3D Builds, FreeCAD oder Bambu Studio.")
    return lies_3mf(pfad) if str(pfad).lower().endswith(".3mf") else lies_stl(pfad)


# ------------------------------------------------------------------ schneiden
def schnitt(dreiecke, z):
    """Geschlossene Konturen (Liste von (n,2)) auf Höhe z."""
    z = z + 1.7e-5  # nie genau durch Eckpunkte
    h = dreiecke[:, :, 2] - z
    t = dreiecke[(h.min(1) < 0) & (h.max(1) > 0)]
    if not len(t):
        return []
    h = t[:, :, 2] - z
    a, b = [], []
    for i in range(3):
        j = (i + 1) % 3
        ab, auf = (h[:, i] >= 0) & (h[:, j] < 0), (h[:, i] < 0) & (h[:, j] >= 0)
        for maske, ziel in ((ab, a), (auf, b)):
            s = h[:, i] / np.where(h[:, i] == h[:, j], 1, h[:, i] - h[:, j])
            p = t[:, i, :2] + s[:, None] * (t[:, j, :2] - t[:, i, :2])
            ziel.append(np.where(maske[:, None], p, 0))
    a, b = sum(a), sum(b)
    ka = [tuple(q) for q in np.round(a, 3)]
    kb = [tuple(q) for q in np.round(b, 3)]
    ab_punkt = {}
    for i, k in enumerate(ka):
        ab_punkt.setdefault(k, []).append(i)
    offen, konturen = set(range(len(a))), []
    while offen:
        i = offen.pop()
        kette, start = [a[i]], ka[i]
        while kb[i] != start:
            folge = [k for k in ab_punkt.get(kb[i], []) if k in offen]
            if not folge:
                break
            i = folge[0]
            offen.discard(i)
            kette.append(a[i])
        if len(kette) > 2:
            konturen.append(np.array(kette))
    return konturen


def flaeche(p):
    x, y = p[:, 0], p[:, 1]
    return .5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


# ------------------------------------------------------------------ triangulieren, extrudieren
def _drin(p, poly):
    x, y = p
    a, b = poly, np.roll(poly, -1, 0)
    k = (a[:, 1] > y) != (b[:, 1] > y)
    if not k.any():
        return False
    a, b = a[k], b[k]
    return bool(np.count_nonzero(x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]) % 2)


def _bruecke(aussen, loch):
    """Loch über eine sichtbare Brücke an die Außenkontur hängen (nach Eberly)."""
    m = int(np.argmax(loch[:, 0]))
    M = loch[m]
    a, b = aussen, np.roll(aussen, -1, 0)
    bester = None
    for i in range(len(a)):
        if a[i][1] <= M[1] <= b[i][1] and a[i][1] != b[i][1]:
            x = a[i][0] + (M[1] - a[i][1]) * (b[i][0] - a[i][0]) / (b[i][1] - a[i][1])
            if x >= M[0] - 1e-9 and (bester is None or x < bester[0]):
                bester = (x, i)
    if bester is None:
        raise ValueError("Loch liegt nicht in der Außenkontur")
    x, i = bester
    P = i if a[i][0] > b[i][0] else (i + 1) % len(a)
    I = np.array([x, M[1]])
    kandidat, wert = P, None
    for j in range(len(a)):
        if j == P or np.allclose(a[j], a[P]):
            continue
        q = a[j]
        T = [M, I, a[P]]
        s = [(T[(k + 1) % 3][0] - T[k][0]) * (q[1] - T[k][1]) - (T[(k + 1) % 3][1] - T[k][1]) * (q[0] - T[k][0]) for k in range(3)]
        if min(s) >= -1e-12 or max(s) <= 1e-12:
            r = q - M
            w = (abs(r[1]) / max(r[0], 1e-12), r[0])
            if wert is None or w < wert:
                kandidat, wert = j, w
    return np.concatenate([aussen[:kandidat + 1], np.roll(loch, -m, 0), loch[m:m + 1], aussen[kandidat:]])


def dreiecke_2d(aussen, loecher=()):
    """Ohrenverfahren. Außen gegen, Löcher im Uhrzeigersinn; wird bei Bedarf gedreht."""
    aussen = np.asarray(aussen, float)
    if flaeche(aussen) < 0:
        aussen = aussen[::-1]
    for l in sorted((np.asarray(q, float) for q in loecher), key=lambda q: -q[:, 0].max()):
        aussen = _bruecke(aussen, l if flaeche(l) < 0 else l[::-1])
    P, idx, aus = aussen, list(range(len(aussen))), []
    kreuz = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    while len(idx) > 3:
        gefunden = None
        for streng in (True, False):
            for k in range(len(idx)):
                i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
                a, b, c = P[i], P[j], P[l]
                f = kreuz(a, b, c)
                if f <= (1e-10 if streng else -1e-10):
                    continue
                Q = P[idx]
                s1 = (b[0]-a[0])*(Q[:, 1]-a[1]) - (b[1]-a[1])*(Q[:, 0]-a[0])
                s2 = (c[0]-b[0])*(Q[:, 1]-b[1]) - (c[1]-b[1])*(Q[:, 0]-b[0])
                s3 = (a[0]-c[0])*(Q[:, 1]-c[1]) - (a[1]-c[1])*(Q[:, 0]-c[0])
                drin = (s1 >= -1e-12) & (s2 >= -1e-12) & (s3 >= -1e-12)
                for e in (a, b, c):
                    drin &= ~((np.abs(Q - e) < 1e-9).all(1))
                if not drin.any():
                    gefunden = k
                    break
            if gefunden is not None:
                break
        if gefunden is None:
            raise ValueError("Kontur lässt sich nicht triangulieren (Selbstüberschneidung?)")
        k = gefunden
        aus.append((P[idx[k - 1]], P[idx[k]], P[idx[(k + 1) % len(idx)]]))
        idx.pop(k)
    aus.append(tuple(P[i] for i in idx))
    return np.array(aus)


def gruppiere(konturen):
    """Konturen nach gerade/ungerade in (außen, [löcher]) sortieren."""
    k = [np.asarray(q, float) for q in konturen if abs(flaeche(np.asarray(q, float))) > 1e-4]
    tiefe = [sum(_drin(q[0], r) for j, r in enumerate(k) if j != i) for i, q in enumerate(k)]
    aus = []
    for i, q in enumerate(k):
        if tiefe[i] % 2 == 0:
            aus.append((q, [r for j, r in enumerate(k) if tiefe[j] == tiefe[i] + 1 and _drin(r[0], q)]))
    return aus


def extrudiere(konturen, z0, z1):
    """Wasserdichte Körper aus ebenen Konturen."""
    aus = []
    for aussen, loecher in gruppiere(konturen):
        t = dreiecke_2d(aussen, loecher)
        eben = lambda z: np.concatenate([t, np.full(t.shape[:2] + (1,), z)], 2)
        aus += [eben(z1), eben(z0)[:, ::-1]]
        for q, soll in [(aussen, 1)] + [(l, -1) for l in loecher]:
            q = q if np.sign(flaeche(q)) == soll else q[::-1]
            n = np.roll(q, -1, 0)
            u = lambda p, z: np.column_stack([p, np.full(len(p), z)])
            aus += [np.stack([u(q, z0), u(n, z0), u(n, z1)], 1), np.stack([u(q, z0), u(n, z1), u(q, z1)], 1)]
    return np.concatenate(aus)


# ------------------------------------------------------------------ prüfen, schreiben
def verschweisst(d, stellen=4):
    v, inv = np.unique(np.round(d.reshape(-1, 3), stellen), axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    return v, f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]


def dicht(d):
    """Jede gerichtete Kante hat genau ihre Gegenkante."""
    _, f = verschweisst(d)
    k = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    n = int(f.max()) + 1
    return bool(np.array_equal(np.sort(k[:, 0] * n + k[:, 1]), np.sort(k[:, 1] * n + k[:, 0])))


def volumen(d):
    return float(np.einsum("ij,ij->i", d[:, 0], np.cross(d[:, 1], d[:, 2])).sum() / 6)


def stl_bytes(d):
    n = np.cross(d[:, 1] - d[:, 0], d[:, 2] - d[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    r = np.zeros(len(d), dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    r["n"], r["v"] = n, d.reshape(-1, 9)
    return b"MAKPAC".ljust(80, b" ") + struct.pack("<I", len(d)) + r.tobytes()


def schreibe_stl(pfad, d):
    Path(pfad).write_bytes(stl_bytes(d))


def schreibe_3mf(pfad, objekte):
    """objekte: [(Name, [(Teilname, '#RRGGBB', Dreiecke), ...]), ...]. Ein Objekt je Schild, Teile farbig."""
    farben = []
    for _, teile in objekte:
        for _, f, _ in teile:
            if f not in farben:
                farben.append(f)
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    x = ['<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="de-DE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>',
         '<basematerials id="1">' + "".join(f'<base name="Farbe {i+1}" displaycolor="{f}FF"/>' for i, f in enumerate(farben)) + "</basematerials>"]
    cfg, oid, items = ['<?xml version="1.0" encoding="UTF-8"?>\n<config>'], 2, []
    for name, teile in objekte:
        ids = []
        for tn, f, d in teile:
            v, t = verschweisst(d)
            x.append(f'<object id="{oid}" name="{esc(tn)}" type="model" pid="1" pindex="{farben.index(f)}"><mesh><vertices>'
                     + "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v) + "</vertices><triangles>"
                     + "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t) + "</triangles></mesh></object>")
            ids.append((oid, tn, farben.index(f) + 1))
            oid += 1
        x.append(f'<object id="{oid}" name="{esc(name)}" type="model"><components>' + "".join(f'<component objectid="{i}"/>' for i, _, _ in ids) + "</components></object>")
        # Bambu Studio / OrcaSlicer lesen die Filamentnummer je Teil hier
        cfg.append(f'<object id="{oid}"><metadata key="name" value="{esc(name)}"/><metadata key="extruder" value="1"/>'
                   + "".join(f'<part id="{i}" subtype="normal_part"><metadata key="name" value="{esc(tn)}"/><metadata key="extruder" value="{e}"/></part>' for i, tn, e in ids) + "</object>")
        items.append(oid)
        oid += 1
    x.append("</resources><build>" + "".join(f'<item objectid="{i}"/>' for i in items) + "</build></model>")
    cfg.append("</config>")
    with zipfile.ZipFile(pfad, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="text/xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr("3D/3dmodel.model", "".join(x))
        z.writestr("Metadata/model_settings.config", "".join(cfg))
