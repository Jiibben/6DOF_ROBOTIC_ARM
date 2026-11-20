# Software — specification set

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: J2 ratio and link lengths.

Status: **specification only, no implementation yet** (2026-10-27).
These documents define what the software must do, how it is structured, and
which facts are verified versus still open. Read them in this order:

| Doc | What it answers |
|---|---|
| [REQUIREMENTS.md](REQUIREMENTS.md) | What must the system do, how well, and under which constraints (numbered REQ-ids) |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Laptop ↔ ESP32 split, tasks, timing, serial protocol, safety state machine, process model |
| [SOFTWARE_STRUCTURE.md](SOFTWARE_STRUCTURE.md) | Modules on both sides, who depends on whom, the interfaces that make it pluggable, pin and channel tables, test plan per module, rules for AI-generated code |
| [WEBAPP.md](WEBAPP.md) | The local web UI for debug, control, calibration and replay: pages, API, safety behaviour, stack |
| [HOMING_AND_LIMITS.md](HOMING_AND_LIMITS.md) | No limit switches: absolute position at boot from the encoders, the three limit layers, the zeroing and limit-discovery procedures |
| [BRINGUP.md](BRINGUP.md) | The step-by-step test ladder from laptop-only tests to the full arm, with the command and pass criterion of every step |
| [MOTION_CONTROL.md](MOTION_CONTROL.md) | How the Makerbase CAN drivers and the ST3215 servos are driven for smooth, synchronised motion, with exact units |
| [ENCODERS_AND_CALIBRATION.md](ENCODERS_AND_CALIBRATION.md) | The dual-encoder concept, AS5600 setup, eccentricity calibration, backlash measurement and compensation, belt-slip detection |
| [KINEMATICS.md](KINEMATICS.md) | Robot model (URDF), what to measure in Fusion, FK/IK choice, trajectory generation per use case |
| [CODING_GUIDELINES.md](CODING_GUIDELINES.md) | Practices for firmware and host code on a robot arm |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Decisions still needed from you, facts not yet verified, and the bench tests that settle them |
| [research/](research/) | The five sourced research notes the specs were built from (appendix; every number there is tagged with its confidence) |

## Decisions already taken (from your answers)

1. **Architecture**: Python on the laptop owns kinematics, trajectories, calibration and UI. The ESP32 is a deterministic I/O bridge (CAN, servo bus, encoders, E-stop state) over USB serial at 100 Hz. No ROS; the robot model is kept as a standard URDF so ROS 2/MoveIt can be added later without rework.
2. **Languages**: C++ (ESP-IDF via PlatformIO) on the ESP32, Python 3.11+ on the laptop.
3. **Use cases, all in scope**: pick-and-place to taught/computed poses, smooth Cartesian paths, teleoperation, and a research platform (logging, simulation, dynamics, learning). The specs prioritise them in that order for bring-up.
4. **Wrist**: to be checked in Fusion (KINEMATICS.md §2 tells you exactly how). Both the closed-form and the numerical IK paths are specified.
5. **Code will be largely AI-generated**, so the structure is cut into small modules behind hand-written interfaces, with a layer rule enforced in CI and tests as the contract (REQ-M01…M07, SOFTWARE_STRUCTURE.md §6).
6. **A local web app** on the laptop is part of the deliverable: debug, control, calibration wizards, plots, replay (WEBAPP.md, REQ-U01…U14).

7. **ESP32 = real-time executor with a timestamped setpoint queue** (Q10-B): the laptop plans, the ESP32 plays setpoints on its own clock and clamps.
8. **Web stack**: FastAPI inside the daemon, Vite + React + TypeScript front-end (Q11).
9. **Process model**: one daemon `armd` owns the serial port; scripts connect to it or run `Arm.local()` for sim/tests (Q12).
10. **Drivers**: J1 = SERVO42D (NEMA17), J2 and J3 = SERVO57D (NEMA23) (Q14).
11. **No limit switches**: position at boot and joint limits come from the AS5600 output encoders (all three, incl. J1) and the ST3215 encoders; limits discovered once by procedure, enforced in three layers (HOMING_AND_LIMITS.md).
12. **Gear ratios are data**: each reduction stage is listed per joint in `calibration/joints.yaml` (SOFTWARE_STRUCTURE.md §7); the model derives counts per degree from them.
13. **Geometry** (Q3): biceps 200.0 mm, forearm 236.5 mm, wrist 100.7 mm, reach ≈ 537 mm (CAD values; the October estimate was 200 / 200 / 100). Tool repeatability target 2 mm. Payload: 2 kg is fine for J1–J3, the J5 servo limits continuous wrist payload to ≈ 0.5–0.8 kg (REQ-P08).
14. **Wrist servos**: ST3215 kept for now; a STS3250 may replace J5 later as a drop-in (Q19). The servo model is a per-channel config field so the swap needs no code change.

Still pending (OPEN_QUESTIONS.md): Q1–Q9, Q13 (plots), Q15 (TCA channel map),
Q16 (three missing GPIO nets), Q17 (teleop input path), Q18 (3D view).

## Reading the confidence tags

Facts in these documents carry one of:

- **[V]** verified in a primary source (manual, datasheet, library source) during the research;
- **[D]** derived by arithmetic from verified facts and the arm's own ratios;
- **[M]** background knowledge, not verified in this pass — check before relying on it;
- **[TEST]** must be settled on the bench (listed in OPEN_QUESTIONS.md).

Where a number is unverified the spec says so instead of guessing.

## Hardware this software targets

| Item | Detail |
|---|---|
| Controller | ESP32-WROOM-32 DevKitC, 38-pin, USB-serial bridge |
| J1–J3 | Makerbase MKS SERVO42D on J1 (NEMA 17), SERVO57D on J2 and J3 (NEMA 23), CAN IDs 1/2/3 at 500 kbit/s, firmware ≥ V1.0.9 |
| J4–J6 | Feetech ST3215 (12 V, 30 kg·cm) on one half-duplex bus via Waveshare Bus Servo Adapter (A), 1 Mbit/s |
| Joint encoders | 3× AS5600 (12-bit, I²C) on the J1–J3 output axes, through a TCA9548A |
| Ratios (motor → joint) | J1 36.25 : 1 · J2 88.33 : 1 (53-tooth pulley) · J3 36 : 1 (see ENCODERS §2 for the exact derivation) |
| Joint limits (from the mechanical guide) | J1 ±170° · J2 ±100° · J3 ±130° · J4 ±180° · J5 ±95° · J6 ±180° |
| Electrical | see `../electronics/WIRING.md` |

## Suggested repository layout once implementation starts

```
software/
├── protocol/        messages.yaml (single source) + generators (C++, Python, TS)
├── firmware/        PlatformIO project, ESP-IDF (C++17)
│   ├── components/  proto · core · hal · dev_mks · dev_sts · dev_as5600 · app
│   └── test/        native unit tests (protocol, clamps, state machine, device codecs)
├── host/            Python package "arm" (uv / pyproject), layered L0…L5
│   ├── arm/         proto · transport · calibration · model · bridge · kinematics ·
│   │                trajectory · logging · sim · backends · control · teleop ·
│   │                procedures · runtime · api · daemon · cli
│   └── tests/
├── web/             Vite + TypeScript front-end served by armd
├── calibration/     versioned YAML: zero offsets, AS5600 maps, backlash tables (committed)
├── urdf/            arm.urdf + meshes (exported from Fusion)
├── docs/            bench results and these files
└── AGENTS.md        context for AI-assisted coding sessions
```

Full detail: SOFTWARE_STRUCTURE.md §1.
