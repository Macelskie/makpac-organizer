"""Geometrie der geschlossenen Einlage: Mulden, Griffe, Fugen, Verbinder, Hohlkehlen, Scheibenfächer.

Wird von makpac_einlage.py benutzt, kein eigenes Programm. Mulden entstehen als Höhenfeld: je Rasterpunkt die tiefste
Stelle des Teils plus Luft. Dadurch wird keine Mulde nach oben enger und jedes Teil geht senkrecht heraus.
"""
import cv2
import numpy as np

import makpac_koffer as mk
import netz

try:
    import fast_simplification
    import manifold3d as m3
    from scipy import ndimage as nd
    from shapely.geometry import LineString, Polygon
    from shapely.geometry.polygon import orient
except ImportError as e:
    raise SystemExit(f"{e}. Einmal ausführen: pip install -r requirements.txt")

Z0, BODEN, G = 3.0, 3.2, .5                       # Auflage auf den Rippen, Bodendicke, Raster der Mulden
SCHIENE_Y, SCHIENE_TIEF = 112., 30.               # hinten oben läuft die Scharnierschiene
FUGE, PASSUNG, NUTGRUND = .08, .2, 12.            # halbe Fuge, Spiel der Verbinder je Seite, Nutgrund über der Auflage
VERBINDER = np.array([(-5.4, -3.3), (0, -1.7), (5.4, -3.3), (5.4, 3.3), (0, 1.7), (-5.4, 3.3)])   # Doppelschwalbenschwanz
X_, Y_ = np.arange(-200, 200 + G, G), np.arange(-150, 150 + G, G)


def tiefste(d, x=X_, y=Y_, oben=False):
    """Je Rasterpunkt die tiefste Fläche (oben=True: die höchste)."""
    d = np.asarray(d, float) * ([1, 1, -1] if oben else [1, 1, 1])
    lo = np.full((len(y), len(x)), np.inf)
    a, b, c = d[:, 0], d[:, 1], d[:, 2]
    det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    mn, mx = d.min(1), d.max(1)
    i0, i1 = np.searchsorted(x, mn[:, 0] - 1e-6), np.searchsorted(x, mx[:, 0] + 1e-6)
    j0, j1 = np.searchsorted(y, mn[:, 1] - 1e-6), np.searchsorted(y, mx[:, 1] + 1e-6)
    for t in np.flatnonzero((np.abs(det) > 1e-9) & (i1 > i0) & (j1 > j0)):
        xx, yy = x[i0[t]:i1[t]], y[j0[t]:j1[t], None]
        l = ((b[t, 1] - c[t, 1]) * (xx - c[t, 0]) + (c[t, 0] - b[t, 0]) * (yy - c[t, 1])) / det[t]
        k = ((c[t, 1] - a[t, 1]) * (xx - c[t, 0]) + (a[t, 0] - c[t, 0]) * (yy - c[t, 1])) / det[t]
        z = np.where((l > -1e-6) & (k > -1e-6) & (l + k < 1 + 1e-6), l * a[t, 2] + k * b[t, 2] + (1 - l - k) * c[t, 2], np.inf)
        s = lo[j0[t]:j1[t], i0[t]:i1[t]]
        np.minimum(s, z, out=s)
    return -lo if oben else lo


def man(v, f):
    q = m3.Manifold(m3.Mesh(np.asarray(v, np.float32), np.asarray(f, np.uint32)))
    if q.volume() < 0:
        q = m3.Manifold(m3.Mesh(np.asarray(v, np.float32), np.asarray(f, np.uint32)[:, ::-1]))
    return q


def saeule(p, a, b):
    ringe = [np.array(orient(q).exterior.coords)[:-1] for q in (p.geoms if p.geom_type == "MultiPolygon" else [p])]
    return m3.Manifold.extrude(m3.CrossSection(ringe), b - a).translate([0, 0, a])


def umriss(maske, glatt=2.5):
    k, _ = cv2.findContours(maske.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    p = [Polygon(q[:, 0].astype(float) * G + [X_[0], Y_[0]]).buffer(0) for q in k if len(q) > 8]
    u = p[0]
    for q in p[1:]:
        u = u.union(q)
    return u.buffer(glatt).buffer(-glatt - G / 2).buffer(G).simplify(.08)


def hoehenkoerper(lo, maske, oben, ziel=40000):
    """Körper über der Fläche lo bis weit über die Oberkante, nur im Kasten um die Maske."""
    j, i = np.nonzero(maske)
    j0, j1, i0, i1 = max(j.min() - 6, 0), j.max() + 7, max(i.min() - 6, 0), i.max() + 7
    lo, x, y = lo[j0:j1, i0:i1], X_[i0:i1], Y_[j0:j1]
    xx, yy = np.meshgrid(x, y)
    ny, nx = xx.shape
    n = nx * ny
    v = np.r_[np.c_[xx.ravel(), yy.ravel(), lo.ravel()], np.c_[xx.ravel(), yy.ravel(), np.full(n, oben + 30.)]]
    q = np.arange(n).reshape(ny, nx)
    a, b, c, e = (s.ravel() for s in (q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]))
    f = [np.c_[a, c, b], np.c_[a, e, c]]
    f += [t[:, ::-1] + n for t in f]
    for s in (q[0], q[:, -1], q[-1, ::-1], q[::-1, 0]):
        a, b = s[:-1], s[1:]
        f += [np.c_[a, b, b + n], np.c_[a, b + n, a + n]]
    f = np.concatenate(f)
    if len(f) > ziel:
        v2, f2 = fast_simplification.simplify(v.astype(np.float32), f, target_count=ziel, agg=4)
        q = man(v2, f2)
        if q.volume() > 0:
            return q
    return man(v, f)


def mulde(t, d, oben):
    """(Körper zum Ausschneiden, Umrissmaske, Umriss)."""
    luft = t.get("luft", 1.6)
    lx, ly = luft if isinstance(luft, list) else (luft, luft)
    if t.get("art") == "einlage":                 # fremder Einsatz: seine Vertiefungen übernehmen, Wände weglassen
        hoch = tiefste(d, oben=True)
        voll = np.isfinite(hoch)
        lo = np.where(nd.binary_fill_holes(voll) & (np.where(voll, hoch, -1e3) < d[:, :, 2].max() - 1.5), np.where(voll, hoch, -9), np.inf)
        lo = lo + oben - d[:, :, 2].max()
        maske = np.isfinite(lo)
        form = umriss(maske, .3)
        glatt = 0
    else:
        lo = tiefste(d) - .3
        rx, ry = int(np.ceil(lx / G)), int(np.ceil(ly / G))
        yy, xx = np.ogrid[-ry:ry + 1, -rx:rx + 1]
        lo = nd.minimum_filter(lo, footprint=(xx * G / max(lx, .01)) ** 2 + (yy * G / max(ly, .01)) ** 2 <= 1.02)
        lo[lo > oben - .5] = np.inf               # was ganz über der Einlage liegt, braucht keine Mulde
        maske = np.isfinite(lo)
        form = umriss(maske)
        glatt = 1.6
    if not maske.any():
        raise SystemExit(f"{t['name']}: liegt ganz über der Einlage, unten oder drehen prüfen")
    lo = lo[tuple(nd.distance_transform_edt(~maske, return_distances=False, return_indices=True))]
    if glatt:                                     # nie höher als vorher, sonst klemmt es
        lo = np.minimum(nd.gaussian_filter(lo, glatt), lo + .3)
    lo = np.where(lo < Z0 + 1.1, -2., np.maximum(lo, Z0 + 1.1))   # ein Häutchen druckt nicht, dann lieber offen
    k = hoehenkoerper(lo, maske, oben) ^ saeule(form, -5, oben + 20)
    for n, w in enumerate((.4, .8)):              # kleine Fase an der Oberkante
        k += saeule(form.buffer(w), oben - .8 + .4 * n, oben + 20 + .01 * n)
    return k, maske, form


def bild(form):
    """Umriss als Maske im großen Raster."""
    b = np.zeros((len(Y_), len(X_)), np.uint8)
    for q in form.geoms if form.geom_type == "MultiPolygon" else [form]:
        cv2.fillPoly(b, [np.round((np.array(q.exterior.coords) - [X_[0], Y_[0]]) / G * 16).astype(np.int32)], 1, shift=4)
    return b > 0


def griffe(t, form):
    """Zwei Fingermulden an den langen Seiten, oder was im Plan steht: [[x, y, rx, ry, tiefe], ...]."""
    g = t.get("griff", True)
    if isinstance(g, list):
        return [tuple(q) + (30.,) * (5 - len(q)) for q in g]
    if not g:
        return []
    x0, y0, x1, y1 = form.bounds
    aus = []
    quer = x1 - x0 >= y1 - y0
    m = (x0 + x1) / 2 if quer else (y0 + y1) / 2
    s = form.intersection(LineString([(m, y0 - 5), (m, y1 + 5)] if quer else [(x0 - 5, m), (x1 + 5, m)])).bounds
    for r in ((s[1], s[3]) if quer else (s[0], s[2])):
        aus.append((m, r, 13., 13., 30.) if quer else (r, m, 13., 13., 30.))
    return aus


def suche_fugen(belegt, frei, bett):
    """Eine durchgehende Fuge und je Seite eine quer, möglichst weit weg von allen Mulden."""
    d = np.minimum(nd.distance_transform_edt(~belegt) * G, 9)     # ab 9 mm reicht es, dann zählt die Mitte
    ys, xs = np.nonzero(frei)
    gx, gy = (X_[xs.min()], X_[xs.max()]), (Y_[ys.min()], Y_[ys.max()])
    beste = None
    for achse in "xy":
        dd, u, v, gu, gv = (d, X_, Y_, gx, gy) if achse == "x" else (d.T, Y_, X_, gy, gx)
        ff = frei if achse == "x" else frei.T
        for c in np.arange(gu[1] - bett, gu[0] + bett + .1, 1.):
            i = np.searchsorted(u, c)
            if i <= 0 or i >= len(u):
                continue
            if achse == "y" and c > SCHIENE_Y - 6.5:              # Verbinder ließe sich unter der Schiene nicht stecken
                continue
            haupt = np.where(ff[:, i], dd[:, i], 99).min()
            if beste and haupt <= beste[0]:
                continue
            quer = []
            for s in (slice(0, i), slice(i, None)):
                w = [(np.where(ff[j, s], dd[j, s], 99).min() - .02 * abs(v[j]), v[j]) for j in range(0, len(v), 2) if v[j] - gv[0] <= bett and gv[1] - v[j] <= bett and (achse == "y" or v[j] <= SCHIENE_Y - 23)]
                quer.append(max(w) if w else (-9, 0))
            wert = min(haupt - .02 * abs(c), quer[0][0], quer[1][0])
            if beste is None or wert > beste[0]:
                beste = (wert, achse, float(c), float(quer[0][1]), float(quer[1][1]))
    return beste, gx, gy


def suche_verbinder(f, belegt, frei, gx, gy):
    """Vier Doppelschwalbenschwänze: zwei auf der langen Fuge, je einer auf den kurzen. Alle vor der Scharnierschiene."""
    _, achse, c, q0, q1 = f
    d = np.minimum(nd.distance_transform_edt(~belegt), nd.distance_transform_edt(frei)) * G
    aus = []

    # Material rund um das ganze Rechteck des Verbinders, nicht nur um seine Mitte
    luft = {q: nd.minimum_filter(d, size=(int((10.8 if q else 6.6) / G) + 1, int((6.6 if q else 10.8) / G) + 1)) for q in (False, True)}

    def punkt(kand, q):
        w = []
        for x, y in kand:
            j, i = np.searchsorted(Y_, y), np.searchsorted(X_, x)
            if y <= SCHIENE_Y - 6.5 and j < len(Y_) and i < len(X_):
                w.append((float(min(luft[q][j, i], 8)), x, y))
        return max(w) if w else (0., 0., 0.)
    lang = gy if achse == "x" else gx
    quer = gx if achse == "x" else gy
    lage = lambda u, v: (u, v) if achse == "x" else (v, u)
    dreh = achse == "y"
    fern = lambda v: min(abs(v - q0), abs(v - q1)) > 12
    stufen = np.arange(lang[0] + 8, lang[1] - 8, 1.)
    a = punkt([lage(c, v) for v in stufen if fern(v) and v < min(q0, q1)], dreh)
    b = punkt([lage(c, v) for v in stufen if fern(v) and v > max(q0, q1)], dreh)
    aus += [(*a, dreh), (*b, dreh)]
    for q, (u0, u1) in ((q0, (quer[0], c)), (q1, (c, quer[1]))):
        aus.append((*punkt([lage(u, q) for u in np.arange(u0 + (12 if u0 == c else 5), u1 - (12 if u1 == c else 5), .5)], not dreh), not dreh))
    return aus


def kehlen(feld, verbinder, belegt, oben, breite=15., tief=3.2, takt=21., ecke=6.5):
    """Senkrechte Hohlkehlen in den Seitenwänden eines Moduls. Sie versteifen die dünne Wand, von oben sieht man sie nicht."""
    u0, u1, v0, v1 = feld
    form = Polygon(mk.nutzkontur()).intersection(Polygon([(u0, v0), (u1, v0), (u1, v1), (u0, v1)]).buffer(-FUGE, join_style=2))
    ring = np.array(orient(form).exterior.coords)[:-1]
    r = (breite ** 2 / 4 + tief ** 2) / (2 * tief)
    luft = nd.distance_transform_edt(~belegt) * G
    aus = []
    for a, b in zip(ring, np.roll(ring, -1, 0)):
        lang = np.linalg.norm(b - a)
        if lang < 2 * ecke + breite:
            continue
        d = (b - a) / lang
        n = np.array([d[1], -d[0]])                                      # zeigt nach außen
        zahl = int((lang - 2 * ecke - breite) // takt) + 1
        for i in range(zahl):
            q = a + d * ((lang - (zahl - 1) * takt) / 2 + i * takt)
            nah = [luft[min(np.searchsorted(Y_, w[1]), len(Y_) - 1), min(np.searchsorted(X_, w[0]), len(X_) - 1)] for w in (q, q + d * breite / 2, q - d * breite / 2)]
            if min(nah) < tief + 3 or min([99] + [np.hypot(q[0] - x, q[1] - y) for _, x, y, _ in verbinder]) < 13.5:
                continue
            c, z1 = q + n * (r - tief), oben - 11.
            aus.append(m3.Manifold.cylinder(z1 - 2, r, r, 96).translate([*c, 2.]) + m3.Manifold.cylinder(tief + .6, r, r - tief - .6, 96).translate([*c, z1]))
    return m3.Manifold.batch_boolean(aus, m3.OpType.Add) if aus else None


def scheiben_masse(s, oben):
    """Fächer für aufrecht stehende Scheiben: runder Trog, Trennwände, Griffenster, Beschriftung."""
    (mx, my), dm, tw = s["mitte"], s.get("durchmesser", 125.), s.get("trenner", 1.26)
    faecher = [(str(a), float(b)) for a, b in s["faecher"]]
    innen = sum(b for _, b in faecher) + tw * (len(faecher) - 1)
    x, mitten, wand = mx - innen / 2, [], []
    for _, b in faecher:
        mitten.append(x + b / 2)
        x += b + tw
        wand.append(x - tw / 2)
    r, z = dm / 2 + 1.5, Z0 + 1.2
    return dict(name=s["name"], oben=oben, mx=mx, my=my, dm=dm, tw=tw, faecher=faecher, innen=innen, mitten=mitten, wand=wand[:-1], r=r, z=z,
                fz=min(r * .55 + z, oben - 12))


def inhalt_von(feld, teile):
    return [q for q in teile if feld[0] < q["form"].centroid.x < feld[1] and feld[2] < q["form"].centroid.y < feld[3]]


def quader(x0, x1, y0, y1, z0, z1):
    return m3.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def modul(feld, inhalt, verbinder, belegt, hoehe, mit_kehlen, schrift):
    """Fertiges Modul als Körper in Kofferkoordinaten. inhalt: Teile, deren Mulde in diesem Feld liegt."""
    oben = Z0 + hoehe
    x0, x1, y0, y1 = (v if abs(v) >= g else v + r * FUGE for v, g, r in zip(feld, (200, 200, 150, 150), (1, -1, 1, -1)))
    rund = lambda c, r: c.offset(-r, m3.JoinType.Round, 2., 48).offset(2 * r, m3.JoinType.Round, 2., 48).offset(-r, m3.JoinType.Round, 2., 48)
    platte = rund(m3.CrossSection([mk.nutzkontur()]), 2.) ^ rund(m3.CrossSection.square([x1 - x0, y1 - y0]).translate([x0, y0]), .6)
    k = m3.Manifold.extrude(platte, hoehe - .6).translate([0, 0, Z0])
    for n in range(3):                                                   # Fase oben in Stufen von 0,2 mm, feiner druckt es nicht
        k += m3.Manifold.extrude(platte.offset(-.2 * (n + 1), m3.JoinType.Miter), .2 * (n + 1)).translate([0, 0, oben - .6])
    profil = m3.CrossSection([VERBINDER]).offset(PASSUNG, m3.JoinType.Miter)
    for x, y, gedreht in verbinder:
        k -= m3.Manifold.extrude(profil.rotate(90 if gedreht else 0), hoehe).translate([x, y, Z0 + NUTGRUND])
    for q in inhalt:
        if q["koerper"] is not None:
            k -= q["koerper"]
            continue
        s = q["scheiben"]
        a, b = s["mx"] - s["innen"] / 2, s["mx"] + s["innen"] / 2
        k -= m3.Manifold.cylinder(s["innen"], s["r"], s["r"], 180).rotate([0, 90, 0]).translate([a, s["my"], s["z"] + s["r"]])
        if oben > s["z"] + s["r"]:
            k -= quader(a, b, s["my"] - s["r"], s["my"] + s["r"], s["z"] + s["r"], oben + 5)
        for w in s["wand"]:
            k += quader(w - s["tw"] / 2, w + s["tw"] / 2, s["my"] - s["r"] - .4, s["my"] + s["r"] + .4, Z0 + .6, oben)
        k -= quader(a, b, s["my"] - 30, s["my"] + 30, s["fz"], oben + 5)
        for (text, _), m in zip(s["faecher"], s["mitten"]):
            for zeichen in schrift.satz(text, 4.6, (m, s["my"] - s["r"] - 9)):
                for aussen, loecher in netz.gruppiere(zeichen):
                    p = Polygon(aussen, loecher)
                    k -= m3.Manifold.extrude(m3.CrossSection([np.array(q.coords)[:-1] for q in (orient(p).exterior, *orient(p).interiors)]), 5).translate([0, 0, oben - .8])
    if mit_kehlen is not None:
        k -= mit_kehlen
    return k


def dreiecke(k):
    t = k.to_mesh64() if hasattr(k, "to_mesh64") else k.to_mesh()
    return np.asarray(t.vert_properties[:, :3], float)[np.asarray(t.tri_verts)]


def ausgleichen(teile, masken, frei, soll, runden=4, weit=24):
    """Teile verschieben, bis Rand und Nachbarn überall möglichst gleich weit weg sind. Gibt die Verschiebungen zurück."""
    schub = [np.zeros(2) for _ in teile]
    for _ in range(runden):
        ruhig = True
        for i, m in enumerate(masken):
            zu = ~frei
            for j, n in enumerate(masken):
                if j != i:
                    zu = zu | n
            d = nd.distance_transform_edt(~zu) * G
            y, x = np.nonzero(m & ~nd.binary_erosion(m, iterations=1))
            y, x = y[::3], x[::3]
            hinten = teile[i]["d"].reshape(-1, 3)[:, 1].max()
            beste = None
            for dy in range(-weit, weit + 1, 2):
                if hinten + dy * G > max(SCHIENE_Y, hinten):
                    continue
                for dx in range(-weit, weit + 1, 2):
                    yy, xx = y + dy, x + dx
                    if yy.min() < 0 or xx.min() < 0 or yy.max() >= d.shape[0] or xx.max() >= d.shape[1]:
                        continue
                    w = min(d[yy, xx].min(), soll + 3) - .01 * np.hypot(dx, dy) * G
                    if beste is None or w > beste[0]:
                        beste = (w, dx, dy)
            _, dx, dy = beste
            if dx or dy:
                ruhig = False
                masken[i] = nd.shift(m.astype(np.uint8), (dy, dx), order=0) > 0
                schub[i] += [dx * G, dy * G]
                teile[i]["d"] = teile[i]["d"] + [dx * G, dy * G, 0]
        if ruhig:
            break
    return schub


