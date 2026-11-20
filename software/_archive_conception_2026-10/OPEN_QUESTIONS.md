# Open questions, unverified facts, bench tests

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: Q3 lengths and Q15 channel mapping.

## 1. Decisions needed from you

| # | Question | Why it matters | Default if undecided |
|---|---|---|---|
| Q1 | **Is the wrist spherical?** Do the J4/J5/J6 axes meet at a point (KINEMATICS §2 step 2)? | Chooses closed-form vs numerical IK as the primary solver | Numerical IK (works either way), closed form added later |
| Q2 | **Who exports the URDF**: fusion2urdf add-in, or hand-written from measurements? | Both work; the add-in needs every link as a Fusion component | Hand-written from the §2 measurements, checked against CAD |
| Q3 | **Reach and link lengths** (from CAD) | Sets the mm targets in REQ-P03/P04 and the Cartesian speed limits | **Decided 2026-10-27: biceps 200 mm, forearm 200 mm, wrist 100 mm, reach ≈ 500 mm (CAD values measured later: 200.0 / 236.5 / 100.7 mm, reach ≈ 537 mm).** REQ-P03 tool repeatability set to 2 mm; one AS5600 LSB at the tool ≈ 0.77 mm; 60°/s on J1 ≈ 0.52 m/s tip speed |
| Q4 | **Teleop input device** for the first version: gamepad, 3D mouse, keyboard, or a leader arm? | Determines `arm/teleop` first implementation | Gamepad (cheapest, well supported) |
| Q5 | **J1 encoder**: the mechanical guide models AS5600s only on J2 and J3 and lists J1 as "to add"; the electrical design and these specs assume three. | Without it J1 needs a homing switch or a power-on homing move | **Implied decided 2026-10-27** ("no limit switch, dual encoder for homing and limits"): add the J1 bracket; an AS5600 and TCA channel 0 are already there. Confirm, and add the bracket to the mechanical guide |
| Q6 | **Stall / position-deviation protection on J2 and J3** (Makerbase 88H / 9DH): on trigger the driver *releases the shaft*, and the arm falls. Options: (a) leave both off and rely on the current limit `Ma` plus the host's 39H monitoring; (b) enable with a wide window and accept the drop; (c) add a mechanical brake or counterbalance later. | Safety and hardware wear | (a) for bring-up, with the host stopping motion on 39H error growth |
| Q7 | **Hold policy on host loss** per fault class: hold (default) vs torque-off | REQ-S02 behaviour | Hold for all classes except over-temperature |
| Q8 | **Tool / gripper**: is a 7th actuator planned (the BOM has a spare ST3215)? | Adds a bus ID, a TCP definition and a gripper API | Not in v1; the API reserves a `tool` channel |
| Q9 | **ESP32 variant**: WROOM-32 DevKitC with a CP2102/CH340 bridge (assumed), or would you switch to an ESP32-S3 with native USB-CDC for lower serial latency? | USB latency (TEST T2) and GPIO16/17 availability | Keep the WROOM; measure T2 first |
| Q10 | **How much of "the movement controller" is the ESP32?** (A) clamp-only I/O bridge, host streams 100 Hz and any USB hiccup reaches the motors; (B) ESP32 keeps a **timestamped setpoint queue** (host sends 2–4 ticks ahead, ESP32 plays it on its own clock, linear interpolation between points, hold on underflow); (C) ESP32 interpolates sparse **waypoints** itself (cubic/quintic, host sends 10–20 Hz). | B removes USB jitter from motion with ~50 lines of C++; C moves trajectory timing into C++ where it is slow to iterate and Ruckig does not fit the ESP32 (software double precision). Affects SETPOINT fields, firmware `core`, host lookahead. | **Decided 2026-10-27: B.** Written into ARCHITECTURE §1/§4 and SOFTWARE_STRUCTURE §2.4; A and C stay possible behind the same `sample()` call |
| Q11 | **Web UI stack**: (a) FastAPI + Vite/React/TypeScript (typed from OpenAPI, uPlot for 100 Hz plots); (b) NiceGUI (pure Python, same FastAPI, slower plots); (c) no web UI, rerun viewer + CLI only. | Determines `web/`, the plot capability (REQ-U05) and how much JS tooling you accept | **Decided 2026-10-27: (a)** FastAPI + Vite/React/TypeScript; the daemon API would be the same for (b) |
| Q12 | **Process model**: one daemon `armd` owns the serial port and scripts use `Arm.connect()` (default), or scripts always run in-process with `Arm.local()` and the UI is optional inside the same process? | Two processes cannot share the port; the daemon model gives the UI, CLI and scripts one arbiter and one log | **Decided 2026-10-27: daemon** `armd` owns the port; `Arm.local()` kept for sim, tests and scripts run without the UI |
| Q13 | **Live plots**: in the web UI (uPlot) with rerun kept for offline MCAP analysis, or rerun only? | rerun is excellent for post-analysis but does not give you buttons next to the plot during a calibration step | **both**: uPlot live in the UI, rerun from MCAP files |
| Q14 | **J1 / J3 driver assignment** (gap G1): the mechanical guide has J1 = NEMA17 (SERVO42D) and J3 = NEMA23 (SERVO57D); WIRING, the schematic and the software README have J1 = 57D, J3 = 42D. Which is built? | Sets per-channel current limits (57D 5.2 A / 42D 3 A), `hardVer` expected in the 40H self-test, and the CAN termination DIP location | **Decided 2026-10-27: J1 = SERVO42D (NEMA17), J2 = SERVO57D, J3 = SERVO57D.** WIRING.md, `robot_schematic.py` and the software README updated accordingly |
| Q15 | **TCA9548A channel ↔ joint mapping** (gap G5): not written anywhere. | Needed in `channels.cpp` and `joints.yaml` | **As built 2026-11-17: ch5 = J1, ch6 = J2, ch7 = J3** |
| Q16 | **Three nets missing from the schematic** (gap G19): E-stop / rail observation (REQ-S07), TCA9548A RESET, status LED. Proposal: GPIO34 ← +24V_SW divider (e.g. 100 k / 12 k → 2.6 V at 24 V), GPIO35 ← +12V_SW divider (100 k / 33 k → 3.0 V at 12 V), GPIO27 → TCA RESET (10 k pull-up), GPIO2 = on-board LED. GPIO34/35 are input-only ADC1 pins. Optional: an INA226 on TCA9548A channel 3 for +12 V rail current and voltage (12 V budget check of 2026-10-27: 3 servos ≈ 8.3 A worst case, 4 servos 11 A, 5 servos 13.7 A against F2 7.5 A and PSU 12.5 A; typical < 3 A; F2 → 10 A with 4+ servos, separate 1 A fuse for the buck). | Without a rail sense the firmware cannot distinguish "E-stop pressed" from "all nodes died" | Adopt the proposal; add to WIRING §2 and `robot_schematic.py` |
| Q17 | **Teleop input path**: gamepad read by the daemon (pygame/evdev, lowest latency) or by the browser (Gamepad API over `/ws/control`)? | Browser path is zero-install but adds a WS hop and tab focus issues | **daemon** for the real teleop (REQ-P06); browser gamepad as a P3 convenience on the Jog page |
| Q19 | **J5 wrist servo upgrade for a 2 kg payload** (REQ-P08). Same-bus options: (a) STS3250 + 1.5:1 stage on J5 (≈ 7 N·m at the joint, ±143° servo travel for ±95°; same 45.2 × 24.7 × 35 mm dual-shaft body as the ST3215 per reseller data, 74.5 g vs 55 g, rated 16 kg·cm continuous, spline/horn and hole pattern to confirm on the datasheet); (b) dual ST3215 on J5 using the BOM spare (paired channel in firmware: command both IDs, read one, fault on mismatch); (c) SM8512BL brushless (≈ 8.5 N·m, bigger housing, check stall current vs F2 and the adapter); (d) keep ST3215 and limit the wrist payload to ≈ 0.5–0.8 kg. All share the Feetech protocol: firmware change is a model entry, plus the pairing logic for (b). (e) keep the ST3215 and add a **2:1 printed belt/gear stage on J5**, J5 limited to ±85° so the servo stays in one turn (≈ 5.5 N·m stall, ≈ 1.9 N·m continuous at the joint); (f) = (b) + 1.5:1 stage for real margin. Availability check 2026-10-27: STS3250 has no Swiss seller; OpenELab (DE) at 75.85 € plus import; ST3215 is 26 CHF at bastelgarage.ch. | Payload, knuckle design, 12 V budget | **Decided 2026-10-27: keep the ST3215 for now; a STS3250 may replace it on J5 later as a drop-in (same body, same bus).** Software: `model` is a per-channel field in `joints.yaml` / `servo_params.yaml` (stall current, load and current scales, acc unit from T7); the swap is a config change plus a T7 re-run. Continuous wrist payload stays ≈ 0.5–0.8 kg until then (REQ-P08) |
| Q18 | **Front-end 3D view** (REQ-U10): three.js + urdf-loader in the web UI, or only MuJoCo's own viewer / rerun? | three.js needs the meshes exported as glTF/STL next to the URDF | P3; decide when the URDF exists (Q2) |

## 2. Facts the research could not verify (do not build on them until checked)

| # | Claim | Status | How to settle |
|---|---|---|---|
| U1 | AS5600 register map, filter settling times, AGC range at 3.3 V, magnet field window 30–90 mT, "up to 1 MHz" I²C | mirrors only; the ams DS000365 PDF was not reachable | Download DS000365 from ams-osram.com and tick each item in ENCODERS §3 |
| U2 | ST3215 acceleration unit (≈ 100 steps/s² per LSB), goal-time semantics, behaviour on a new goal mid-move, SYNC READ support, present-load scale | third-party tables + SDK source | TEST T7 |
| U3 | Makerbase direction sign conventions (command bit vs 31H vs 32H contradict each other in the manual); whether 31H's multi-turn count resets at power-on; whether `8C` and other config writes persist; `84H` encoding of 256 microsteps; `95H`/`9DH` threshold units | manual self-contradictory or silent | TEST T4 |
| U4 | Makerbase per-command reply latency and the maximum sustainable command rate | not in the manual | TEST T1 |
| U5 | Waveshare Bus Servo Adapter (A): does it merge TX/RX to the servo single wire on-board (no RTS needed), and what is its current limit? | not on the wiki | TEST T5 (scope the data line) |
| U6 | USB-serial round-trip latency of the DevKit's CP2102/CH340 at 921600 | no published figure | TEST T2 |
| U7 | Backlash of the salvaged MG17 / EG23 / PLE23 gearboxes and of the GT2/HTD3M belt stages | no datasheet found | TEST T8 |
| U8 | LeRobot's ST3215 settings (Acceleration = 254, P = 16) | from memory of their source | read `lerobot/motors/feetech` |
| U9 | Library API names: roboticstoolbox `ikine_LM`, Ruckig Python classes, TOPP-RA canonical repo | likely right, unverified | check at adoption, pin versions |
| U10 | FreeRTOS tick jitter on ESP32 under bus load | no sourced figure | TEST T1 |

## 3. Bench tests (in order; each produces a file in `calibration/` or `docs/`)

| ID | Test | Needs | Settles | Output |
|---|---|---|---|---|
| T1 | ESP32 timing: run the 100 Hz tick with all three buses active for 10 min; log tick start deltas and per-bus transaction times (min/max/p99) | ESP32 + all devices powered, no motion | REQ-P01, U4, U10, ARCHITECTURE §2.3 budget | `docs/bench/T1_timing.md` |
| T2 | Host ↔ ESP32 round trip: echo 105-byte frames at 921600, 10 000 cycles; also at 2 Mbaud | ESP32 only | REQ-P02, U6, Q9 | `docs/bench/T2_serial.md` |
| T3 | Dense stream vs sparse waypoints on one Makerbase joint and one servo: command the same jerk-limited profile both ways; compare tracking error and smoothness (AS5600 / servo position vs profile) | one stepper joint, one servo, arm unloaded | MOTION_CONTROL §1 choice, lookahead L | `docs/bench/T3_streaming.md` |
| T4 | Makerbase conventions: for each driver, +1000 counts via F5 → sign of 31H and 32H, and physical direction; power-cycle → 31H value; `8C` persistence; auto-report 01H stability at 10 ms; reply latency | drivers on bench, motors free | U3, U4 | `calibration/joints.yaml` (signs), `docs/bench/T4_mks.md` |
| T5 | Servo bus: scope TX/RX and the servo data line while sending PING; confirm no RTS needed and the "TX-TX, RX-RX" mapping; measure SYNC WRITE + 3 reads cycle time | adapter + 1–3 servos | U5, ARCHITECTURE §2.4 | `docs/bench/T5_servobus.md` |
| T6 | Hold under gravity: with the arm assembled, hold J2/J3 at 5 poses for 10 min each; log 39H error, current, driver temperature; find the `Ma` that holds with margin | full arm, E-stop in reach | MOTION_CONTROL §2.6, Q6 | `calibration/mks_current.yaml` |
| T7 | ST3215 characterisation: step responses for acc ∈ {0, 20, 34, 100, 254} and speeds; measure the real acc unit; re-target mid-move; SYNC READ support; load scale | servos on bench | U2, U8, MOTION_CONTROL §3 | `calibration/servo_params.yaml`, `docs/bench/T7_st3215.md` |
| T8 | Dual-encoder sweeps per joint (ENCODERS §5.3 and §6.2): forward/backward, eccentricity map, backlash b, compliance; then the slow-trim stability test | full arm, calibrated magnets | REQ-F08, REQ-P03, U7, thresholds in ENCODERS §8 | `calibration/as5600_Jn.yaml`, `calibration/backlash.yaml` |
| T9 | Synchronisation: straight Cartesian line at 50 mm/s; compare CAN-joint vs servo-joint tracking lag; set per-family lookahead | full arm, kinematics done | MOTION_CONTROL §4, REQ-P04 | `docs/bench/T9_sync.md` |
| T10 | Kinematic calibration: 20+ poses touching a fixed point; fit link parameters; measure path error before/after | full arm, pointed tool | REQ-P04, ENCODERS §7 | `urdf/arm.urdf` (updated), `docs/bench/T10_kincal.md` |

## 4. Suggested implementation order (after the tests that gate each step)

0. `protocol/messages.yaml` + generators; `AGENTS.md`; repo skeleton with CI (ruff, mypy, import-linter, pytest, PlatformIO native tests).
1. Firmware skeleton: tasks, serial protocol, state machine, heartbeat, setpoint queue, FEEDBACK with raw device data; host `proto` + `transport` + `bridge` + `MockTransport`; `armd` with `/api/info`, `/api/state`, `/ws/telemetry` and the Overview page against `SimBackend` (a kinematics-free stub sim is enough here). (gates: T1, T2)
2. Device drivers: CAN (F5 stream, 31H), servo bus (SYNC WRITE, reads), I²C encoders; RAW passthrough; `procedures` T4/T5 run from the CLI. (gates: T4, T5)
3. `arm/model`: units, calibration files, boot-time absolute position; `Jog` source + Jog page + Plots page; first joint-space moves in slow mode with Ruckig. (gates: T3, T6)
4. Encoder calibration and backlash tooling (T8) as procedures with the Calibration page; logging to MCAP; Faults and Config pages; rerun export.
5. URDF, FK/IK, Cartesian paths (TOPP-RA), teleop with a gamepad; Poses page; Replay page. (gates: T9)
6. MuJoCo simulation backend, kinematic calibration (T10), 3D page, research extras (dynamics, datasets, leader arm).

## 5. Inconsistencies found in the documents (review of 2026-10-27)

To fix in the named files; none blocks the software structure.

| # | Where | Issue | Proposed fix |
|---|---|---|---|
| G1 | ASSEMBLY §1 vs WIRING §2.2 / schematic / software README | J1 and J3 driver models swapped between mechanical and electrical files | fixed per Q14: electrical files now say J1 = 42D, J3 = 57D |
| G2 | ASSEMBLY §1 vs everything else | 2 vs 3 AS5600 (J1 missing) | Q5 |
| G3 | BOM vs WIRING §4.3 | 3× 57D + 3× 42D bought, 2 + 1 used; spares not listed as such | mark spares in BOM/WIRING §4.4 |
| G4 | BOM vs ASSEMBLY | belt lengths (113T/106T vs 107T/125T), missing 20T HTD3M pulley with 14 mm bore, bearing counts | reconcile the BOM after Q14 |
| G5 | nowhere | TCA9548A channel ↔ joint mapping | Q15 |
| G6 | ARCHITECTURE §2.4 vs research firmware §3.1 | servo bus "no RTS" stated as design while U5 is open | keep as [M]; `ISerialPort` has an optional direction pin so T5 can go either way |
| G8 | KINEMATICS §2 vs research kinematics §1.2 | spherical-wrist tolerance 0.2 mm vs 0.1 mm | use 0.2 mm (printed parts), fix the research note |
| G9 | WIRING §2.6 vs research mks §10 | 57D termination DIP: SW1 pin 1 vs pin 2 | check the board silkscreen before wiring |
| G11 | software README vs ARCHITECTURE §3.1 | host layout differed (`api/` missing, `driver/`) | fixed: both now point to SOFTWARE_STRUCTURE.md |
| G12 | research kinematics §4.6 | says the MKS manual was not retrieved; mks_can.md read V1.0.9 | add a one-line note at the top of kinematics_motion.md |
| G13 | ENCODERS §1 | MT6816 multi-turn reset at power-on tagged [V], only inferred | retag [D]; T4 settles it |
| G14 | MOTION_CONTROL §2.3 table | `acc` values 245/250/245 are a 1× margin, the formula says 2× | fixed in MOTION_CONTROL: 251 / 254 / 251 |
| G15 | MOTION_CONTROL §3.2 | ST3215 `acc ≈ 34` is 1× for 300°/s², not 2× | fixed in MOTION_CONTROL: ≈ 68 (unit unconfirmed, T7) |
| G16 | REQ-F03 | rests on Q5 (J1 encoder) and on the unconfirmed ST3215 power-cycle behaviour | Q5 implied decided (J1 AS5600 fitted); ST3215 behaviour gated by T7; procedure in HOMING_AND_LIMITS.md |
| G17 | ARCHITECTURE §4 | state commands, type codes, CRC parameters, `i48` ambiguity, counter sizes were missing | fixed in ARCHITECTURE §4 |
| G18 | REQ-S02 vs research firmware | heartbeat 200 ms vs "100–200 ms" | 200 ms everywhere |
| G19 | WIRING netlist / schematic | no GPIO for rail sense, TCA RESET, LED | Q16 |
| G20 | BOM | buck converter, WAGO blocks, capacitor link missing | add to BOM |
| G21 | BOM | subtotals add to 488.35, total says 486.35; PSU rows labelled 10 A; ST-Link listed for an ESP32 | correct the BOM |
