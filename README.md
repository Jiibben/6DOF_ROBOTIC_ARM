# 6-DOF Robot Arm

A desktop six-axis robot arm built from scratch as an EPFL bachelor semester project (BA5): mechanics, electronics, firmware, PC tools and a browser-based controller with a live 3D twin.

Three closed-loop steppers drive the base, shoulder and elbow over CAN; three serial bus servos drive the wrist. A PC plans smooth trajectories and streams setpoints at 50 Hz; the ESP32 follows them and enforces every safety limit itself.

<p align="center">
  <img src="docs/media/arm_square_sequence.gif" alt="The arm tracing three sides of a square around its base" height="420">
  &nbsp;
  <img src="docs/media/webapp_sequence.png" alt="Web app: 3D view of the arm during the same sequence" height="420">
</p>

<p align="center"><em>Left: the real arm playing <code>sequences/carre_3_cotes.seq</code> (2× speed; <a href="docs/media/arm_square_sequence_2026-11-24.mp4">full video</a>). Right: the same sequence in the web app's simulator.</em></p>

**Demo, December 2026:** [video of the arm moving](docs/media/arm_demo_2026-12.mp4) (people in the background are blurred).

> The interface and the detailed guides are in French. This README is the English entry point.

## Contents

- [What it does](#what-it-does)
- [Hardware](#hardware)
- [Architecture](#architecture)
- [Try it without hardware](#try-it-without-hardware)
- [Running the real arm](#running-the-real-arm)
- [The web app](#the-web-app)
- [Safety model](#safety-model)
- [Calibration and measured behaviour](#calibration-and-measured-behaviour)
- [Tests](#tests)
- [Repository layout](#repository-layout)
- [Status and known limitations](#status-and-known-limitations)
- [How AI was used](#how-ai-was-used)
- [Documentation map](#documentation-map)
- [Reuse and licence](#reuse-and-licence)

## What it does

- **Joint control**: sliders and hold-to-jog buttons for each of the six axes.
- **Straight-line tool moves**: inverse kinematics keeps the tool orientation while the flange follows a line, at a chosen speed in mm/s.
- **Sequences**: text files mixing joint moves, straight lines and pauses, blended without stopping between steps.
- **Drawing**: sketch in the browser or import an SVG, and the arm traces it in the air.
- **Looping**: a sequence that returns to its start can be replayed until told to finish the lap.
- **Live 3D twin**: the real CAD meshes, the measured pose, the target pose, the planned path and the path actually travelled.
- **Simulator**: the whole stack runs against a simulated arm that speaks the same serial protocol as the real boards.
- **Collision checking**: the arm is stopped before it comes within 10 mm of itself, its base or the table, using the CAD meshes.
- **Encoder calibration sweep**: a script that measures backlash and encoder accuracy on each stepper axis and compares runs over time.

## Hardware

| Axis | Actuator | Reduction | Drive | Position feedback |
|---|---|---|---|---|
| J1 base | NEMA 17 + 10:1 gearbox + belt | 36.25 | Makerbase MKS SERVO42D, CAN | motor encoder + AS5600 on the joint |
| J2 shoulder | NEMA 23 + 50:1 gearbox + belt | 88.33 | Makerbase MKS SERVO57D, CAN | motor encoder + AS5600 on the joint |
| J3 elbow | NEMA 23 + 10:1 gearbox + belt | 36 | Makerbase MKS SERVO57D, CAN | motor encoder + AS5600 on the joint |
| J4 forearm roll | ST3215 bus servo | direct | serial bus | internal |
| J5 wrist pitch | ST3215 bus servo | direct | serial bus | internal |
| J6 tool roll | ST3215 bus servo | direct | serial bus | internal |

- **Geometry**: shoulder 247 mm above the base, then links of 200, 236.5 and 100.7 mm; 537 mm from shoulder to flange when stretched.
- **Controller**: one ESP32 DevKit on a custom carrier board drives all six axes: CAN bus for the steppers, three AS5600 encoders through a TCA9548A multiplexer, and the servo bus through a Waveshare bus servo adapter. The PC talks to it over USB. (Until 2026-12-12 the servos had their own ESP32 board.)
- **Power**: 24 V for the steppers, 12 V for the servos and logic, fuses and an emergency stop on both rails.
- **Structure**: PETG printed parts, laser-cut aluminium plates, aluminium profile base. The CAD is done in Autodesk Fusion; STL and DXF exports are in `mechanics/`.
- **Parts list**: `BOM.md`. Several motors and gearboxes were salvaged from an older arm.

<p align="center">
  <img src="docs/media/arm_photo.jpg" alt="The arm on its bench next to the laptop running the web app" height="380">
  &nbsp;
  <img src="electronics/robot_schematic.png" alt="Wiring schematic" height="380">
</p>

### Carrier board

The ESP32 and the encoder multiplexer sit on a small two-layer carrier board, designed in KiCad 9 (`electronics/pcb/`).

<p align="center">
  <img src="docs/media/carrier_board_top.png" alt="Carrier board v0.5, top side: ESP32 and TCA9548A sockets, pull-up resistors, screw terminals" width="49%">
  <img src="docs/media/carrier_board_bottom.png" alt="Carrier board v0.5, bottom side" width="49%">
</p>

<p align="center"><em>Carrier board v0.5, top and bottom (KiCad renders).</em></p>

- **Size**: 85.1 × 64.8 mm, two layers, four M3 holes, everything through-hole on a 2.54 mm grid.
- **On the board**: sockets for the 30-pin ESP32 DevKit and the TCA9548A module, eight 2.2 kΩ I²C pull-ups, a 10 kΩ pull-up that keeps CAN TX recessive while the ESP32 resets, a 1N5819 in series with the 5 V input, and screw terminals for the 5 V supply, the CAN transceiver, the servo bus adapter and the three joint encoders.
- **Off the board**: the CAN transceiver module, the buck converter and all 12 V and 24 V distribution stay on the electronics plate.
- **Tolerant footprints**: the second row of each module is drawn at every spacing found on the common clones (22.86, 25.4 and 27.94 mm for the ESP32; 17.78 and 20.32 mm for the TCA9548A).
- **Generated by scripts**: schematic, footprints, placement and routing are written by the Python scripts in `electronics/pcb/`. The export script refuses to produce Gerbers unless the design-rule check reports zero violations and the board matches the schematic, and `controle_liaisons.py` recomputes the connections from the copper geometry alone and compares them with `electronics/WIRING.md`.
- **Status**: assembled, wired and in service since 2026-12-12 (CAN, I²C at 400 kHz and the servo bus all working).

Design decisions, review results and what remains to check on the bench: `electronics/PCB_HANDOFF_2026-11-20.md` (French).

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>React + three.js"] -- WebSocket --> S["PC server (Python, FastAPI)<br/>planner · kinematics · collision check<br/>50 Hz setpoint generator"]
    S -- "USB serial" --> E["ESP32 on the carrier board<br/>firmware/"]
    S -. "same protocol" .-> F["Simulated arm<br/>faux_bras.py"]
    E -- CAN --> M["3 × MKS closed-loop steppers<br/>J1 · J2 · J3"]
    E -- I2C --> A["3 × AS5600 joint encoders"]
    E -- "serial bus" --> V["3 × ST3215 servos<br/>J4 · J5 · J6"]
```

Control is a cascade with three layers:

1. **PC, 50 Hz.** Plans the trajectory (joint moves and straight lines, blended and smoothed with limited acceleration) and sends timestamped setpoints for the stepper axes and the wrist every 20 ms.
2. **ESP32, 50 Hz.** Buffers the setpoints, replays them 100 ms later with interpolation so USB jitter disappears, and sends each motor a position target and a speed (feed-forward plus proportional tracking). On J1–J3 a slow integral term trims the motor target against the joint encoder, which compensates backlash.
3. **Motor drivers.** Their own position and current loops.

The firmware also accepts simple blocking commands (`bouge`, `jog`, `etat`, `diag`) used by the command-line tools.

| Component | Path | Stack |
|---|---|---|
| Firmware (all six axes, encoders) | `firmware/` | C++, Arduino on ESP32, PlatformIO |
| Web app server | `webapp/serveur/` | Python, FastAPI, NumPy, SciPy |
| Web app interface | `webapp/interface/` | TypeScript, React, three.js |
| Command-line tools | `tools/` | Python, pyserial |
| Kinematics (forward and inverse) | `tools/cinematique.py` | Python, no dependency |

## Try it without hardware

The simulator needs only Python 3 with `fastapi`, `uvicorn` (with WebSocket support), `numpy` and `scipy`. The interface is already built.

```bash
git clone https://github.com/Jiibben/6DOF_ROBOTIC_ARM.git
cd 6DOF_ROBOTIC_ARM
pip install fastapi "uvicorn[standard]" numpy scipy
python3 webapp/lancer.py
```

Open <http://127.0.0.1:8770>. The app starts connected to the simulated arm:

1. Click **Activer**.
2. Tab **Séquences**, then **Jouer** on `carre_3_cotes` or `demo_lignes`.
3. Tab **Outil** for straight-line moves, or drag the orange ball at the tool tip in the 3D view.

Node.js is only needed to modify the interface (`cd webapp/interface && npm install && npm run build`).

## Running the real arm

Read `GUIDE_UTILISATION.md` first (French): start-up, safety rules, zeros, limits and known issues. The tools that talk to the boards also need `pyserial`. In short:

```bash
python3 tools/bras.py diag                         # self-test of all axes, nothing moves
python3 tools/bras.py bouge 15 15 20 30 30 30      # six joint angles, in degrees
python3 tools/jog.py J2                            # arrow-key jogging; sets zeros and limits
python3 tools/balayage_encodeurs.py --verifie      # calibration sweep: plan only, nothing moves
python3 webapp/lancer.py --reel                    # web app, then "Bras réel" in the page
```

Building the firmware: `platformio run -d firmware`. Cut the 24 V and the 12 V before flashing.

The arm has no brakes. Cutting the 24 V or pressing the emergency stop lets the shoulder and elbow drop: support the arm first.

## The web app

<p align="center">
  <img src="docs/media/webapp_joints.png" alt="Joint control tab" width="49%">
  <img src="docs/media/webapp_tool.png" alt="Tool tab during a straight-line square" width="49%">
</p>

- **Articulations**: one slider and two jog buttons per joint, with the limits read from the boards.
- **Outil**: tool position, Cartesian jog in world or tool frame, "go to point" in a straight line or in joint space with a preview, and ready-made straight-line figures.
- **Séquences**: saved poses and `sequences/*.seq` files, with preview before playing.
- **Bottom bar**: speed override that also acts mid-trajectory, pause and resume, soft stop along the path, and `STOP`.
- **3D view**: white arm = measured pose, translucent blue arm = target, orange line = path travelled, dashed blue = planned path.

The browser is only a client. Limits, minimum height and collisions are checked by the server, then again by the boards.

## Safety model

Safety does not depend on the PC software being right.

- **Limits live in the firmware.** Every target is checked on the board against learned joint limits; no script can disable them.
- **A powered motor is always held.** The firmware never releases a motor on its own, neither at start-up nor on error. It stops and holds.
- **Nothing moves before a successful self-test** and an explicit command.
- **Streaming mode stops by itself** if the setpoint and the joint encoder drift apart by more than 5°, if motor and encoder diverge, if a board or sensor stops answering, or if the PC is silent for 0.4 s.
- **Three checks on the PC before anything is sent**: joint limits (the tightest of learned limit, model range and a CAD-derived ceiling), minimum height, and mesh-based collision detection.
- **A person stays in the loop.** Any motion needs the operator next to the arm with the emergency stop in reach.

Details: `GUIDE_UTILISATION.md` section 2 and `webapp/LISEZ_MOI.md` section 9.

## Calibration and measured behaviour

Every number below was measured on the real arm and comes from a file in this repository. The tables describe the arm in November; the changes of December follow each of them. What was not measured is listed at the end.

### Transmission and encoders

`tools/balayage_encodeurs.py` drives each stepper axis across its whole range in small steps, in both directions, and records motor position against joint encoder. Results of the sweep of 2026-11-24 (`logs/balayage_encodeurs/`):

| Axis | Range swept | Backlash | Encoder accuracy (linear trend removed) | Gear ratio seen by the encoder |
|---|---|---|---|---|
| J1 | −97.0° to +105.6° | 1.73° mean (0.97° to 2.10° along the travel) | 0.71° worst, 0.31° RMS | 36.22 (design 36.25) |
| J2 | −84.5° to +84.6° | about 3°, seen as a step when the arm crosses vertical | about 0.9° worst | not conclusive |
| J3 | −121.1° to +117.4° | 0.22° mean (0.03° to 0.48°) | 0.91° worst, 0.40° RMS | 36.06 (design 36) |

- **Gear ratios**: the design values of J1 and J3 are confirmed to better than 0.2 %.
- **J1 backlash is probably in its gearbox.** Belt tension and pulleys were checked by hand and look sound; the remaining suspect is the 10:1 gearbox of the NEMA 17.
- **J2 reads differently.** Gravity keeps its backlash on one side, so it shows as a step at vertical instead of a difference between directions. During the sweep the shoulder also slipped once by 9.6° under load at 55°, with the motor holding: the slip is between motor and joint. Belt and pulleys were inspected afterwards and look sound; see below for what happened next.
- **Magnet distance** (AS5600 automatic gain, 0 to 128, correct between 40 and 90): J1 5 and J2 7, both too close and still to be moved back; J3 72 after its magnet was moved on 2026-11-24. That move came after the sweep, so the J3 line above has not been remeasured.

**December 2026** (`A_FAIRE.md`, sweeps of 2026-12-13):

- **Encoder correction table** (J1 and J3, one point every 5°). On J3, with the table active, worst-case encoder error went from 0.93° to 0.06° and RMS error from 0.60° to 0.02°. J1 has a table but no validation sweep yet, and the table is still off by default in the firmware. This is the accuracy of one joint encoder against its motor, not of the tool.
- **J2 slipped again**, by up to 46.6° on 2026-12-15: the printed clamp collars could not hold the smooth shaft by friction. The author has since repaired the joint (December 2026); no sweep has been recorded after the repair.
- **J2 backlash** is about 3.5°, held on one side by gravity.

### Streaming mode

Reference run: `sequences/demo_lignes.seq` at half speed, from the telemetry and the per-cycle firmware diagnostics of 2026-11-24 and 25 (`JOURNAL_2026-11-24_25.md`).

| Quantity | Measured |
|---|---|
| PC setpoint period | 20.0 ms, 99th percentile 20.6 ms |
| Board cycle time | 11 ms on the main board, 2 ms on the servo board |
| Playback delay | 100 ms; 80, 100 and 120 ms give the same line quality |
| Tracking error | under 1° on every axis during `carre_3_cotes` |
| J1, arm stretched, 3 to 6.5°/s | oscillates at 6.5 to 7 Hz: 0.06° to 0.13° at the joint encoder, about half of that at the motor. Absent with the arm vertical; unchanged from 1600 to 3000 mA |
| J1 after a change of direction | lags by 0.3° to 0.55° for 2 to 3 s while the backlash is taken up |
| J2 at a reversal, full speed only | jumps by up to 1.4° against the setpoint |
| J5 / J6 real stops per pass | 8 to 14 / 25 to 30 with the factory position gain; 0 to 6 / 0 to 3 after raising it (Kp 64 on J5, 96 on J6) |
| Servo board at 50 Hz, after the fix | no stop of 80 ms or more and no failed read in 5826 cycles |

Seen from the tool, through the kinematic model: the J1 oscillation is about ±0.55 mm of ripple along the line at half speed and ±1 mm at full speed; the J1 lag after a reversal is 2.6 to 3.3 mm at one corner, the largest error of each pass; the J2 jump dropped the tool by 13.5 mm once.

A "real stop" is a reading frozen for at least 80 ms while the setpoint of that axis moves faster than 3°/s. Below that speed a frozen reading is only the sensor resolution (0.088° per step on the servos).

**December 2026** (measurements in `A_FAIRE.md`):

| Change | Before | After |
|---|---|---|
| J1 ripple, arm stretched, 5.5°/s (driver Kd 270 → 750) | 0.072° | 0.018° |
| Same, 11°/s | 0.072° | 0.028° |
| J1 peak error at a change of direction (backlash compensation) | 0.83° | 0.30° |
| J4 mean lag at 75 % speed (servo target 130 ms ahead) | 2.24° | 0.87° |

### Limits in force

Speeds are deliberately capped: 18.9°/s on J1, 4.85°/s on J2, 23.7°/s on J3 and 58°/s on the wrist (`webapp/serveur/reglages.py`). J3 has not been tried at its full cap, nor the wrist at full speed. J2 fell under load at 150 rpm during bring-up, which is why it is the slowest axis.

### Not measured yet

- **Position of the tool in space.** The millimetre figures above are joint readings passed through the kinematic model. Nothing external (ruler, dial gauge, camera) has checked the model against the arm, so there is no absolute accuracy or repeatability figure.
- **Payload**, and the behaviour of the arm when power is cut on purpose.
- **J2 after its repair**: limits and encoder sweep still to be redone.
- **J2 and J3 at the level of the J1 analysis**: at half speed their ripple is at the noise floor of the sensors.

## Tests

```bash
python3 -m unittest discover -s tools -p "test_*.py"          # 59 tests
python3 -m unittest discover -s webapp/tests -t webapp        # 46 tests, about a minute
```

None of them needs hardware. They cover the kinematics (forward/inverse round trip on 2000 random poses, singularities), the planner (straightness of lines, blending, speed and acceleration limits), the sequence parser, the server driving the simulated arm in real time, the serial link through a pseudo-terminal, the collision detector (checked against a collision map computed independently from the CAD) and the calibration sweep on a simulated arm with known backlash.

The tests prove the software is consistent with itself and with the CAD. They do not prove the model matches the physical arm; that is what the bench checks in the guides are for.

## Repository layout

```
6DOF_ROBOTIC_ARM/
├── README.md                 this file
├── CLAUDE.md                 entry point for the AI agent: loads the project rules
├── LICENSE                   MIT (code) · LICENSE-CC-BY-4.0.txt (everything else)
├── GUIDE_UTILISATION.md      user guide (FR): start-up, commands, zeros, limits, known issues
├── NOTES_RAPPORT.md          technical notes for the report (FR): control law, design choices
├── JOURNAL_2026-11-17_18.md  bring-up journal (FR), including the mistakes made
├── JOURNAL_2026-11-24_25.md  journal of the jitter investigation in streaming mode (FR)
├── A_FAIRE.md                the project to-do list (FR)
├── BOM.md                    bill of materials, generated from the Google Sheet
├── firmware/                 the ESP32: J1–J3 over CAN, J4–J6 servos, AS5600 encoders, streaming mode
├── firmware_servos/          former separate servo board (no longer used)
├── tools/                    PC tools: bras.py, jog.py, commande.py, cinematique.py,
│                             balayage_encodeurs.py, tests, update_bom.py,
│                             diagnostic_flux/ (scripts of the jitter investigation)
├── webapp/                   browser app: serveur/ (Python), interface/ (React),
│                             modele/ (CAD meshes), tests/ — see webapp/LISEZ_MOI.md
├── sequences/  poses/        motion sequences and saved poses
├── electronics/              WIRING.md, schematic source and renders,
│                             pcb/ (carrier board: KiCad project, generator scripts, Gerbers)
├── mechanics/                ASSEMBLY_GUIDE.md, 3D-print STL, laser-cut DXF, print tracking
├── bringup/                  the small programs used to bring up each subsystem in turn
├── docs/media/               pictures and video used in this README
├── logs/                     calibration reports and early command logs
├── LLM_HANDOFF_firmware/     rules and context given to the AI agent, session handoff notes
├── .claude/skills/           seven written procedures for the AI agent (flashing, zeros,
│                             sweep, streaming trials, board, end of session, to-do list)
└── software/                 research notes; an archived earlier design that was not built
```

## Status and known limitations

Working today:

- All six axes move under closed-loop control, from the command line and from the web app.
- Streaming mode, straight lines and blended sequences run on the real arm.
- Simulator, planner, collision detection and calibration sweep, all covered by tests.

Main open points:

- **J2 needs re-checking after its repair**: joint limits and encoder sweep.
- **A wrist servo parked next to its 0/4095 wrap-around can turn on its own at start-up** (seen on J6, 2026-12-15). Keep the wrist away from that position until the firmware is fixed.
- **Zeros are set by eye**; calibration against known points is still to be done.
- **No brakes, no gripper yet.**

The to-do list is `A_FAIRE.md`. The full list of known issues, with dates, is in `GUIDE_UTILISATION.md` ("Limites connues") and `webapp/LISEZ_MOI.md`.

## How AI was used

The software in this project was built with an AI coding agent as an engineering collaborator, and it is documented as such.

**Who did what**

- **The author**: concept, mechanical design in Fusion, sourcing, printing, assembly, wiring, every decision, and every test on the physical arm. Zeros, limits and motion directions were set or confirmed by hand and by eye.
- **Claude Code** (Anthropic's coding agent): most of the code in this repository — the firmware, the PC tools, the web app, the tests — and the first draft of the documentation, written and revised in conversation with the author. Commits made this way carry a `Co-Authored-By` line.

**How it was kept under engineering control**

- **Written rules the agent must follow** (`LLM_HANDOFF_firmware/CLAUDE.md`, loaded at the start of every session): no motion without an explicit request, the author present with the emergency stop in reach, power off before flashing, never release a motor without a per-axis order, ask rather than guess.
- **Verified versus assumed is tracked everywhere.** Each guide states what was tried on the arm, what was only tried in simulation, and what is still a hypothesis.
- **Hardware-free verification first.** A simulated arm behind the real serial protocol and 105 automated tests let code be exercised before it reaches a motor.
- **Safety is not delegated to generated code.** Limits and stops are enforced in the firmware, and the operator holds the emergency stop.
- **Handoff notes between sessions** (`LLM_HANDOFF_firmware/`), plus a dated journal that records mistakes as well as results.

**The workflows that were set up**

| Workflow | What the agent does | What keeps it honest |
|---|---|---|
| **Logs written for analysis** | The web app records one line per 20 ms cycle (setpoint, measured angle and error of the six axes), the firmwares add one diagnostic line per cycle (motor side against joint encoder), and every serial exchange and stop cause goes to a dated log. One day of tests is over 100 MB. The agent does not read it: it writes a small script that reduces a time window to a few numbers (ripple, real stops, lag, dominant frequency). | The scripts are in `tools/diagnostic_flux/`, so any figure can be recomputed. Each figure is compared with what the operator saw on the arm. |
| **Scripted trials on the real arm** | Test scripts drive the web app through the same WebSocket as the browser: connect, enable, play a reference sequence, disable. They stop at the first error message. | The operator starts every trial and holds the emergency stop. One change per flash, two passes per setting, and a difference under 15 % between two settings is treated as noise. |
| **Calibration sweep** | One command produces a report, the raw measurements and a summary that the next run is compared with, which answers "is it better since I moved the magnet?". | The zero is checked by eye before any sweep; the script stops on a slip or an unexpected reading. |
| **Circuit board from scripts** | Schematic, footprints and routing are generated, then checked three ways: design rules, comparison with the schematic, and connections recomputed from the copper alone against the wiring document. Five review agents with separate briefs (connections, pinouts, mechanics, electrical, fabrication) read the result. | The independent check was run on deliberately broken copies of the board to prove that it catches faults. The parts were placed on a 1:1 print by the author before ordering. |
| **Delegated reading and review** | Bulk reading of documents and logs goes to a smaller model; reviews go to agents that get the files, not the expected conclusion. | Their reports are treated as data: figures are spot-checked against the source before being reused, as was done for the numbers in this README. |
| **Written procedures** | Seven procedures in `.claude/skills/` are loaded when the matching task comes up: flashing a board, redoing zeros and limits, the encoder sweep, a streaming trial, regenerating the board, closing a session, the to-do list. | Most were written after the incident they prevent, and say why. |
| **Memory between sessions** | Handoff notes, a to-do list (`A_FAIRE.md`) read before answering "what is left", and dated journals. | The journals record what failed, including the agent's own mistakes. |

**What this looked like in practice**

- The AI wrote a calibration sweep and launched it after a zero that the encoders reported as perfect. The author saw the arm was not straight and stopped it: the shoulder zero was 25° off. The fix was procedural as much as technical: the script gained a "go to zero and wait" mode, and the agent procedure now requires a visual check before any sweep.
- A wrist servo could only bend 30° one way. Telemetry and the servo's register map pointed to its counting range rather than the mechanics; the author approved an untested recentring command, it was tried on one servo with torque off, then applied to the other two.
- When the author reported jitter, the answer came from recorded telemetry rather than guesswork. The telemetry cleared the PC (20.0 ms period), the playback delay and two of the three stepper axes, and isolated a 6.5 to 7 Hz oscillation of the base. It was traced to the inner loop of the motor driver and cut by 60 to 75 % on 2026-12-13.
- The agent's first measure of "stops" counted the resolution of the sensor at low speed, and an evening of conclusions about two axes was wrong because of it. The metric was redefined, the earlier runs were recomputed, and the retraction is written in the journal. A fix that looked good on the average error (it reduced the mean gap) had in fact raised the stops of one wrist axis from 8 to 36 per pass; it was disabled.

The takeaway is not that an AI built a robot. It is that one student could cover mechanics, electronics, embedded control, a web application and calibration tooling in one semester by directing an AI agent, checking its work against the hardware, and keeping the responsibility for every physical decision.

## Documentation map

| Document | Language | Content |
|---|---|---|
| `GUIDE_UTILISATION.md` | FR | User guide: start-up, safety, tools, firmware commands, current zeros and limits, known issues |
| `webapp/LISEZ_MOI.md` | FR | Web app: usage, first run on the real arm, 3D model, limits and collisions, internals |
| `NOTES_RAPPORT.md` | FR | Control law of the streaming mode and other technical notes for the report |
| `mechanics/ASSEMBLY_GUIDE.md` | FR | Assembly order, fasteners, inserts |
| `electronics/WIRING.md` | EN | Netlist, wiring review, bring-up checklist |
| `LLM_HANDOFF_firmware/FIRMWARE_PLAN.md` | FR | Detailed firmware plan and bring-up measurements |
| `electronics/PCB_HANDOFF_2026-11-20.md` | FR | Carrier board: requirements, decisions, versions, review results |
| `JOURNAL_2026-11-17_18.md` | FR | Bring-up journal |
| `JOURNAL_2026-11-24_25.md` | FR | Jitter investigation in streaming mode: measurements, what was tried, where to resume |
| `A_FAIRE.md` | FR | To-do list, kept current after each session |
| `BOM.md` | EN | Bill of materials (edit the Google Sheet, then `python tools/update_bom.py`) |

Keeping things current:

- **Schematic**: edit `electronics/robot_schematic.py`, then run it (`pip install schemdraw matplotlib`).
- **Carrier board**: in `electronics/pcb/`, run `generer_schema.py`, `generer_empreintes.py`, `generer_pcb.py`, then `exporter_fabrication.py` (needs KiCad 9 and its `kicad-cli`). The first three overwrite their outputs: do not rerun them after editing the board by hand in KiCad. The two pictures in `docs/media/` are cropped copies of the `carte_porteuse_apercu_*.png` renders.
- **Mechanics**: STL and DXF files are exported from the Fusion models named at the top of `mechanics/ASSEMBLY_GUIDE.md`.
- **3D model of the web app**: one STL per link in `webapp/modele/maillages/`, declared in `webapp/modele/apparence.json`.

## Reuse and licence

Another student can start from the simulator in five minutes, read the two French guides, and reuse the firmwares with the same boards. The values that depend on one particular arm (zeros, limits, magnet positions) are stored on the boards and listed in `GUIDE_UTILISATION.md` section 6; they must be redone on any other build.

Everything here can be reused with credit:

- **Code** (`firmware/`, `firmware_servos/`, `tools/`, `webapp/`, `bringup/`, and the scripts elsewhere): MIT licence, see `LICENSE`.
- **Everything else** (CAD exports in `mechanics/` and `webapp/modele/maillages/`, schematics, the carrier board design files and Gerbers, guides, pictures and video): Creative Commons Attribution 4.0, see `LICENSE-CC-BY-4.0.txt`.

Third-party libraries bundled in the built interface (React, three.js and others) keep their own licences.

Author: [Jiibben](https://github.com/Jiibben) — EPFL, bachelor semester 5.
