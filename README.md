# 6-DOF hybrid robot arm

Three closed-loop steppers (J1–J3, Makerbase CAN drivers) and three ST3215
bus servos (J4–J6). Two boards coordinated by the PC over USB: an ESP32
DevKit (CAN + encoders) and a Waveshare "Servo Driver with ESP32" (servos).
EPFL BA5 project.

```
6DOF_ROBOTIC_ARM/
├── README.md               this file
├── GUIDE_UTILISATION.md    user guide (FR): start-up, commands, zeros, limits
├── JOURNAL_2026-11-17_18.md  bring-up journal (FR)
├── BOM.md                  purchasing BOM, generated from the Google Sheet
├── BOM 6dof arm            the live Google Sheet (links, prices, status)
├── electronics/
│   ├── WIRING.md           netlist, review, BOM cross-check, bring-up checklist
│   ├── robot_schematic.py  schemdraw source of the schematic
│   ├── robot_schematic.svg
│   └── robot_schematic.png
├── mechanics/
│   ├── ASSEMBLY_GUIDE.md   guide de montage, visserie, inserts (FR)
│   ├── 3dprint/TO_PRINT.md print tracking, one line per part
│   ├── 3dprint/petg/       39 STL (re-exported from Fusion 2026-11-18)
│   ├── 3dprint/tpu/        1 STL (feet)
│   └── lasercut/           7 DXF (plates 10 / 5 / 3 mm; biceps and forearm
│                           plates are aluminium, the others still wood
│                           for now, all aluminium eventually)
├── firmware/               main ESP32: J1–J3 over CAN, AS5600 encoders
├── firmware_servos/        Waveshare board: J4–J6 servos
├── tools/                  PC tools (bras.py, jog.py, commande.py,
│                           cinematique.py, tests) and update_bom.py
├── webapp/                 browser app: joint and straight-line control, 3D
│                           view, simulation (see webapp/LISEZ_MOI.md)
├── bringup/  poses/  sequences/  logs/
├── LLM_HANDOFF_firmware/   CLAUDE.md, FIRMWARE_PLAN.md, Cowork update notes
└── software/               research/ = October research notes (still useful);
                            _archive_conception_2026-10/ = October design,
                            archived, does NOT describe the running system
```

## Running the arm

`GUIDE_UTILISATION.md` (French) is the user guide: start-up, safety rules,
the PC tools in `tools/` (`bras.py` for six-axis moves, poses and sequences,
`jog.py` for arrow-key jogging), the firmware commands, current zeros and
limits, and known issues. Firmware lives in `firmware/` (main ESP32: J1–J3
over CAN, joint encoders) and `firmware_servos/` (Waveshare board: J4–J6).
The bring-up log is `LLM_HANDOFF_firmware/FIRMWARE_PLAN.md`.

## Keeping things current

- **BOM**: edit the Google Sheet, then `python tools/update_bom.py`. The
  sheet is link-shared, so the script fetches it without credentials.
  `BOM.md` is a snapshot for reading offline and for the git history.
- **Schematic**: edit `electronics/robot_schematic.py`, then run it
  (`pip install schemdraw matplotlib`). It writes the SVG and PNG next to
  itself.
- **Mechanics**: the STL/DXF files are exported from the Fusion models named
  at the top of `ASSEMBLY_GUIDE.md`; re-export there, drop the files in the
  matching folder.

## Known cross-document points

- Three AS5600 encoders are fitted and read (J1, J2, J3, mux channels 5, 6,
  7). All three magnets are reported too far from the chip: see
  `GUIDE_UTILISATION.md`, known issues.
- Old STL/DXF exports (October: two-piece PLA casings, 42-tooth shoulder
  pulley) are kept in `mechanics/*/_ancien_2026-10/` and are obsolete.
- The electrical open points (E-stop DC rating, 12 V fuse size, buck
  converter and WAGO connectors missing from the BOM) are in
  `electronics/WIRING.md` §4–5.
