# Architecture

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: I²C speed. Note also that the built system has two boards and never releases a powered motor by itself (holding rule, `FIRMWARE_PLAN.md` §23), unlike the torque-off fallbacks described here.

## 1. The split

```
┌──────────────────── browser (web UI, WEBAPP.md) ─────────────┐
│ overview · jog · poses · plots · calibration · faults · replay│
└──────────────── HTTP + WebSocket, 127.0.0.1 ─────────────────┘
┌──────────────────── laptop: armd (Python 3.11+) ─────────────┐
│ daemon API ── Arm facade ── scripts / CLI / teleop input      │
│ runtime: arbiter ── control loop ── motion sources            │
│ kinematics (URDF) ── trajectory (Ruckig/TOPP-RA) ── procedures│
│ model: SI units, calibration, backlash comp, AS5600 maps      │
│ backend: Serial ── SETPOINT @100 Hz ──► ◄── FEEDBACK @100 Hz  │
│          Sim (MuJoCo) · Replay (MCAP)       logging (MCAP)    │
└──────────────── USB serial, COBS+CRC32, 921600 ──────────────┘
┌──────────────────── ESP32 (ESP-IDF, C++) ────────────────────┐
│ safety task (1 ms)  ── state machine, E-stop, heartbeat       │
│ control tick (10 ms) ── setpoint queue [Q10], clamps, dispatch│
│ CAN task ── 3× Makerbase (F5 stream, 31H reads)               │
│ servo task ── 3× ST3215 (SYNC WRITE, reads)                   │
│ I²C task ── TCA9548A + 3× AS5600                              │
│ serial RX/TX tasks (core 0)                                   │
└───────────────────────────────────────────────────────────────┘
```

Why this split: the laptop has the compute and the libraries (kinematics,
trajectories, logging); the ESP32 has deterministic timing and the three
buses. The ESP32 never needs to know what a joint *is*, only how far each
device may move per tick and where its limits are, which the host sends in
CONFIG. All calibration stays on the host in versioned files (REQ-I02/I03).

How far the ESP32 goes towards being "the motion controller" was decided on
2026-10-27 (OPEN_QUESTIONS Q10, option B): a **timestamped setpoint queue**
on the ESP32. The host sends points 2–4 ticks ahead, the ESP32 plays them on
its own clock and interpolates linearly between them, so USB jitter never
reaches the motors. The trajectory *shape* stays on the laptop. The module
cut in SOFTWARE_STRUCTURE.md keeps this choice inside firmware `core`.

Not chosen, and why:
- *Everything on the ESP32*: no room to iterate on IK/trajectories, poor debugging, no logging to speak of.
- *Laptop driving the buses directly* (the LeRobot way): works for Feetech-only arms, but CAN from a laptop needs an adapter and the timing of three buses from Python is not deterministic.
- *ROS 2*: adds plumbing, not determinism; the bottleneck is the drivers' internal ramps (MOTION_CONTROL §1). The URDF stays ROS-compatible.

## 2. Firmware (ESP32)

### 2.1 Framework and build

- **ESP-IDF via PlatformIO** (`framework = espidf`), IDF version pinned. Reason [V]: TWAI, UART, I²C `i2c_master`, `esp_timer`, task watchdog and core pinning are first-class; the Arduino wrapper hides or lags them. Arduino only for throw-away bring-up sketches.
- The TWAI API changed between IDF releases (`twai_driver_install` → `twai_node_*`) [V]; the pinned version decides which one; do not mix examples.
- No Wi-Fi, no Bluetooth: they add jitter and are not needed.

### 2.2 Tasks

| Task | Core | Prio | Period | Role |
|---|---|---|---|---|
| `t_safety` | 1 | 11 | 1 ms | E-stop input (debounced), rail-voltage ADC, heartbeat timeout, state-machine transitions |
| `t_ctrl` | 1 | 10 | 10 ms, `esp_timer` driven | Sample the setpoint queue for this tick (hold on underflow), apply clamps per channel, write per-device commands to the I/O tasks' queues, assemble FEEDBACK from the latest snapshots |
| `t_can` | 1 | 9 | paced by `t_ctrl` | F5 to each driver, then 31H reads; per-node deadline 3 ms |
| `t_servo` | 1 | 8 | paced by `t_ctrl` | SYNC WRITE 0x83, then per-servo READ; per-servo deadline 2 ms |
| `t_i2c` | 1 | 7 | 10 ms, offset +5 ms | TCA9548A select + AS5600 RAW ANGLE/STATUS/AGC reads; own timeouts; bus recovery |
| `t_serial_rx` | 0 | 6 | event | COBS decode, CRC, version check, write SETPOINT/CONFIG into double buffers |
| `t_serial_tx` | 0 | 5 | event | COBS encode and send FEEDBACK / ACK / FAULT / LOG |
| `t_log` | 0 | 2 | 100 ms | drain the event ring buffer to LOG frames |

Rules [D]: periodic tasks use `esp_timer` or `vTaskDelayUntil` (absolute time), never `vTaskDelay`; no heap allocation after init; shared snapshots are seqlock double-buffers (never block the control tick); commands go through queues with zero timeout; `t_ctrl` and the three I/O tasks subscribe to the task watchdog (100 ms during development). A watchdog trip → FAULT with the cause logged, not a silent reboot.

### 2.3 Tick timeline (10 ms) [D]

```
t=0.0  t_ctrl: latest SETPOINT (age checked) → clamps → device commands
t=0.1  t_can:   F5 ×3 (≈0.7 ms wire)  then 31H req/reply ×3 (≈1.2 ms)   → done ≈ 2.2 ms
t=0.1  t_servo: SYNC WRITE (0.32 ms)  then READ 56..70 ×3 (≈0.9 ms)      → done ≈ 1.4 ms
t=5.0  t_i2c:   3× (select + RAW ANGLE + STATUS/AGC) ≈ 0.7 ms             → done ≈ 5.7 ms
t=6.0  t_ctrl:  FEEDBACK frame (≈105 B, 1.1 ms at 921600) handed to t_serial_tx
t≈7–8  host receives, computes the next setpoint, sends; arrives before t=10
```
Bus loads: CAN ≈ 8 % at 500 kbit/s; servo bus ≈ 13 %; I²C ≈ 7 %; serial ≈ 11 % each way [D]. All comfortably under half, so the budget tolerates retries. Every figure here must be measured on the real hardware (OPEN_QUESTIONS T1).

### 2.4 Device drivers in the firmware

- `twai`: 500 kbit/s via the `bitrate` field (the driver computes timing) [V]; TX queue sized at init; bus-off detection via alerts and `twai_node_recover()` [V]; per-node timeout counter; a node absent for 3 ticks is marked TIMEOUT and no longer commanded (E-stop cuts their power, so this is the normal path into ESTOP).
- `servo_bus`: the Waveshare adapter presents separate TX/RX pins to the ESP32 and performs the half-duplex merge on-board, so the UART runs in plain full-duplex mode without RTS direction control [M, confirm with a scope: TEST T5]. Protocol per MOTION_CONTROL §3. Replies validated by checksum and length; misses counted.
- `i2c_enc`: new `i2c_master` driver, 400 kHz planned (100 kHz as built), `xfer_timeout_ms` short (never −1) [V]; a stuck bus triggers a 9-clock recovery (GPIO bit-bang) and re-init [M]; the TCA9548A RESET pin on a GPIO.
- `estop_in`: switched-rail sense (divider or opto) + optional contact sense, debounced 20 ms, plausibility-checked against CAN node presence.

### 2.5 Safety state machine (REQ-S03)

| State | Motion | Entered by | Left by |
|---|---|---|---|
| BOOT | no | reset | self-test pass → IDLE; fail → FAULT |
| IDLE | no | BOOT, clear | valid CONFIG + ENABLE → READY |
| READY | hold | IDLE | ENABLE_MOTION with fresh setpoint (< 50 ms) → ACTIVE; DISABLE → IDLE |
| ACTIVE | yes, clamped | READY | DISABLE_MOTION (controlled stop) → READY |
| FAULT | controlled stop, then hold or torque-off per fault class | any | host CLEAR after cause logged → IDLE |
| ESTOP | none; actuator power is cut by hardware | E-stop input or 24 V/12 V rail loss or all CAN nodes vanish | E-stop released AND host CLEAR AND self-test → IDLE. Never automatic. |

Self-test: TWAI up and all three drivers answer 40H (version/calibration flag); three servos answer PING; three AS5600 report MD=1 with AGC in band; rail voltages present; E-stop not asserted; CONFIG hash matches.

Host-lost policy (REQ-S02): controlled stop then **hold** (Makerbase in position mode holds by itself; ST3215 holds with torque on). Torque-off only for fault classes where holding is unsafe (over-temperature, driver fault), per CONFIG.

## 3. Host (Python)

### 3.1 Package layout

The authoritative layout, layer rules and interfaces are in
**SOFTWARE_STRUCTURE.md §3**. Summary of the layers (lower never imports higher):

```
L0 proto        generated codec (cobs, crc32, structs)
L1 transport · calibration · model
L2 bridge · kinematics · trajectory · logging · sim
L3 backends · control · teleop · procedures
L4 runtime · api (Arm facade)
L5 daemon (FastAPI) · cli
```

The earlier `driver/` package is now `transport/` + the codec in `proto/`.

### 3.2 Control loop on the host

A single `ControlLoop` thread, phase-locked to FEEDBACK arrival: on each FEEDBACK (seq k), it (1) updates the joint state (device → SI, calibration applied), (2) asks the active *motion source* (trajectory, teleop filter, jog, procedure, or hold; one owner at a time, see SOFTWARE_STRUCTURE §3.4) for the setpoint at t + lookahead, (3) applies backlash compensation and SI → device conversion, (4) sends SETPOINT k+1 stamped with its due tick. Lookahead is two to four ticks, matching the ESP32 setpoint queue (MOTION_CONTROL §1.3 gives the tuning). If FEEDBACK is late by more than one tick the loop sends the last setpoint again (never extrapolates) and logs it.

### 3.3 Process model

`armd` is the one process that owns the serial port: runtime + control loop + logger + FastAPI (REST and WebSocket) for the web UI, the CLI and remote scripts (`Arm.connect`). Without the daemon a script uses `Arm.local(SerialBackend(...))` and gets the same facade. Simulation and replay are backends of the same runtime, so the daemon and the UI run unchanged against them (REQ-U14).

### 3.4 Tooling

`uv` + `pyproject.toml`; `ruff` (lint/format); `mypy --strict` on `proto`, `model`, `kinematics`, `transport`, `bridge`, `control`; `import-linter` for the layer contracts; `pydantic` v2 for config and calibration schemas; `pytest`. Front-end: Vite + React + TypeScript (WEBAPP.md §5, decided Q11).

## 4. Serial protocol (REQ-I01)

Frame: `COBS( header | payload | CRC32 )` terminated by `0x00`.
Header: `version u8 | type u8 | seq u16 | t_us u32` (sender's monotonic µs, wraps).
CRC-32: IEEE 802.3 (reflected poly `0xEDB88320`, init and xor-out `0xFFFFFFFF`), i.e. Python `zlib.crc32` and ESP-IDF `esp_crc32_le`, computed over header + payload.
Structs are packed, little-endian, with `static_assert` on size in C++ and `struct.Struct` formats in Python, both generated from `protocol/messages.yaml` (SOFTWARE_STRUCTURE §4). Per-channel arrays are sized `n_ch` as given in CONFIG (6 now, 7 with the gripper, max 8).

| Type | Code | Dir | Payload (v1) |
|---|---|---|---|
| SETPOINT | 0x01 | host→ESP | `mode u8` (HOLD / TRACK), `due_tick u32` (0 = apply now), per channel: `target i32` (device units), `speed u16` (device units), `acc u8`; `flags u8` |
| FEEDBACK | 0x02 | ESP→host | `tick u32`, `state u8`, `fault u16`, `owner_hint u8`; per MKS channel: `motor_pos i64`, `motor_rpm i16`, `enc_raw u16`, `enc_agc u8`, `enc_status u8`, `node_ok u8`; per STS channel: `pos u16`, `speed i16`, `load i16`, `volt u8`, `temp u8`, `moving u8`, `ok u8`; `estop u8`, `rails u8` (bit0 24 V present, bit1 12 V present); `clipped u8` (bit per channel: target was clamped this tick); counters `can_err u8`, `servo_err u8`, `i2c_err u8`, `serial_err u8`; `tick_jitter_us u16`; `queue_depth u8` |
| CONFIG | 0x03 | host→ESP | `n_ch u8`; per channel: `kind u8` (MKS / STS), `min i32`, `max i32` (motor-count window, recomputed by the host at every boot sequence), `hard_margin i32`, `max_step i32` (per tick), `max_speed u16`, `max_acc u8`, `enc_min u16`, `enc_max u16` (AS5600 arc, modular; 0/0 = no output encoder); `heartbeat_ms u16`; `cal_hash u32`; `slow_mode u8`; `hold_policy u8` |
| COMMAND | 0x08 | host→ESP | `cmd u8` (ENABLE, DISABLE, ENABLE_MOTION, DISABLE_MOTION, CLEAR, SELF_TEST, SET_SLOW_MODE, TORQUE), `ch u8` (0xFF = all), `arg i32` |
| ACK | 0x04 | ESP→host | `acked_type u8`, `acked_seq u16`, `status u8`, `reason u8` |
| HEARTBEAT | 0x05 | both | `state u8` (host sends ≥ 20 Hz even when idle) |
| FAULT | 0x06 | ESP→host | `code u16`, `ch u8`, `detail u32`, `t_us u32` |
| LOG | 0x07 | ESP→host | `level u8`, text ≤ 120 B, never in the 100 Hz path |
| INFO_REQ / INFO | 0x12 / 0x13 | host→ESP / ESP→host | firmware version, build hash `u32`, protocol version, `n_ch`, channel kinds, `MAX_CHANNELS`; sent once at connect, shown in the UI Config page |
| RAW_REQ / RAW_RSP | 0x10 / 0x11 | host→ESP / ESP→host | `bus u8` (CAN / STS / I2C), `id u8`, `len u8`, `data[16]`; passthrough, IDLE/READY only, logged (REQ-I07) |

The five state commands (ENABLE, DISABLE, ENABLE_MOTION, DISABLE_MOTION, CLEAR) used by the state machine in §2.5 are COMMAND frames; each is acked with the resulting state or the refusal reason.

Sizes at `n_ch = 6` [D]: FEEDBACK 8 header + 8 + 3×15 + 3×10 + 3 + 4 + 3 = 101 B payload+header, + 4 CRC + COBS ≈ 107 B (1.16 ms at 921600); SETPOINT ≈ 64 B; CONFIG ≈ 170 B (sent once per boot sequence). ≈ 12 % of 921600 baud each way at 100 Hz; 115200 would be saturated and is only a bring-up fallback. USB latency of the DevKit's CP2102/CH340 bridge is unknown and must be measured (TEST T2).

## 5. Logging (REQ-F09, REQ-I05)

Every FEEDBACK and the SETPOINT that produced it are written to MCAP with the host receive time, the ESP timestamp and the seq. One channel per message type plus `run_meta` (firmware hash, config hash, calibration version, URDF hash). `rerun` for live plots. Datasets for learning (P3) export to Parquet in a LeRobot-compatible layout if that path is taken.
