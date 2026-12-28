"""Prüft den Skill von außen, so wie er benutzt wird. Aufruf: python -m pytest tests"""
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

SKILL = Path(__file__).resolve().parents[1] / "makpac-organizer"
sys.path.insert(0, str(SKILL / "scripts"))
sys.dont_write_bytecode = True
os.environ.pop("MAKPAC_EINSTELLUNGEN", None)

import einlage_geometrie as geo  # noqa: E402
import makpac_koffer as mk  # noqa: E402
import netz  # noqa: E402

BEISPIEL = SKILL / "assets/beispiele/exzenterschleifer_g2.json"


def lauf(skript, *werte, cwd, gut=True):
    r = subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / skript), *map(str, werte)], cwd=cwd, capture_output=True, text=True, encoding="utf8", env={**os.environ, "PYTHONIOENCODING": "utf8"})
    assert (r.returncode == 0) == gut, r.stdout + r.stderr
    assert "Traceback" not in r.stderr, r.stderr
    return r.stdout + r.stderr


def kasten(pfad, b, t, h):
    netz.schreibe_stl(pfad, netz.extrudiere([np.array([(0, 0), (b, 0), (b, t), (0, t)], float)], 0, h))


def plan(pfad, **neu):
    p = {"groesse": 2, "titel": "Test", "text": ["Test"], "symbol": "akku", "teile": [{"name": "kasten", "modell": "kasten.stl", "mitte": [-95, 0]}]}
    p.update(neu)
    pfad.write_text(json.dumps(p), encoding="utf8")
    return pfad


@pytest.mark.parametrize("skript", sorted(p.name for p in (SKILL / "scripts").glob("makpac_*.py")))
def test_hilfe(skript, tmp_path):
    assert "usage" in lauf(skript, "--help", cwd=tmp_path)


def test_anleitung_verweist_nur_auf_vorhandenes():
    for md in [SKILL / "SKILL.md", *SKILL.glob("references/*.md")]:
        text = md.read_text(encoding="utf8")
        for name in set(re.findall(r"makpac_\w+\.py", text)):
            assert (SKILL / "scripts" / name).exists(), f"{md.name}: {name}"
        for name in set(re.findall(r"`((?:assets|references)/[\w./-]+)`", text)):
            assert (SKILL / name).exists(), f"{md.name}: {name}"
    kopf = (SKILL / "SKILL.md").read_text(encoding="utf8").split("---")[1]
    assert len(re.search(r"description: (.*)", kopf).group(1)) <= 1024


def test_kontur_ueberall_gleich():
    """Der Nutzraum steht in Python und in der 3D-Builds-Vorlage. Beide müssen dieselben Zahlen haben."""
    t = (SKILL / "assets/3d_builds/basis/freiraum.part.txt").read_text(encoding="utf8")
    w = {n: float(v) for n, v in re.findall(r"let (\w+) = ([\d.]+) mm - luft", t)}
    k = mk.nutzkontur(0.)
    assert sorted({abs(v) for v in k.ravel()}) == sorted(set(w.values()))


@pytest.mark.parametrize("g", mk.GROESSEN)
def test_nutzraum_liegt_im_koffer(g):
    r = mk.Raster(.5)
    frei = mk.freiraum(g, r, 5)
    assert not (r.bild([mk.nutzkontur()]) & ~frei).any()


def test_beispiel_plant_ohne_fehler(tmp_path):
    vorher = BEISPIEL.read_bytes()
    aus = lauf("makpac_einlage.py", BEISPIEL, "--nur-planen", "--ausgleichen", cwd=tmp_path)
    assert "FEHLER" not in aus
    assert (tmp_path / "plan.png").exists() and (tmp_path / "plan_ausgeglichen.json").exists()
    assert BEISPIEL.read_bytes() == vorher
    lauf("makpac_einlage.py", "plan_ausgeglichen.json", "--nur-planen", cwd=tmp_path)


def test_beispiel_baut_dichte_teile(tmp_path):
    lauf("makpac_einlage.py", BEISPIEL, "--aus", "k", "--schnell", cwd=tmp_path)
    module = sorted((tmp_path / "k/stl").glob("modul_*.stl"))
    assert len(module) == 4
    for p in [*module, *(tmp_path / "k/stl").glob("verbinder_*.stl")]:
        d = netz.lies(p)
        assert netz.dicht(d) and netz.volumen(d) > 0 and abs(d[:, :, 2].min()) < 1e-3
        assert np.ptp(d.reshape(-1, 3), 0)[:2].max() < 250
    lauf("makpac_koffer.py", "pruefe", "--groesse", 2, *(tmp_path / "k/einbau").glob("modul_*.stl"), cwd=tmp_path)
    with zipfile.ZipFile(next((tmp_path / "k").glob("*_P1S.3mf"))) as z:
        assert z.testzip() is None
        assert '"lightning"' in z.read("Metadata/model_settings.config").decode()


def test_inhalt_und_module_ueberschneiden_sich_nicht(tmp_path):
    lauf("makpac_einlage.py", BEISPIEL, "--aus", "k", "--schnell", cwd=tmp_path)
    ort = tmp_path / "k/einbau"
    koerper = lambda p: geo.man(*netz.verschweisst(netz.lies(p)))
    module = [koerper(p) for p in ort.glob("modul_*.stl")]
    for i, a in enumerate(module):
        for b in module[i + 1:]:
            assert (a ^ b).volume() < 1
    for p in ort.glob("verbinder_*.stl"):
        assert all((koerper(p) ^ m).volume() < 1 for m in module)
    for d in np.split(netz.lies(ort / "inhalt_scheiben.stl"), 10):       # zehn Scheiben, jede ein eigener Körper
        assert all((geo.man(*netz.verschweisst(d)) ^ m).volume() < 1 for m in module)


@pytest.mark.parametrize("g,h", [(1, 40), (3, 100), (4, 60)])
def test_andere_groessen(tmp_path, g, h):
    kasten(tmp_path / "kasten.stl", 120, 90, h)
    teile = [{"name": "kasten", "modell": "kasten.stl", "mitte": [-95, 0]}]
    if g > 2:
        teile.append({"name": "scheiben", "art": "scheiben", "mitte": [90, 0], "faecher": [["80", 20], ["120", 20]]})
    lauf("makpac_einlage.py", plan(tmp_path / "p.json", groesse=g, teile=teile), "--aus", "k", "--schnell", cwd=tmp_path)
    assert all(netz.dicht(netz.lies(p)) for p in (tmp_path / "k/stl").glob("*.stl"))


def test_flacher_inhalt_flacher_block(tmp_path):
    kasten(tmp_path / "kasten.stl", 120, 90, 25)
    aus = lauf("makpac_einlage.py", plan(tmp_path / "p.json"), "--nur-planen", cwd=tmp_path)
    assert float(re.search(r"Block (\d+)", aus).group(1)) < 40


@pytest.mark.parametrize("neu,meldung", [
    ({"grösse": 2}, "kenne ich nicht"),
    ({"symbol": "gibtsnicht"}, "Symbol"),
    ({"groesse": 7}, "1, 2, 3 oder 4"),
    ({"teile": []}, "mindestens einem Teil"),
    ({"teile": [{"name": "a", "modell": "fehlt.stl", "mitte": [0, 0]}]}, "nicht gefunden"),
    ({"teile": [{"name": "kasten", "modell": "kasten.stl", "mite": [0, 0]}]}, 'gemeint ist wohl "mitte"'),
    ({"teile": [{"name": "kasten", "modell": "kasten.stl", "mitte": [-95, 0]}] * 2}, "2-mal"),
    ({"teile": [{"name": "kasten", "modell": "kasten.stl", "mitte": [-160, 0]}]}, "Kofferwand"),
])
def test_schlechte_plaene(tmp_path, neu, meldung):
    kasten(tmp_path / "kasten.stl", 120, 90, 60)
    assert meldung in lauf("makpac_einlage.py", plan(tmp_path / "p.json", **neu), "--nur-planen", cwd=tmp_path, gut=False)


def test_vorlage_hinterlaesst_nichts_halbes(tmp_path):
    lauf("makpac_vorlage.py", "--groesse", 2, "--titel", "X", "--text", "X", "--symbol", "gibtsnicht", "--ziel", "e", cwd=tmp_path, gut=False)
    assert not (tmp_path / "e").exists()


def test_eigene_einstellungen_gewinnen(tmp_path):
    kasten(tmp_path / "kasten.stl", 120, 90, 60)
    plan(tmp_path / "p.json")
    (tmp_path / "makpac_einstellungen").mkdir()
    datei = tmp_path / "makpac_einstellungen/gestaltung.json"
    datei.write_text('{"rand_mm": 9}')
    assert "Wunschrand 9 mm" in lauf("makpac_einlage.py", "p.json", "--nur-planen", cwd=tmp_path)
    datei.write_text('{"rand": 9}')
    assert 'gemeint ist wohl "rand_mm"' in lauf("makpac_einlage.py", "p.json", "--nur-planen", cwd=tmp_path, gut=False)


def test_einstellungen_vollstaendig():
    assert {p.stem for p in (SKILL / "einstellungen").glob("*.json")} == set(netz.SEITEN)
    for seite in netz.SEITEN:
        assert set(netz.einstellungen(seite)) == netz.SEITEN[seite]


def test_anderer_drucker(tmp_path):
    """Fremde Marke: kein Projekt, aber STL. Bambu-Projekt: Profil hin und zurück ohne Verlust."""
    kasten(tmp_path / "kasten.stl", 120, 90, 60)
    plan(tmp_path / "p.json")
    lauf("makpac_drucker.py", "--modell", "Anderer", "--bett", 250, 250, 250, "--nach", "makpac_einstellungen", cwd=tmp_path)
    lauf("makpac_einlage.py", "p.json", "--aus", "k", "--schnell", cwd=tmp_path)
    assert not list((tmp_path / "k").glob("*.3mf")) and (tmp_path / "k/stl/modul_1.stl").exists()
    lauf("makpac_druck.py", "--einsatz", "k/stl/modul_1.stl", "--aus", "x.3mf", cwd=tmp_path, gut=False)
    b = tmp_path / "b"
    b.mkdir()
    lauf("makpac_druck.py", "--einsatz", "../k/stl/modul_1.stl", "--aus", "x.3mf", cwd=b)
    lauf("makpac_drucker.py", "--aus-3mf", "x.3mf", "--nach", "makpac_einstellungen", cwd=b)
    alt, neu = (json.loads(p.read_text(encoding="utf8")) for p in (SKILL / "assets/druck/p1s_profil.json", b / "makpac_einstellungen/p1s_profil.json"))
    assert alt["je_filament"] == neu["je_filament"] and alt["je_variante"] == neu["je_variante"]
    lauf("makpac_druck.py", "--einsatz", "../k/stl/modul_1.stl", "--aus", "y.3mf", cwd=b)
    lies = lambda p: json.loads(zipfile.ZipFile(p).read("Metadata/project_settings.config"))
    assert lies(b / "x.3mf") == lies(b / "y.3mf")


def test_symbolgenerator(tmp_path):
    (tmp_path / "f.json").write_text('{"formen": [{"plus": "rechteck", "von": [0, 0], "bis": [60, 30], "rund": 4}, {"minus": "kreis", "mitte": [30, 15], "r": 8}]}')
    aus = lauf("makpac_symbol.py", "--formen", "f.json", "--name", "probe", "--aus", "s", cwd=tmp_path)
    assert "druckbar" in aus and len(json.loads((tmp_path / "s/probe.json").read_text())["konturen"]) == 2
    lauf("makpac_schild.py", "--text", "Prüfung", "--symbol", "s/probe.json", "--aus", "schild", cwd=tmp_path)
    (tmp_path / "f.json").write_text('{"formen": [{"plus": "kreis", "r": 8}]}')
    assert "mitte" in lauf("makpac_symbol.py", "--formen", "f.json", "--name", "probe", "--aus", "s", cwd=tmp_path, gut=False)


def test_symbol_aus_modell(tmp_path):
    lauf("makpac_symbol.py", "--modell", SKILL / "assets/geraete/makita_dbo180.stl", "--blick", "oben", "--name", "m", "--aus", "s", cwd=tmp_path)


def test_alle_symbole_lesbar():
    for p in (SKILL / "assets/symbole").glob("*.json"):
        assert json.loads(p.read_text(encoding="utf8"))["konturen"], p.name


def test_keine_fremde_schrift_im_repo():
    r = subprocess.run(["git", "ls-files"], cwd=SKILL, capture_output=True, text=True)
    assert "LaFemme" not in r.stdout
