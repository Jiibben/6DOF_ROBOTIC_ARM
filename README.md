# 6-DOF Robot Arm

A desktop six-axis robot arm built from scratch as an EPFL bachelor semester project (BA5): mechanics, electronics, two firmwares, PC tools and a browser-based controller with a live 3D twin.

Three closed-loop steppers drive the base, shoulder and elbow over CAN; three serial bus servos drive the wrist. A PC plans smooth trajectories and streams setpoints at 50 Hz; the boards follow them and enforce every safety limit themselves.

<p align="center">
  <img src="docs/media/arm_square_sequence.gif" alt="The arm tracing three sides of a square around its base" height="420">
  &nbsp;
  <img src="docs/media/webapp_sequence.png" alt="Web app: 3D view of the arm during the same sequence" height="420">
</p>

<p align="center"><em>Left: the real arm playing <code>sequences/carre_3_cotes.seq</code> (2× speed; <a href="docs/media/arm_square_sequence_2026-11-24.mp4">full video</a>). Right: the same sequence in the web app's simulator.</em></p>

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
- [Reuse](#reuse)

## What it does

- **Joint control**: sliders and hold-to-jog buttons for each of the six axes.
- **Straight-line tool moves**: inverse kinematics keeps the tool orientation while the flange follows a line, at a chosen speed in mm/s.
- **Sequences**: text files mixing joint moves, straight lines and pauses, blended without stopping between steps.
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

- **Geometry**: shoulder 243 mm above the base, then links of 200, 236.5 and 100.7 mm; 537 mm from shoulder to flange when stretched.
- **Controllers**: an ESP32 DevKit (CAN bus, three AS5600 encoders through a TCA9548A multiplexer) and a Waveshare "Servo Driver with ESP32" (servo bus). Both are coordinated by the PC over USB.
- **Power**: 24 V for the steppers, 12 V for the servos and logic, fuses and an emergency stop on both rails.
- **Structure**: PETG printed parts, laser-cut aluminium plates, aluminium profile base. The CAD is done in Autodesk Fusion; STL and DXF exports are in `mechanics/`.
- **Parts list**: `BOM.md`. Several motors and gearboxes were salvaged from an older arm.

<p align="center">
  <img src="docs/media/arm_photo.jpg" alt="The arm on its bench next to the laptop running the web app" height="380">
  &nbsp;
  <img src="electronics/robot_schematic.png" alt="Wiring schematic" height="380">
</p>

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>React + three.js"] -- WebSocket --> S["PC server (Python, FastAPI)<br/>planner · kinematics · collision check<br/>50 Hz setpoint generator"]
    S -- "USB serial" --> E["ESP32 main board<br/>firmware/"]
    S -- "USB serial" --> W["Waveshare servo board<br/>firmware_servos/"]
    S -. "same protocol" .-> F["Simulated arm<br/>faux_bras.py"]
    E -- CAN --> M["3 × MKS closed-loop steppers<br/>J1 · J2 · J3"]
    E -- I2C --> A["3 × AS5600 joint encoders"]
    W -- "serial bus" --> V["3 × ST3215 servos<br/>J4 · J5 · J6"]
```

Control is a cascade with three layers:

1. **PC, 50 Hz.** Plans the trajectory (joint moves and straight lines, blended and smoothed with limited acceleration) and sends one timestamped setpoint to each board every 20 ms.
2. **Boards, 50 Hz.** Buffer the setpoints, replay them 120 ms later with interpolation so USB jitter disappears, and send each motor a position target and a speed (feed-forward plus proportional tracking). On J1–J3 a slow integral term trims the motor target against the joint encoder, which compensates backlash.
3. **Motor drivers.** Their own position and current loops.

The same firmwares also accept simple blocking commands (`bouge`, `jog`, `etat`, `diag`) used by the command-line tools.

| Component | Path | Stack |
|---|---|---|
| Main firmware (J1–J3, encoders) | `firmware/` | C++, Arduino on ESP32, PlatformIO |
| Servo firmware (J4–J6) | `firmware_servos/` | C++, Arduino on ESP32, PlatformIO |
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
python3 tools/bras.py diag                         # self-test of both boards, nothing moves
python3 tools/bras.py bouge 15 15 20 30 30 30      # six joint angles, in degrees
python3 tools/jog.py J2                            # arrow-key jogging; sets zeros and limits
python3 tools/balayage_encodeurs.py --verifie      # calibration sweep: plan only, nothing moves
python3 webapp/lancer.py --reel                    # web app, then "Bras réel" in the page
```

Building the firmwares: `platformio run -d firmware` and `platformio run -d firmware_servos`. Cut the 24 V and the 12 V before flashing.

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

`tools/balayage_encodeurs.py` drives each stepper axis across its whole range in small steps, in both directions, and records motor position against joint encoder. Results of the sweep of 2026-11-24 (`logs/balayage_encodeurs/`):

| Axis | Range swept | Backlash | Encoder accuracy (linear trend removed) | Gear ratio seen by the encoder |
|---|---|---|---|---|
| J1 | −97.0° to +105.6° | 1.73° mean | 0.71° worst, 0.31° RMS | 36.22 (design 36.25) |
| J2 | −84.5° to +84.6° | about 3°, seen when the arm crosses vertical | about 0.9° worst | not conclusive |
| J3 | −121.1° to +117.4° | 0.22° mean | 0.91° worst, 0.40° RMS | 36.06 (design 36) |

In streaming mode on the real arm, every axis followed its setpoint within 1° during the sequence shown above.

Speeds are deliberately capped for now: about 10°/s on J1 and J3, 4°/s on J2, 35°/s on the wrist.

## Tests

```bash
python3 -m unittest discover -s tools -p "test_*.py"          # 46 tests, a few seconds
python3 -m unittest discover -s webapp/tests -t webapp        # 35 tests, about a minute
```

None of them needs hardware. They cover the kinematics (forward/inverse round trip on 2000 random poses, singularities), the planner (straightness of lines, blending, speed and acceleration limits), the sequence parser, the server driving the simulated arm in real time, the serial link through a pseudo-terminal, the collision detector (checked against a collision map computed independently from the CAD) and the calibration sweep on a simulated arm with known backlash.

The tests prove the software is consistent with itself and with the CAD. They do not prove the model matches the physical arm; that is what the bench checks in the guides are for.

## Repository layout

```
6DOF_ROBOTIC_ARM/
├── README.md                 this file
├── GUIDE_UTILISATION.md      user guide (FR): start-up, commands, zeros, limits, known issues
├── NOTES_RAPPORT.md          technical notes for the report (FR): control law, design choices
├── JOURNAL_2026-11-17_18.md  bring-up journal (FR), including the mistakes made
├── BOM.md                    bill of materials, generated from the Google Sheet
├── firmware/                 main ESP32: J1–J3 over CAN, AS5600 encoders, streaming mode
├── firmware_servos/          Waveshare board: J4–J6 servos, streaming mode
├── tools/                    PC tools: bras.py, jog.py, commande.py, cinematique.py,
│                             balayage_encodeurs.py, tests, update_bom.py
├── webapp/                   browser app: serveur/ (Python), interface/ (React),
│                             modele/ (CAD meshes), tests/ — see webapp/LISEZ_MOI.md
├── sequences/  poses/        motion sequences and saved poses
├── electronics/              WIRING.md, schematic source and renders
├── mechanics/                ASSEMBLY_GUIDE.md, 3D-print STL, laser-cut DXF, print tracking
├── bringup/                  the small programs used to bring up each subsystem in turn
├── docs/media/               pictures and video used in this README
├── logs/                     calibration reports and early command logs
├── LLM_HANDOFF_firmware/     rules and context given to the AI agents, session handoff notes
├── .claude/skills/           reusable agent procedure for the encoder calibration sweep
└── software/                 research notes; an archived earlier design that was not built
```

## Status and known limitations

Working today:

- All six axes move under closed-loop control, from the command line and from the web app.
- Streaming mode, straight lines and blended sequences run on the real arm.
- Simulator, planner, collision detection and calibration sweep, all covered by tests.

Open points, stated as they are:

- **The kinematic model is only partly verified on the arm.** Link lengths come from the CAD. The rotation direction of J5 was corrected against the real arm; J6 is being confirmed and J4 has not been checked. Straight lines are therefore not yet guaranteed straight.
- **Motion is not smooth enough at low speed.** The wrist servos advance in small steps when asked for a few degrees per second. Firmware tuning is pending.
- **J2 slipped once under load** during the calibration sweep (9.6° with the motor holding). Belt tension and pulley set screws are to be checked. J2 also has about 3° of backlash.
- **The AS5600 magnets are currently too close** to the sensors (very low automatic gain). Shorter magnet holders are being printed.
- **Joint limits of J2 need re-learning** after its zero was corrected by 25°.
- **No brakes, no gripper yet.**

The full list, with dates, is in `GUIDE_UTILISATION.md` ("Limites connues") and `webapp/LISEZ_MOI.md`.

## How AI was used

This project was built with AI coding agents as engineering collaborators, and it is documented as such.

**Who did what**

- **The author**: concept, mechanical design in Fusion, sourcing, printing, assembly, wiring, every decision, and every test on the physical arm. Zeros, limits and motion directions were set or confirmed by hand and by eye.
- **Claude Code** (Anthropic's coding agent): most of the code in this repository — both firmwares, the PC tools, the web app, the tests — and the first draft of the documentation, written and revised in conversation with the author. Commits made this way carry a `Co-Authored-By` line.
- **A second agent operating Autodesk Fusion**, under the author's direction: CAD edits, STL/DXF exports and the per-link meshes used by the 3D view.

**How it was kept under engineering control**

- **Written rules the agents must follow** (`LLM_HANDOFF_firmware/CLAUDE.md`): no motion without an explicit request, the author present with the emergency stop in reach, power off before flashing, never release a motor without a per-axis order, ask rather than guess.
- **Verified versus assumed is tracked everywhere.** Each guide states what was tried on the arm, what was only tried in simulation, and what is still a hypothesis.
- **Hardware-free verification first.** A simulated arm behind the real serial protocol and 81 automated tests let code be exercised before it reaches a motor.
- **Safety is not delegated to generated code.** Limits and stops are enforced in the firmware, and the operator holds the emergency stop.
- **Handoff notes between sessions and between agents** (`LLM_HANDOFF_firmware/MISES_A_JOUR_COWORK/`), plus a dated journal that records mistakes as well as results.

**What this looked like in practice**

- The AI wrote a calibration sweep and launched it after a zero that the encoders reported as perfect. The author saw the arm was not straight and stopped it: the shoulder zero was 25° off. The fix was procedural as much as technical: the script gained a "go to zero and wait" mode, and the agent procedure now requires a visual check before any sweep.
- A wrist servo could only bend 30° one way. Telemetry and the servo's register map pointed to its counting range rather than the mechanics; the author approved an untested recentring command, it was tried on one servo with torque off, then applied to the other two.
- When the author reported jitter, the answer came from recorded telemetry rather than guesswork, and the README above says the issue is still open.

The takeaway is not that an AI built a robot. It is that one student could cover mechanics, electronics, embedded control, a web application and calibration tooling in one semester by directing agents, checking their work against the hardware, and keeping the responsibility for every physical decision.

## Documentation map

| Document | Language | Content |
|---|---|---|
| `GUIDE_UTILISATION.md` | FR | User guide: start-up, safety, tools, firmware commands, current zeros and limits, known issues |
| `webapp/LISEZ_MOI.md` | FR | Web app: usage, first run on the real arm, 3D model, limits and collisions, internals |
| `NOTES_RAPPORT.md` | FR | Control law of the streaming mode and other technical notes for the report |
| `mechanics/ASSEMBLY_GUIDE.md` | FR | Assembly order, fasteners, inserts |
| `electronics/WIRING.md` | EN | Netlist, wiring review, bring-up checklist |
| `LLM_HANDOFF_firmware/FIRMWARE_PLAN.md` | FR | Detailed firmware plan and bring-up measurements |
| `JOURNAL_2026-11-17_18.md` | FR | Bring-up journal |
| `BOM.md` | EN | Bill of materials (edit the Google Sheet, then `python tools/update_bom.py`) |

Keeping things current:

- **Schematic**: edit `electronics/robot_schematic.py`, then run it (`pip install schemdraw matplotlib`).
- **Mechanics**: STL and DXF files are exported from the Fusion models named at the top of `mechanics/ASSEMBLY_GUIDE.md`.
- **3D model of the web app**: one STL per link in `webapp/modele/maillages/`, declared in `webapp/modele/apparence.json`.

## Reuse

Another student can start from the simulator in five minutes, read the two French guides, and reuse the firmwares with the same boards. The values that depend on one particular arm (zeros, limits, magnet positions) are stored on the boards and listed in `GUIDE_UTILISATION.md` section 6; they must be redone on any other build.

No licence file has been added yet, so default copyright applies: ask the author before reusing substantial parts.

Author: [Jiibben](https://github.com/Jiibben) — EPFL, bachelor semester 5.
