# Requirements

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: link lengths from the CAD.

Numbered so later documents, tests and commits can reference them.
Priority: **P1** needed for first motion, **P2** needed for the four use cases,
**P3** research extensions.

## 1. Functional

| ID | P | Requirement |
|---|---|---|
| REQ-F01 | P1 | The host can enable, disable and controlled-stop all six joints, and read their state, through one Python API (the `Arm` facade, REQ-I06). |
| REQ-F02 | P1 | The host can command a joint-space target (6 angles) and have the arm reach it with a jerk-limited, time-synchronised motion: all joints start and stop together. |
| REQ-F03 | P1 | At power-up the joint positions of J1–J3 are known absolutely from the AS5600 encoders (all three fitted, Q5), without any homing motion or limit switch; J4–J6 are absolute from the ST3215's own encoders. The boot sequence of HOMING_AND_LIMITS §2 runs again after every actuator power loss (E-stop), since the Makerbase count restarts. |
| REQ-F04 | P2 | The host can command a Cartesian tool pose (position + orientation) and the arm reaches it (inverse kinematics, branch selection respecting joint limits). |
| REQ-F05 | P2 | The host can execute a Cartesian path (straight lines, arcs, splines, from a file or generated) at a commanded tool speed, with the tool staying on the path within the accuracy of REQ-P03. |
| REQ-F06 | P2 | The host can stream joint or Cartesian targets at 50–100 Hz from an input device (gamepad, 3D mouse, keyboard, later a leader arm) with the motion staying inside the kinematic limits at all times. |
| REQ-F07 | P2 | Taught poses can be recorded (incl. by moving J4–J6 by hand with torque off) and replayed. |
| REQ-F08 | P2 | Backlash of J1–J3 is measured with the dual encoders and compensated in the command so that the joint, not just the motor, reaches the target. |
| REQ-F09 | P2 | Every control tick is logged (setpoints, all encoder readings, servo loads, state, timestamps, sequence numbers) to a self-describing file (MCAP), and a live plot is available. |
| REQ-F10 | P2 | The same `Arm` API runs against a simulator (MuJoCo or PyBullet, loaded from the URDF) with no code change in the user's script. |
| REQ-F11 | P3 | The AS5600 readings can optionally close a slow outer position loop (trim) on J1–J3, selectable per joint. |
| REQ-F12 | P3 | Dynamics model (masses, inertias) from the URDF with gravity-torque computation per pose, used for logging/analysis and later for feed-forward. |
| REQ-F13 | P3 | Leader-follower teleoperation with a second arm or a leader built from spare ST3215 servos. |

## 2. Performance

Targets are for the real arm after calibration. Link lengths (Q3): biceps 200.0 mm, forearm 236.5 mm, wrist 100.7 mm, reach ≈ 537 mm (CAD values; the October estimate was 200 / 200 / 100).

| ID | P | Requirement | Rationale |
|---|---|---|---|
| REQ-P01 | P1 | Control tick 100 Hz (10 ms) on the ESP32; jitter at the tick start < 500 µs p99; no tick skipped under full bus load. | Research note firmware §1.4; measured, not assumed. |
| REQ-P02 | P1 | End-to-end latency host setpoint → driver command ≤ 15 ms; feedback age at the host ≤ 15 ms. | 921600 baud, 100 Hz; firmware §5.3. |
| REQ-P03 | P2 | Joint repeatability J1–J3 ≤ 0.2° at the joint output (≈ 2 AS5600 LSB) after backlash compensation; J4–J6 ≤ 0.1° (1 servo step). Tool repeatability ≤ 2 mm at full reach (0.2° over 0.5 m = 1.7 mm). | AS5600 0.088°/LSB [V]; ST3215 0.088°/step [V]; one LSB at the tool ≈ 0.77 mm [D]. |
| REQ-P08 | P2 | Payload: 2 kg at the tool is carried by J1–J3 at full REQ-P07 limits (J2 margin ≈ 1.5× at the 2 A starting current, ≈ 2× at rated current [D]). The ST3215 on J5 cannot hold 2 kg horizontally at 0.1 m continuously (2.0 N·m vs ≈ 1 N·m continuous [M]); the continuous wrist payload is ≈ 0.5–0.8 kg unless J5 is upgraded. A payload value per request or in the daemon config scales speed and acceleration down and sets the J5 load alarm. | Torque estimates of 2026-10-27, masses assumed (upper arm 1.5 kg, forearm 1.0 kg, wrist 0.8 kg, gripper 0.3 kg); confirm by weighing. |
| REQ-P04 | P2 | Cartesian path tracking error (straight line, 50 mm/s) ≤ 2 mm before kinematic calibration, ≤ 1 mm after. | Typical for printed arms; research note kinematics §8 [M]. |
| REQ-P05 | P2 | No visible stepping or hunting at any commanded speed from 0.5°/s to the joint maximum; acceleration continuous (jerk-limited profiles). | Use-case "smooth paths". |
| REQ-P06 | P2 | Teleop: input-to-motion latency ≤ 50 ms excluding the driver's own ramp; input filtered so encoder quantisation does not reach the joints. | kinematics §5.2. |
| REQ-P07 | P1 | Joint speed limits (initial, conservative): J1–J3 ≤ 60°/s, J4–J6 ≤ 90°/s; acceleration ≤ 300°/s²; raised only after bench validation. Hardware ceilings: J1 496°/s, J2 257°/s, J3 500°/s at 3000 RPM [D]; ST3215 ≈ 270°/s [V]. | MOTION_CONTROL §2.3. |

## 3. Safety

The hardware E-stop (two NC poles) is the safety function; everything below is engineering practice on top of it, not a safety rating.

| ID | P | Requirement |
|---|---|---|
| REQ-S01 | P1 | The ESP32 enforces per-joint soft limits (inside the mechanical stops), velocity, acceleration and per-tick step clamps in device units, independent of the host. A violated hard limit → FAULT. |
| REQ-S02 | P1 | Heartbeat: if the host is silent for 200 ms the ESP32 performs a controlled stop (decelerate, then hold) and enters FAULT. The Makerbase heartbeat watchdog (98H) is set as a second layer, to a value > 5 ticks. |
| REQ-S03 | P1 | State machine BOOT → IDLE → READY → ACTIVE, plus FAULT and ESTOP. ESTOP is latched: motion never resumes automatically when actuator power returns; it needs the E-stop released, an explicit operator clear and a passed self-test. |
| REQ-S04 | P1 | Motion always starts from the *measured* position, never from the last commanded one. |
| REQ-S05 | P1 | A "slow mode" (10 % of REQ-P07 limits) is the default after boot and after any fault; full limits need an explicit call. |
| REQ-S06 | P1 | Loss of a CAN node, a servo, or an encoder is detected within 3 ticks and reported; the control loop never blocks on a missing device. |
| REQ-S07 | P2 | The firmware observes the E-stop state (switched rail through a divider/opto) and logs every transition with a timestamp. |
| REQ-S08 | P2 | Stall / position-deviation protection on J2 and J3 must not silently release the shaft under gravity load without the host being told; configuration is explicit (OPEN_QUESTIONS Q6). |
| REQ-S09 | P1 | Every fault carries a code, a timestamp, the joint, and the last 1 s of tick data (ring buffer) for post-mortem. |
| REQ-S10 | P1 | No limit switches. Joint limits are enforced in three layers (HOMING_AND_LIMITS §3): planner clamps in SI; ESP32 motor-count window with per-tick step cap, measured position beyond the window + hard margin → FAULT; and on J1–J3 the AS5600 reading must stay inside its calibrated arc, otherwise FAULT. Limits are discovered once by procedure P-LIMITS and verified by P-LIMITS-CHECK before any full-speed motion. |

## 4. Interfaces

| ID | P | Requirement |
|---|---|---|
| REQ-I01 | P1 | Host ↔ ESP32: binary frames, COBS-framed, CRC-32 (IEEE), versioned header (version, type, seq, timestamp). Message types: SETPOINT, FEEDBACK, CONFIG, COMMAND, ACK, HEARTBEAT, FAULT, LOG, INFO_REQ/INFO, RAW_REQ/RAW_RSP (ARCHITECTURE §4), all generated from `protocol/messages.yaml`. |
| REQ-I06 | P1 | Scripts, the CLI and the web UI all go through one `Arm` facade (`arm/api`); it has an in-process form (`Arm.local(backend)`) and a remote form (`Arm.connect(url)`) with the same methods, so a script written against the daemon also runs standalone and in simulation. |
| REQ-I07 | P2 | A device passthrough (RAW_REQ/RAW_RSP) lets host procedures talk to one MKS node or one ST3215 register directly, only in IDLE/READY, every frame logged; bench tests and calibration never need special firmware builds. |
| REQ-I02 | P1 | The ESP32 works in device units (motor counts, servo steps, encoder LSB); the host works in SI (rad, rad/s, m). Conversion and calibration live in one place: `arm/model`. |
| REQ-I03 | P1 | Calibration data (zero offsets, directions, ratios, AS5600 correction maps, backlash tables) are versioned YAML files with a schema and a hash; the host refuses to run on a hash mismatch with the ESP32's CONFIG ack. |
| REQ-I04 | P2 | URDF of the arm is the single source of the geometry for kinematics, simulation and visualisation. |
| REQ-I05 | P2 | Log files are MCAP with one schema per message type and a run-metadata record (firmware version, config hash, calibration version). |

## 5. Development process

| ID | P | Requirement |
|---|---|---|
| REQ-D01 | P1 | Protocol codec, clamps, unit conversions and the state machine are testable on the laptop without hardware (firmware `test/` with PlatformIO native; host `pytest`). |
| REQ-D02 | P1 | A mock bridge replays recorded FEEDBACK streams so host code can be developed without the arm. |
| REQ-D03 | P1 | Every trajectory is run in simulation before it runs on hardware (CI check on the planner output against limits). |
| REQ-D04 | P2 | Bench-test checklist in OPEN_QUESTIONS §3 is executed and its results written into `calibration/` and `docs/` before P2 features are built on them. |
| REQ-D05 | P1 | Every bench test and calibration step is a `Procedure` object (steps, prompts, outputs) runnable from the CLI and from the web UI, writing its result file itself; no one-off notebooks. |
| REQ-D06 | P1 | Bring-up follows the staged ladder in BRINGUP.md: each stage names its hardware, command and pass criterion; no stage starts before the previous one passes; the commands named there are the acceptance interface of the implementation. |

## 6. Web UI (debug and control, WEBAPP.md)

The UI is a client of the daemon API. It never owns a control loop or a limit.

| ID | P | Requirement |
|---|---|---|
| REQ-U01 | P1 | A local web app served by `armd` shows live state at ≥ 20 Hz: state machine, faults, mode, motion owner, per-joint position/target/error in SI and raw device values, AS5600 raw/AGC/status, servo load/temp/voltage, node presence, E-stop and rail status, bus and serial error counters. |
| REQ-U02 | P1 | Enable, disable, clear fault, self-test, slow ⇄ full mode (with confirmation) and a software STOP (controlled stop) are available from the UI; every command is refused with the state-machine reason when not allowed, and the reason is displayed verbatim. |
| REQ-U03 | P1 | Per-joint jog: step moves and hold-to-move continuous jog, speed capped by the current mode, torque on/off per ST3215 for hand teaching, go-to joint pose. Cartesian jog once kinematics exist (P2). |
| REQ-U04 | P2 | Pose library: teach, name, move-to, delete, sequence editor (poses, dwell, speed) with run/pause/stop, YAML import/export (REQ-F07). |
| REQ-U05 | P1 | Live plots of any telemetry field: multi-pane, pause, zoom, cursor values, presets (tracking error, encoder Δ, servo load, tick jitter), CSV export of the visible window. |
| REQ-U06 | P2 | Calibration and bench procedures run from the UI as step-by-step wizards with live acquisition plots, fit residuals and a save-to-`calibration/` step (REQ-D05). |
| REQ-U07 | P2 | Fault inspector: list with code, text, joint and time; state-transition timeline; firmware LOG and host log tail; download of the 1 s pre-fault ring buffer (REQ-S09). |
| REQ-U08 | P2 | Config page: firmware version/build hash, protocol version, config-hash match, calibration versions, per-joint limits/ratios/signs, backend and serial port; CONFIG re-send only in IDLE. |
| REQ-U09 | P2 | MCAP replay in the same UI through `ReplayBackend`: scrubber, play/pause/speed, jump to fault; all pages work read-only. |
| REQ-U10 | P3 | 3D view from the URDF with live pose, target ghost and TCP frame. |
| REQ-U11 | P1 | The UI uses only the daemon API, which uses only the `Arm` facade (REQ-I06). No UI code path reaches the bridge, the serial port or device units. |
| REQ-U12 | P1 | Continuous jog and teleop from the browser carry a client heartbeat (≤ 100 ms); the daemon replaces the source with `Hold` and performs a controlled stop within 200 ms of the last message. |
| REQ-U13 | P1 | The daemon binds `127.0.0.1` by default; binding another interface is an explicit flag with a printed warning. No credentials are stored in v1. |
| REQ-U14 | P1 | The whole UI works unchanged against `armd --backend sim` and `--backend replay`, so UI development never needs the arm. |

## 7. Modularity (SOFTWARE_STRUCTURE.md)

Most code will be generated with AI assistance; these rules are what keep it coherent.

| ID | P | Requirement |
|---|---|---|
| REQ-M01 | P1 | Host code is layered (L0 proto … L5 daemon/cli); a module imports only from the same or a lower layer; enforced by `import-linter` in CI. Firmware components have the dependency graph of SOFTWARE_STRUCTURE §2.1 and `proto`, `core` and all device codecs build natively without ESP-IDF. |
| REQ-M02 | P1 | Hardware and I/O are behind interfaces: `Transport`, `Backend`, `MotionSource`, `InputSource`, `Procedure` on the host; `IActuatorChannel`, `ISensorChannel`, `ICanPort`, `ISerialPort`, `II2cPort` in the firmware. Every interface has at least one fake used in tests. |
| REQ-M03 | P1 | The firmware control tick iterates over a channel table and never names a joint; adding an actuator (the gripper) is one table row, one `joints.yaml` entry and a CONFIG change, with `MAX_CHANNELS = 8`. |
| REQ-M04 | P1 | `protocol/messages.yaml` is the single source of frames, enums and fault codes; it generates the C++ header, the Python module and the TypeScript enums; a change bumps the version and regenerates all three in one commit. |
| REQ-M05 | P1 | Behaviour is configured by data (YAML with pydantic schemas: joints, limits, calibration, daemon settings), not by editing code; no hard-coded joint count on the host. |
| REQ-M06 | P2 | Each module has a header docstring stating purpose, public interface, dependencies and the REQ-ids it implements; files stay under ~400 lines; `AGENTS.md` at the software root gives every coding session the same context. |
| REQ-M07 | P2 | Each module is usable alone with its fakes (bridge with `MockTransport`, control loop with `SimBackend`, UI with the sim daemon); no module needs the full stack to be exercised. |
