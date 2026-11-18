# 6-DOF hybrid robot arm

Three closed-loop steppers (J1–J3, Makerbase CAN drivers) and three ST3215
bus servos (J4–J6), driven by an ESP32. EPFL BA5 project.

```
6DOF_ROBOTIC_ARM/
├── README.md               this file
├── BOM.md                  purchasing BOM, generated from the Google Sheet
├── BOM 6dof arm            the live Google Sheet (links, prices, status)
├── electronics/
│   ├── WIRING.md           netlist, review, BOM cross-check, bring-up checklist
│   ├── robot_schematic.py  schemdraw source of the schematic
│   ├── robot_schematic.svg
│   └── robot_schematic.png
├── mechanics/
│   ├── ASSEMBLY_GUIDE.md   guide de montage, visserie, inserts (FR)
│   ├── 3dprint/petg/       32 STL
│   ├── 3dprint/pla/        5 STL
│   └── lasercut/           6 DXF (MDF 10 / 5 / 3 mm)
└── tools/
    └── update_bom.py       regenerates BOM.md from the sheet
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

- The assembly guide models **two** AS5600 encoders (J2, J3) and lists J1 as
  "to add"; the electrical design is wired for three. Decide on J1 and
  update whichever side changes.
- The electrical open points (E-stop DC rating, 12 V fuse size, buck
  converter and WAGO connectors missing from the BOM) are in
  `electronics/WIRING.md` §4–5.
