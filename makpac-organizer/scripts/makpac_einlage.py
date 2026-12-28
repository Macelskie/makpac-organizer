#!/usr/bin/env python3
"""Geschlossene Einlage mit Formmulden aus einem Plan bauen.

  makpac_einlage.py plan.json --nur-planen                Abstände, Fugen und Deckel prüfen, Bild plan.png
  makpac_einlage.py plan.json --ausgleichen --nur-planen  Teile gleichmäßig verteilen, schreibt plan_ausgeglichen.json
  makpac_einlage.py plan.json --aus ordner                alles zum Drucken: STL, Schilder, Bambu-Projekt, Ansichten
  makpac_einlage.py plan.json --ziel entwurf/project      Entwurf für den Artefakt-Typ „3D Builds“

Jedes Teil liegt in einer Mulde nach seiner Form, der Rest ist oben geschlossen. Fugen und Verbinder sucht das Skript
selbst: zwischen den Mulden durch, jedes Modul passt aufs Druckbett. Aufbau des Plans: references/einlage.md
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import einlage_geometrie as geo
import makpac_koffer as mk
import netz
from einlage_geometrie import BODEN, G, NUTGRUND, SCHIENE_Y, VERBINDER, X_, Y_, Z0, m3, nd
from makpac_offene_aufnahme import drehmatrix

PLAN = {"groesse", "titel", "text", "symbol", "rand", "kehlen", "blockhoehe", "fugen", "teile"}
TEIL = {"name", "titel", "art", "modell", "skala", "drehen", "mitte", "unten", "luft", "griff", "herkunft", "farbe", "drucken", "durchmesser", "trenner", "faecher"}


# ------------------------------------------------------------------ Plan lesen und prüfen
def lies_plan(pfad):
    """Plan laden. Sammelt alle Fehler und nennt sie auf einmal, statt später mitten im Bau abzubrechen."""
    try:
        plan = json.loads(Path(pfad).read_text(encoding="utf8"))
    except OSError:
        raise SystemExit(f"{pfad} gibt es nicht oder ist nicht lesbar.")
    except ValueError as e:
        raise SystemExit(f"{pfad} ist kein gültiges JSON: {e}")
    if not isinstance(plan, dict):
        raise SystemExit(f"{pfad}: Der Plan ist ein Objekt {{...}}, siehe assets/beispiele/")
    fehler = []

    def fremd(d, erlaubt, wo):
        for k in d.keys() - erlaubt:
            nah = difflib.get_close_matches(k, erlaubt, 1)
            fehler.append(f"{wo}: Feld \"{k}\" kenne ich nicht" + (f", gemeint ist wohl \"{nah[0]}\"" if nah else ""))

    zahl = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    paar = lambda v, n=2: isinstance(v, list) and len(v) == n and all(map(zahl, v))
    fremd(plan, PLAN, "Plan")
    fehler += [f"Plan: \"{k}\" fehlt" for k in ("groesse", "titel", "text", "symbol", "teile") if k not in plan]
    if plan.get("groesse", 1) not in mk.GROESSEN:
        fehler.append("Plan: \"groesse\" muss 1, 2, 3 oder 4 sein")
    if not isinstance(plan.get("text", []), list):
        fehler.append("Plan: \"text\" ist eine Liste von Zeilen, zum Beispiel [\"Stichsäge\"]")
    if "symbol" in plan and not (netz.WURZEL / f"assets/symbole/{plan['symbol']}.json").exists() and not Path(str(plan["symbol"])).is_file():
        fehler.append(f"Plan: Symbol \"{plan['symbol']}\" fehlt. Vorhanden: {', '.join(sorted(p.stem for p in (netz.WURZEL / 'assets/symbole').glob('*.json')))}. Neues mit makpac_symbol.py zeichnen")
    f = plan.get("fugen")
    if f and not (isinstance(f, dict) and f.get("achse") in ("x", "y") and all(zahl(f.get(k)) for k in ("haupt", "a", "b"))):
        fehler.append("Plan: \"fugen\" braucht achse (x oder y), haupt, a und b")
    teile = plan.get("teile", [])
    if not isinstance(teile, list) or not teile or not all(isinstance(t, dict) for t in teile):
        fehler.append("Plan: \"teile\" muss eine Liste mit mindestens einem Teil sein")
        teile = []
    namen = [t.get("name") for t in teile]
    ort = Path(pfad).resolve().parent
    for i, t in enumerate(teile, 1):
        n = t.get("name")
        wo = f"Teil {n or i}"
        fremd(t, TEIL, wo)
        if not isinstance(n, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", n):
            fehler.append(f"{wo}: \"name\" nur aus Kleinbuchstaben, Ziffern und _")
        elif namen.count(n) > 1 and namen.index(n) == i - 1:
            fehler.append(f"{wo}: der Name kommt {namen.count(n)}-mal vor")
        if not paar(t.get("mitte")):
            fehler.append(f"{wo}: \"mitte\" fehlt oder ist nicht [x, y]")
        if t.get("art") not in (None, "einlage", "scheiben"):
            fehler.append(f"{wo}: \"art\" ist \"einlage\", \"scheiben\" oder wird weggelassen")
        elif t.get("art") == "scheiben":
            if not isinstance(t.get("faecher"), list) or not t["faecher"] or not all(isinstance(q, list) and len(q) == 2 and zahl(q[1]) and q[1] > 0 for q in t["faecher"]):
                fehler.append(f"{wo}: \"faecher\" ist eine Liste wie [[\"80\", 18], [\"120\", 16]]")
        else:
            if not t.get("modell"):
                fehler.append(f"{wo}: \"modell\" fehlt (STL oder 3MF)")
            t["_pfade"] = [next((q for q in (Path(p), ort / p, netz.WURZEL / "assets/geraete" / p) if q.is_file()), None) for p in np.atleast_1d(t.get("modell", []))]
            fehler += [f"{wo}: {p} nicht gefunden, weder neben dem Plan noch in assets/geraete/" for p, q in zip(np.atleast_1d(t.get("modell", [])), t["_pfade"]) if q is None]
        if "drehen" in t and not paar(t["drehen"], 3):
            fehler.append(f"{wo}: \"drehen\" ist [x, y, z] in Grad")
        if "luft" in t and not (zahl(t["luft"]) or paar(t["luft"])):
            fehler.append(f"{wo}: \"luft\" ist eine Zahl oder [längs, quer]")
    if fehler:
        raise SystemExit("Der Plan hat Fehler:\n  " + "\n  ".join(fehler))
    return plan


def lege_teile(plan, hoehe):
    """Modelle laden, drehen, platzieren und ihre Mulden rechnen."""
    oben, teile = Z0 + hoehe, []
    for t in plan["teile"]:
        if t.get("art") == "scheiben":
            s = geo.scheiben_masse(t, oben)
            a, rad = s["innen"] / 2, s["r"]
            form = geo.Polygon([(s["mx"] - a, s["my"] - rad), (s["mx"] + a, s["my"] - rad), (s["mx"] + a, s["my"] + rad), (s["mx"] - a, s["my"] + rad)])
            w = np.linspace(0, 2 * np.pi, 72, endpoint=False)
            kreis = np.c_[s["dm"] / 2 * np.cos(w), s["dm"] / 2 * np.sin(w)]
            d = np.concatenate([netz.extrudiere([kreis], -min(b, 8) / 2, min(b, 8) / 2)[:, :, [2, 0, 1]] + [m, s["my"], Z0 + 1.5 + s["dm"] / 2] for m, (_, b) in zip(s["mitten"], s["faecher"])])
            teile.append(dict(t=t, d=d, form=form, scheiben=s, koerper=None, griffe=[]))
            continue
        k, _, form = geo.mulde(t, t["_netz"], oben)
        gr = [] if t.get("art") == "einlage" else geo.griffe(t, form)
        for x, y, rx, ry, tief in gr:
            k += m3.Manifold.sphere(1, 72).scale([rx, ry, min(tief, hoehe - 6)]).translate([x, y, oben])
        teile.append(dict(t=t, d=t["_netz"], form=form, koerper=k, griffe=gr))
    return teile


def lade_netze(plan):
    for t in plan["teile"]:
        if "_pfade" in t:
            d = np.concatenate([netz.lies(p) for p in t["_pfade"]]) * t.get("skala", 1.) @ drehmatrix(t.get("drehen", (0, 0, 0))).T
            p = d.reshape(-1, 3)
            t["_netz"] = d - [*(p.min(0) + p.max(0))[:2] / 2, p[:, 2].min()] + [*t["mitte"], t.get("unten", Z0 + BODEN + .3)]


def blockhoehe(plan):
    """So hoch wie nötig, höchstens der Wert je Koffergröße. Flache Teile brauchen keinen hohen Block."""
    if "blockhoehe" in plan:
        return float(plan["blockhoehe"])
    spitze = max(Z0 + 1.5 + t.get("durchmesser", 125.) if t.get("art") == "scheiben" else t["_netz"][:, :, 2].max() for t in plan["teile"])
    return float(min(netz.einstellungen("gestaltung")["blockhoehe_max_mm"][str(plan["groesse"])], max(25., np.ceil(spitze - Z0 + 1))))


# ------------------------------------------------------------------ anordnen und prüfen
def maske_von(q):
    b = geo.bild(q["form"])
    for x, y, rx, ry, _ in q["griffe"]:
        b |= ((X_ - x) / rx) ** 2 + ((Y_[:, None] - y) / ry) ** 2 <= 1
    return b


def pruefe_teile(teile, masken, frei, deckel, soll, innen):
    """Tabelle mit Rand, Nachbar und Luft zum Deckel."""
    fehler, hinweise = [], []
    aussen = nd.distance_transform_edt(frei) * G
    print("Teil                 Rand  Nachbar  Oberkante  Luft zum Deckel im Modell")
    for i, (q, b) in enumerate(zip(teile, masken)):
        name, z = q["t"]["name"], q["d"][:, :, 2].max()
        rand = float(aussen[geo.bild(q["form"])].min())
        nb = min([99.] + [float((nd.distance_transform_edt(~m) * G)[b].min()) for j, m in enumerate(masken) if j != i])
        hoch = geo.tiefste(q["d"], oben=True)
        lft = float((deckel - hoch)[np.isfinite(hoch)].min())
        print(f"{name:18s} {rand:6.1f} {nb:7.1f} {z:9.1f} {lft:12.1f}")
        if rand <= 1.2:
            fehler.append(f"{name} ragt in die Kofferwand oder hat keine Wand mehr. Mitte ändern.")
        elif rand < soll - .6:
            hinweise.append(f"{name}: nur {rand:.0f} mm zum Rand statt {soll:g}")
        if nb < 2.4:
            fehler.append(f"{name} stößt an eine andere Mulde ({nb:.1f} mm)")
        elif nb < 6:
            hinweise.append(f"{name}: nur {nb:.0f} mm zur nächsten Mulde")
        if q["t"].get("art") == "einlage":
            continue
        if lft < 2:
            fehler.append(f"{name} stößt im Modell an den Deckel ({lft:.1f} mm)")
        elif z > innen - 2:
            hinweise.append(f"{name} endet bei {z:.0f} mm, Händler nennen innen {innen} mm. Im Modell sind {lft:.0f} mm Luft. Vor dem Druck mit dem echten Teil im leeren Koffer den Deckel schließen lassen")
        hinten = q["d"].reshape(-1, 3)[:, 1].max()
        if hinten > SCHIENE_Y:
            hinweise.append(f"{name} ragt {hinten - SCHIENE_Y:.0f} mm unter die Scharnierschiene, geht nur gekippt heraus")
    return fehler, hinweise


def teile_auf(plan, teile, masken, frei, bett):
    """Fugen, Verbinder und Module bestimmen und prüfen."""
    fehler, hinweise = [], []
    belegt = np.any(masken, 0)
    f, gx, gy = geo.suche_fugen(belegt, frei, bett)
    v = plan.get("fugen")
    if v:
        f = (0, v["achse"], v["haupt"], v["a"], v["b"])
    if not f or (f[0] < 1.5 and not v):
        raise SystemExit("FEHLER: Keine Fuge gefunden, die zwischen allen Mulden durchpasst. Teile verschieben oder drehen.")
    vb = geo.suche_verbinder(f, belegt, frei, gx, gy)
    _, achse, c, q0, q1 = f
    x_, y_ = (-200., 200.), (-150., 150.)
    felder = ([(x_[0], c, y_[0], q0), (x_[0], c, q0, y_[1]), (c, x_[1], y_[0], q1), (c, x_[1], q1, y_[1])] if achse == "x"
              else [(x_[0], q0, y_[0], c), (q0, x_[1], y_[0], c), (x_[0], q1, c, y_[1]), (q1, x_[1], c, y_[1])])
    print(f"\nFuge {'längs' if achse == 'x' else 'quer'} bei {achse} = {c:g}, davon ab bei {q0:g} und {q1:g}")
    masse, fugen = [], np.zeros_like(frei)
    for n, u in enumerate(felder, 1):
        j, i = np.nonzero(frei & (X_ > u[0]) & (X_ < u[1]) & (Y_[:, None] > u[2]) & (Y_[:, None] < u[3]))
        b, t = np.ptp(X_[i]), np.ptp(Y_[j])
        masse.append((b, t))
        print(f"Modul {n}: {b:.0f} x {t:.0f} mm")
        if max(b, t) > bett + 2:
            fehler.append(f"Modul {n} ist {b:.0f} x {t:.0f} mm und passt nicht aufs Bett")
        in_x, in_y = (X_ > u[0]) & (X_ < u[1]), (Y_ > u[2]) & (Y_ < u[3])
        for w in u[:2]:
            if X_[0] < w < X_[-1]:
                fugen[in_y, np.searchsorted(X_, w)] = True
        for w in u[2:]:
            if Y_[0] < w < Y_[-1]:
                fugen[np.searchsorted(Y_, w), in_x] = True
    for n, (w, x, y, _) in enumerate(vb, 1):
        print(f"Verbinder {n}: x {x:.0f}, y {y:.0f}, {w:.0f} mm Material rundum")
        if w < 2:
            fehler.append(f"Verbinder {n} hat nur {w:.1f} mm Material um sich, mindestens 2 nötig. Mulden verschieben oder Fugen im Plan vorgeben.")
    fehler += [f"Eine Fuge läuft durch {q['t']['name']}. Mulden verschieben oder \"fugen\" im Plan ändern." for m, q in zip(masken, teile) if (m & fugen).any()]
    spann = nd.distance_transform_edt(np.pad(frei & ~belegt & ~fugen, 1))[1:-1, 1:-1] * G
    j, i = np.unravel_index(spann.argmax(), spann.shape)
    print(f"Größte freie Fläche oben: Kreis mit {spann.max():.0f} mm Radius bei x {X_[i]:.0f}, y {Y_[j]:.0f}")
    fest = [n for n, u in enumerate(felder, 1) if spann[(Y_ > u[2]) & (Y_ < u[3])][:, (X_ > u[0]) & (X_ < u[1])].max() > 32]
    if fest:
        hinweise.append(f"Modul {', '.join(map(str, fest))} hat mehr als 32 mm freien Radius. Gerechnet ist die sparsame Füllung nur bis 27 mm, diese Module deshalb dichter drucken (--fest) oder ein Teil hinlegen")
    return dict(felder=felder, verbinder=vb, modulmasse=masse, belegt=belegt, fest=fest), fehler, hinweise


def zeichne_plan(pfad, teile, frei, felder, vb, m=4):
    im = np.full((300 * m, 400 * m, 3), 245, np.uint8)
    px = lambda p: np.round((np.asarray(p, float) * [1, -1] + [200, 150]) * m).astype(np.int32)
    pt = lambda p: tuple(map(int, px(p)))
    k, _ = cv2.findContours(frei.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.fillPoly(im, [px(q[:, 0] * G + [X_[0], Y_[0]]) for q in k], (150, 140, 40))
    for q in teile:
        for x, y, rx, ry, _ in q["griffe"]:
            cv2.ellipse(im, pt((x, y)), (int(rx * m), int(ry * m)), 0, 0, 360, (120, 112, 25), -1, cv2.LINE_AA)
        for p in q["form"].geoms if q["form"].geom_type == "MultiPolygon" else [q["form"]]:
            cv2.fillPoly(im, [px(np.array(p.exterior.coords))], (95, 88, 12), cv2.LINE_AA)
        x, y = pt(q["form"].centroid.coords[0])
        cv2.putText(im, q["t"]["name"], (x - 9 * len(q["t"]["name"]), y), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, cv2.LINE_AA)
    for u in felder:
        cv2.rectangle(im, pt((u[0], u[2])), pt((u[1], u[3])), (235, 235, 235), 2)
    for _, x, y, dr in vb:
        h = np.array([3.3, 5.4] if dr else [5.4, 3.3])
        cv2.rectangle(im, pt(np.array([x, y]) - h), pt(np.array([x, y]) + h), (25, 25, 25), -1)
    Path(pfad).parent.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".png", im)[1].tofile(str(pfad))


def freie_flaeche(g):
    """Nutzraum im Raster der Mulden, 0,6 mm Luft zur Wand."""
    r = mk.Raster(.25)
    b = r.nach_innen(mk.freiraum(g, r, 5), .6)
    return cv2.warpAffine(b, np.array([[r.mm / G, 0, (-r.halb[0] - X_[0]) / G], [0, r.mm / G, (-r.halb[1] - Y_[0]) / G]]), (len(X_), len(Y_)), flags=cv2.INTER_AREA) > 127


def verschiebe(plan, teile, masken, frei, soll, ziel):
    """--ausgleichen: neue Lagen in eine Kopie des Plans schreiben, das Original bleibt."""
    alte, schub = [m.copy() for m in masken], geo.ausgleichen(teile, masken, frei, soll)
    bett = min(netz.bett()[:2]) - 6
    for anteil in (1., .75, .5, .25, 0.):                                 # gleichmäßig hilft nichts, wenn keine Fuge mehr durchpasst
        probe = np.any([nd.shift(m.astype(np.uint8), (v[1] * anteil / G, v[0] * anteil / G), order=0) > 0 for m, v in zip(alte, schub)], 0)
        f = geo.suche_fugen(probe, frei, bett)[0]
        if f and f[0] >= 3:
            break
    if anteil < 1:
        print(f"Nur zu {anteil:.0%} verschoben, sonst passt keine Fuge mehr zwischen den Mulden durch")
    for q, v in zip(teile, [np.round(v * anteil / G) * G for v in schub]):
        t = q["t"]
        t["mitte"] = [round(float(m + w), 1) for m, w in zip(t["mitte"], v)]
        if isinstance(t.get("griff"), list):
            t["griff"] = [[round(float(g[0] + v[0]), 1), round(float(g[1] + v[1]), 1), *g[2:]] for g in t["griff"]]
        print(f"{t['name']}: um {v[0]:+.0f} / {v[1]:+.0f} mm verschoben, Mitte jetzt {t['mitte']}")
        if "_pfade" in t:                                                # die Kopie liegt woanders als das Original
            pfade = [str(p.resolve()) if netz.WURZEL not in p.resolve().parents else p.name for p in t["_pfade"]]
            t["modell"] = pfade if isinstance(t["modell"], list) else pfade[0]
    sauber = {**plan, "teile": [{k: w for k, w in t.items() if k[0] != "_"} for t in plan["teile"]]}
    ziel.write_text(json.dumps(sauber, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("geschrieben:", ziel, "\n")
    lade_netze(plan)


def plane(plan, ausgleichen_nach=None):
    """Alles bis vor den Bau. Gibt das Ergebnis und die Zahl der Fehler zurück."""
    stil, g = netz.einstellungen("gestaltung"), plan["groesse"]
    soll, bett = plan.get("rand", stil["rand_mm"]), min(netz.bett()[:2]) - 6
    lade_netze(plan)
    hoehe, frei = blockhoehe(plan), freie_flaeche(g)
    teile = lege_teile(plan, hoehe)
    masken = [maske_von(q) for q in teile]
    if ausgleichen_nach:
        verschiebe(plan, teile, masken, frei, soll, ausgleichen_nach)
        teile = lege_teile(plan, hoehe)
        masken = [maske_von(q) for q in teile]
    print(f"Koffer Größe {g}, Block {hoehe:g} mm hoch, Wunschrand {soll:g} mm\n")
    deckel = nd.minimum_filter(geo.tiefste(np.concatenate([mk.deckel(g), mk.beschlaege(g)[0]])), 5)
    f1, h1 = pruefe_teile(teile, masken, frei, deckel, soll, mk.GROESSEN[g]["innen"][2])
    auf, f2, h2 = teile_auf(plan, teile, masken, frei, bett)
    for s in h1 + h2:
        print("HINWEIS:", s)
    for s in f1 + f2:
        print("FEHLER:", s)
    mit = plan.get("kehlen", stil["hohlkehlen"]) and hoehe >= 40
    kehlen = [geo.kehlen(u, auf["verbinder"], auf["belegt"], Z0 + hoehe) if mit else None for u in auf["felder"]]
    return dict(plan=plan, groesse=g, hoehe=hoehe, teile=teile, frei=frei, kehlen=kehlen, **auf), len(f1 + f2)


# ------------------------------------------------------------------ Druckteile schreiben
def schreibe_satz(aus, e, schnell=False):
    """STL in Drucklage und in Einbaulage, Schilder, Bambu-Projekt, Ansichten."""
    from makpac_schild import SCHRIFT, Schrift
    g, plan, schrift = e["groesse"], e["plan"], Schrift(SCHRIFT)
    stl, einbau, schilder = (aus / n for n in ("stl", "einbau", "schilder"))
    for o in (stl, einbau):
        o.mkdir(parents=True, exist_ok=True)
        for alt in o.glob("*.stl"):
            alt.unlink()

    def lege_ab(name, d):
        if not netz.dicht(d):
            print(f"HINWEIS: {name} ist nicht ganz dicht, im Slicer die Vorschau ansehen")
        netz.schreibe_stl(einbau / f"{name}.stl", d)
        p = d.reshape(-1, 3)
        netz.schreibe_stl(stl / f"{name}.stl", d - [*(p.min(0) + p.max(0))[:2] / 2, p[:, 2].min()])
    module = []
    for n, u in enumerate(e["felder"], 1):
        vb = [(x, y, dr) for _, x, y, dr in e["verbinder"] if u[0] - 1 < x < u[1] + 1 and u[2] - 1 < y < u[3] + 1]
        k = geo.modul(u, geo.inhalt_von(u, e["teile"]), vb, e["belegt"], e["hoehe"], e["kehlen"][n - 1], schrift)
        stuecke = sorted(k.decompose(), key=lambda q: -q.volume())
        if len(stuecke) > 1 and stuecke[1].volume() > 20:
            print(f"HINWEIS: Modul {n} zerfällt in {len(stuecke)} Stücke. Mulden weiter auseinander legen")
        k = m3.Manifold.batch_boolean([q for q in stuecke if q.volume() > 20], m3.OpType.Add)
        lege_ab(f"modul_{n}", geo.dreiecke(k))
        module.append(stl / f"modul_{n}.stl")
    klein = []
    for n, (_, x, y, dr) in enumerate(e["verbinder"], 1):
        k = m3.Manifold.extrude(m3.CrossSection([VERBINDER]).rotate(90 if dr else 0), e["hoehe"] - 14).translate([x, y, Z0 + NUTGRUND + .05])
        lege_ab(f"verbinder_{n}", geo.dreiecke(k))
        klein.append(stl / f"verbinder_{n}.stl")
    inhalt = []
    for q in e["teile"]:
        t = q["t"]
        if t.get("art") == "einlage":
            continue
        inhalt.append(einbau / f"inhalt_{t['name']}.stl")
        netz.schreibe_stl(inhalt[-1], q["d"])
        if t.get("drucken"):
            klein.append(stl / f"{t['name']}.stl")
            netz.schreibe_stl(klein[-1], np.concatenate([netz.lies(p) for p in t["_pfade"]]) * t.get("skala", 1.))
    if schilder.exists():
        for alt in schilder.glob("schild_g*"):
            alt.unlink()
    netz.starte("makpac_schild.py", "--groesse", g, "--text", *plan["text"], "--symbol", plan["symbol"], "--aus", schilder)
    vorn, seite = (next(schilder.glob(f"schild_g{g}_{s}_*.3mf")) for s in ("vorn", "seite"))
    fest = [p for n, p in enumerate(module, 1) if n in e["fest"]]
    einsatz = [p for p in module if p not in fest]
    liste = [*(["--einsatz", *einsatz] if einsatz else []), *(["--fest", *fest] if fest else []), "--kleinteile", *klein, "--schilder", vorn, seite, seite]
    print("\nZum Drucken in", aus)
    if netz.projektprofil():
        datei = aus / f"MAKPAC_{g}_{netz.dateiname(plan['titel'])}_{netz.dateiname(netz.einstellungen('drucker')['modell'].replace('Bambu Lab ', ''))}.3mf"
        netz.starte("makpac_druck.py", *liste, "--aus", datei)
        print("  Bambu-Projekt:", datei.name)
    else:
        print("  Für diesen Drucker gibt es kein Projekt. STL selbst slicen, Werte in einstellungen/druckwerte.json")
    print("  STL in Drucklage: stl/, Schilder: schilder/")
    if not schnell:
        netz.starte("makpac_gewicht.py", *liste, leise=False)
        netz.starte("makpac_ansichten.py", "--groesse", g, "--einsatz", *(einbau / p.name for p in module), "--kleinteile", *sorted(einbau.glob("verbinder_*.stl")),
             "--inhalt", *inhalt, "--schild", vorn, "--schild-seite", seite, "--aus", aus / "ansichten")
        print("  Ansichten: ansichten/uebersicht.png")
    print("Noch zu tun: makpac_koffer.py pruefe --groesse", g, einbau / "modul_*.stl")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("plan")
    a.add_argument("--nur-planen", action="store_true", help="nur prüfen und zeichnen")
    a.add_argument("--ausgleichen", action="store_true", help="Teile bis 12 mm je Runde verschieben, bis die Abstände gleichmäßig sind")
    a.add_argument("--aus", help="Ordner für STL, Schilder, Bambu-Projekt und Ansichten")
    a.add_argument("--schnell", action="store_true", help="ohne Gewicht und Ansichten, Sekunden statt zwei Minuten")
    a.add_argument("--ziel", help="leerer project-Ordner für 3D Builds")
    a.add_argument("--bild", help="Draufsicht als PNG, sonst plan.png in --aus oder im aktuellen Ordner")
    o = a.parse_args()
    if not (o.nur_planen or o.aus or o.ziel):
        a.error("--nur-planen, --aus oder --ziel angeben")
    raus = Path(o.aus or ".")
    raus.mkdir(parents=True, exist_ok=True)
    e, fehler = plane(lies_plan(o.plan), raus / "plan_ausgeglichen.json" if o.ausgleichen else None)
    bild = Path(o.bild) if o.bild else raus / "plan.png"
    zeichne_plan(bild, e["teile"], e["frei"], e["felder"], e["verbinder"])
    print("Draufsicht:", bild)
    if fehler:
        raise SystemExit(1)
    if o.nur_planen:
        return
    if o.ziel:
        from einlage_3dbuilds import schreibe_entwurf
        schreibe_entwurf(o.ziel, e)
        print("\nEntwurf angelegt:", o.ziel, "- jetzt in 3D Builds bauen, Überschneidungen prüfen, ansehen.")
    if o.aus:
        schreibe_satz(raus, e, o.schnell)


if __name__ == "__main__":
    main()
