# makpac-organizer

**Tell Claude what goes into your Makita MAKPAC case and get a print-ready insert:** a form-fitting recess for every item, labels for the outside, a Bambu Studio project, plus weight and print time.

*[Deutsche Version](README.md), which is the main one. The skill, its scripts and its documentation are in German; Claude answers in your language.*

![Open case with sander, sanding discs, dust box and adapter in form-fitting recesses](docs/bilder/koffer_werkbank.jpg)

> **Status: not printed yet.** Everything has been checked against a 3D model, but no insert has been in a real case so far. Measure before you print, or start with the smallest module. If you print one, please [open an issue](../../issues), even if it jams.

This is a **skill** for [Claude](https://claude.ai): instructions plus tools. The scripts also run on their own from the command line.

## What you get

- An **insert** in four modules that fit the print bed and lock together inside the case (sizes 1 to 4)
- Three two-colour **labels**: text on the front, a symbol on each side
- A **Bambu Studio project** with named plates and per-part settings, plus STL files
- **Weight and print time** up front, and twelve standard views

## Quick start

With Claude: upload `makpac-organizer.skill` from the [releases](../../releases) as a skill, or put the `makpac-organizer` folder into `~/.claude/skills/` for Claude Code. Then ask for an insert and attach 3D models of your tools if you have them.

Without Claude, Python 3.11 or newer:

```sh
cd makpac-organizer
pip install -r requirements.txt
python3 scripts/makpac_einlage.py assets/beispiele/exzenterschleifer_g2.json --aus ~/case
```

`--nur-planen` only checks the layout and takes seconds.

## Make it yours

Everything personal lives in `makpac-organizer/einstellungen/`, one file per topic: printer (`drucker.json`), filaments (`filamente.json`), print settings (`druckwerte.json`), look (`gestaltung.json`) and your own case measurements (`koffer.json`). The default is a Bambu Lab P1S, the only printer tested. Import another single-nozzle Bambu printer from any saved project with `makpac_drucker.py --aus-3mf project.3mf`. Other brands get STL files.

## Credits and licences

**Thanks to [suit](https://www.printables.com/@suit)** for the case model [Makita MAKPAC Mini; Size 1, 2, 3 and 4](https://www.printables.com/model/493109-makita-makpac-mini-size-1-2-3-and-4-50-scale).

- Scripts, documentation, symbols, tool models: [MIT](LICENSE)
- Case model and every picture showing it: [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), by suit. **Non-commercial**, intended for private use according to its author
- Barlow Condensed font: SIL Open Font License 1.1

The label font in the first picture is [La Femme Makita](https://www.dafont.com/la-femme-makita.font) by Eliot Truelove. It is not included; download it there and drop it into `assets/schrift/`. Details in [ATTRIBUTION.md](ATTRIBUTION.md).

Private project, not affiliated with Makita, Tanos, Bambu Lab or Anthropic. MAKPAC, Makita and Systainer are trademarks of their owners.
