#!/usr/bin/env python3
"""Einstellungen ansehen und einen anderen Drucker übernehmen.

  makpac_drucker.py                            zeigt, womit gerade gebaut wird, und prüft es
  makpac_drucker.py --aus-3mf projekt.3mf      Drucker aus einem gespeicherten Bambu-Studio-Projekt übernehmen
  makpac_drucker.py --modell "Prusa MK4S" --bett 250 210 220 --duese 0.4 --farbwechsler nein

Für --aus-3mf in Bambu Studio den Drucker und irgendein Filament wählen, ein beliebiges Teil laden und das Projekt als 3MF
speichern. Schreibt einstellungen/drucker.json und das Projektprofil. Mit --nach in einen eigenen Ordner statt in den Skill.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import netz


def profil_aus(pfad):
    """Projekteinstellungen auf ein Filament kürzen. Welche Felder je Filament gelten, sagt das mitgelieferte Profil."""
    try:
        with zipfile.ZipFile(pfad) as z:
            p = json.loads(z.read("Metadata/project_settings.config"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        raise SystemExit(f"{pfad} ist kein Bambu-Studio-Projekt. In Bambu Studio „Projekt speichern“, nicht „Als STL exportieren“.")
    if len(p.get("nozzle_diameter", [])) != 1:
        raise SystemExit("Drucker mit zwei Düsen werden nicht unterstützt. Mit --modell und --bett eintragen und die STL slicen.")
    muster = json.loads((netz.WURZEL / "assets/druck/p1s_profil.json").read_text(encoding="utf8"))
    n = len(p["filament_colour"])
    je_f, je_v = [], []
    for k, v in p.items():
        bekannt = k in muster["je_filament"] or k in muster["je_variante"]
        if not isinstance(v, list) or len(v) % n or not (bekannt or k.startswith("filament_")):
            continue
        p[k] = v[:len(v) // n]
        (je_f if len(p[k]) == 1 else je_v).append(k)
    return dict(hinweis=f"Aus einem Projekt von Bambu Studio übernommen, Drucker {p['printer_model']}. Felder je Filament stehen einmal da und werden vervielfacht.", je_filament=sorted(je_f), je_variante=sorted(je_v), profil=p)


def zeige():
    d = netz.einstellungen("drucker")
    eigen = netz.eigener_ordner()
    print(f"Drucker        {d['modell']}, Bett {' x '.join(map(str, d['bett_mm']))} mm, Düse {d['duese_mm']} mm, {'mit' if d['farbwechsler'] else 'ohne'} Farbwechsler" + ("" if d.get("eingerichtet") else "   (Startwert, noch nicht bestätigt)"))
    print("Projekt       ", netz.projektprofil().name if netz.projektprofil() else "keins, es gibt STL")
    for z in netz.einstellungen("filamente")["verwendung"]:
        f = netz.filament(z)
        print(f"{z:15s}{f['name']}, {f['farbe']}, {f.get('dichte', 1.24)} g/cm³")
    for a, w in netz.druckwerte().items():
        if a != "vergleich":
            print(f"{a:15s}Schicht {w['schicht']} mm, {w['waende']} Wände, {w['fuellung']} % {w['muster']}, oben {w['oben']}, unten {w['unten']}")
    g = netz.einstellungen("gestaltung")
    print(f"Gestaltung     {g['rand_mm']} mm Rand, Schild vorn {g['schild_vorn']}, Seite {g['schild_seite']}")
    print("Quelle        ", netz.WURZEL / "einstellungen", *(["und darüber", eigen] if eigen else []))
    if min(d["bett_mm"][:2]) < 220:
        print("HINWEIS: Eine Einlage besteht aus vier Modulen von meist 180 bis 230 mm. Auf dieses Bett passt sie wahrscheinlich nicht.")
    if d["duese_mm"] != .4:
        print("HINWEIS: Wände und Stege sind für eine 0,4er-Düse ausgelegt.")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--aus-3mf", help="gespeichertes Bambu-Studio-Projekt")
    a.add_argument("--modell", help="Name des Druckers")
    a.add_argument("--bett", type=int, nargs=3, metavar=("X", "Y", "Z"), help="Druckraum in mm")
    a.add_argument("--duese", type=float)
    a.add_argument("--farbwechsler", choices=("ja", "nein"))
    a.add_argument("--nach", help="Ordner statt einstellungen/ im Skill, zum Beispiel makpac_einstellungen")
    o = a.parse_args()
    if not any((o.aus_3mf, o.modell, o.bett, o.duese, o.farbwechsler)):
        zeige()
        return
    d = dict(netz.einstellungen("drucker"))
    ziel = Path(o.nach) if o.nach else netz.WURZEL / "einstellungen"
    alt = d["modell"]
    q = profil_aus(o.aus_3mf) if o.aus_3mf else None
    if q:
        p = q["profil"]
        xy = [[float(w) for w in e.split("x")] for e in p["printable_area"]]
        name = netz.dateiname(p["printer_model"].replace("Bambu Lab ", "")).lower() + "_profil.json"
        d.update(modell=p["printer_model"], bett_mm=[int(max(e[i] for e in xy) - min(e[i] for e in xy)) for i in (0, 1)] + [int(float(p["printable_height"]))], duese_mm=float(p["nozzle_diameter"][0]), projektprofil=name)
    d.update({k: v for k, v in (("modell", o.modell), ("bett_mm", o.bett), ("duese_mm", o.duese), ("farbwechsler", None if o.farbwechsler is None else o.farbwechsler == "ja")) if v is not None})
    if not q and d["modell"] != alt:
        d["projektprofil"] = None
        print("Ohne --aus-3mf gibt es für diesen Drucker kein fertiges Projekt, nur STL.")
    d["eingerichtet"] = True
    try:
        ziel.mkdir(parents=True, exist_ok=True)
        if q:
            ((ziel if o.nach else netz.WURZEL / "assets/druck") / d["projektprofil"]).write_text(json.dumps(q, ensure_ascii=False, indent=0) + "\n", encoding="utf8")
        datei = ziel / "drucker.json"
        hinweis = json.loads((netz.WURZEL / "einstellungen/drucker.json").read_text(encoding="utf8"))["hinweis"]
        datei.write_text(json.dumps({"hinweis": hinweis, **d}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    except OSError as e:
        raise SystemExit(f"{ziel} ist nicht beschreibbar ({e.strerror}). Mit --nach makpac_einstellungen in den aktuellen Ordner schreiben.")
    print(f"geschrieben: {datei}. Drucker: {d['modell']}, Bett {' x '.join(map(str, d['bett_mm']))} mm")
    if q:
        print("Die Filamentprofile in filamente.json heißen je Drucker anders, in Bambu Studio nachsehen. Das erste Projekt dort öffnen und prüfen, getestet ist nur der P1S.")


if __name__ == "__main__":
    main()
