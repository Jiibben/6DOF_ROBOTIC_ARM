# Web app: debug and control on the laptop

A local web UI served by `armd` (SOFTWARE_STRUCTURE §3) to bring the arm up,
jog it, run calibration and bench procedures, watch every signal live, and
replay recordings. It is the primary tool during bring-up and stays the
operator panel afterwards. Requirements are REQ-U01…U14 in REQUIREMENTS.md §6.

## 1. Principles

- **Client, not controller.** The browser sends requests and renders state.
  Every control loop, every limit and every safety rule lives in `armd` and
  the ESP32. Closing the tab must never change what the arm does, except to
  stop a jog or teleop that the tab was feeding.
- **One process owns the arm.** `armd` holds the serial port. Scripts use
  `Arm.connect()` while it runs, or `Arm.local()` when it does not. The UI
  shows which motion source owns the arm at any moment.
- **Same UI for sim and replay.** `armd --backend sim` and `armd --backend
  replay file.mcap` serve the identical UI (REQ-U14, REQ-F10, REQ-D02).
- **Localhost by default.** Binds `127.0.0.1:8765`; `--bind 0.0.0.0` is an
  explicit flag that prints a warning (REQ-U13). No auth in v1.
- **The red button on screen is not the E-stop.** It issues DISABLE_MOTION
  (controlled stop) and is labelled "STOP (software)". The hardware
  mushroom stays the safety function.

## 2. Architecture

```
browser (Vite + TypeScript)                         armd (Python, FastAPI)
┌─────────────────────────────┐    REST /api/…      ┌──────────────────────────┐
│ pages: Overview · Jog ·     │ ◄─────────────────► │ routers → Arm facade     │
│ Poses · Plots · Calibration │    WS /ws/telemetry │ TelemetryDecimator       │
│ Faults · Config · Replay ·  │ ◄────────────────── │ EventBus (state, faults, │
│ 3D                          │    WS /ws/control   │   acks, procedure steps) │
│ store (zustand) · proto.ts  │ ──────────────────► │ JogSource / StreamSource │
└─────────────────────────────┘                     └──────────────────────────┘
```

| Channel | Direction | Content | Rate |
|---|---|---|---|
| `GET/POST /api/*` | both | commands (enable, clear, move, procedure start), queries (info, config, poses, files) | on demand |
| `WS /ws/telemetry` | armd → browser | decimated joint state (SI and raw), state machine, faults, bus counters, owner; binary msgpack, each with `seq`, `t_host`, `t_esp` | 25 Hz default, 10–100 Hz selectable |
| `WS /ws/control` | browser → armd | jog/teleop stream with a client heartbeat every 100 ms; the daemon drops the source 200 ms after the last message (REQ-U12) | ≤ 50 Hz |

Data types on the wire are the same pydantic models the `api` layer uses;
FastAPI emits OpenAPI, `openapi-typescript` emits the TS types. Enums and
fault texts come from `protocol/messages.yaml` through `web/src/gen/proto.ts`.

## 3. Pages and what each one may do

| Page | Shows | Can do | REQ | P |
|---|---|---|---|---|
| **Overview** | state badge (BOOT…ESTOP), E-stop + rail status, slow/full mode, current owner, per-joint table: q (°), target, error, AS5600 raw/AGC/status, servo load/temp/volt, node present; bus and serial error counters; fault banner | Enable / Disable / Clear fault / Self-test; Slow ⇄ Full (confirm dialog, REQ-S05); STOP (software) | U01, U02 | P1 |
| **Jog** | selected joint, live q, limits bar | step ± (0.1°, 1°, 5°); hold-to-move buttons and keyboard (hold = heartbeat); speed slider capped by mode; torque on/off per ST3215 for hand-teaching; go-to joint pose form; Cartesian jog (P2, needs kinematics) | U03 | P1 |
| **Poses** | named poses list (q + optional T), approach direction, timestamps | Teach current, name, move-to, delete; sequence editor (list of poses + dwell + speed), run/pause/stop; export/import YAML | U04, F07 | P2 |
| **Plots** | time series of any telemetry field, multi-pane, pause, zoom, cursor values; presets: tracking error per joint, encoder Δ (AS5600 vs motor), servo load, tick jitter | pick signals, set window, export CSV of the visible window | U05, F09 | P1 |
| **Calibration** | list of `Procedure`s (zero pose, T4 MKS signs, T5 servo bus, T7 servo char, T8 sweeps, backlash, servo offsets) with required state and last result | step-through runner: instruction → confirm → action → live plot of the acquisition → fit/residual → save to `calibration/` with version bump | U06, I03 | P2 |
| **Faults** | fault list (code, text, joint, t), state-transition timeline, firmware LOG lines, host log | download the 1 s ring buffer of a fault (CSV/MCAP); mark as reviewed | U07, S09 | P2 |
| **Config** | firmware version and build hash, protocol version, `cal_hash` match, calibration file versions, per-joint limits/ratios/signs, slow-mode factors, serial port, backend | re-send CONFIG (IDLE only); open YAML in read-only viewer; copy diagnostics bundle | U08 | P2 |
| **Replay** | an MCAP file loaded through `ReplayBackend`: all pages work read-only, plus a scrubber | open file, play/pause/speed, jump to fault | U09 | P2 |
| **3D** | URDF rendered with three.js + urdf-loader: live pose, ghost of target, TCP frame, workspace | orbit; click joint → select in Jog | U10, I04 | P3 |

Everything a page can do is a call on the `Arm` facade. If a feature needs
a new facade method, the method is added to `api` first and the CLI gets it too.

## 4. Safety behaviour of the UI

| Situation | Behaviour |
|---|---|
| Tab closed or WS lost while jogging | `JogSource` heartbeat expires → arbiter switches to `Hold` → controlled stop within 200 ms (REQ-U12) |
| Two tabs open | both see telemetry; only one can hold `/ws/control`; the second gets "owned by …" and a Take-over button (logged) |
| Full-speed mode | confirm dialog; banner stays red while active; reverts to slow on any FAULT (REQ-S05) |
| Any command while state ≠ expected | the daemon refuses with the state-machine reason; the UI shows it verbatim (no retries) |
| Procedures that move the arm | start only from READY, in slow mode, with a "person at the E-stop" checkbox the daemon records in the result file |
| RAW device passthrough (Config / Calibration advanced tab) | IDLE only; every frame logged; hidden behind an "advanced" toggle |

## 5. Stack (decided 2026-10-27, Q11)

| Part | Choice | Why |
|---|---|---|
| Backend | FastAPI + uvicorn, inside `armd` | async WS, pydantic models already used by `api`, OpenAPI for free |
| Telemetry encoding | msgpack binary over WS | 25 Hz × ~60 fields is trivial, but JSON parsing jitter in the browser is avoidable |
| Frontend | Vite + React + TypeScript | best supported by AI code generation; strict types from OpenAPI |
| State | zustand store fed by the WS | one source of truth in the tab |
| Plots | uPlot | fast canvas time series; handles 100 Hz × 10 min windows |
| UI kit | Mantine (or Tailwind) | forms, tables, dialogs without custom CSS |
| 3D (P3) | three.js + urdf-loader | loads the same `urdf/arm.urdf` |
| Dev loop | `uv run armd --backend sim` + `npm run dev` with proxy to 8765 | UI work needs no arm |
| Build | `npm run build` → `web/dist`, served by `armd` as static files | one command to launch everything |

Alternative if a JS toolchain is unwanted: **NiceGUI** (pure Python, same
FastAPI under the hood) for pages 1–7; plots via its Plotly/ECharts
components. Slower for 100 Hz plots and harder to type-check, but one
language. The daemon API stays identical either way, so the choice can be
revisited.

## 6. Backend API surface (v1)

```
GET  /api/info                     firmware, protocol, config hash, backend, channels
GET  /api/state                    state machine, mode, owner, faults
POST /api/cmd/{enable|disable|clear|selftest|stop}
POST /api/mode  {slow: bool, confirm: true}
GET  /api/joints                   q, targets, limits (SI) + raw device fields
POST /api/move/joint  {q, speed}   → request id
POST /api/move/pose   {T, v}       → request id            (P2)
GET  /api/requests/{id}            progress / result
POST /api/torque/{ch} {on: bool}   ST3215 only
GET  /api/poses · POST /api/poses · DELETE /api/poses/{name}
GET  /api/procedures · POST /api/procedures/{id}/start · POST …/{id}/answer
GET  /api/faults · GET /api/faults/{id}/ring
GET  /api/config · POST /api/config/apply (IDLE)
GET  /api/logs?tail=200
POST /api/raw {bus, id, bytes}     IDLE only, advanced
POST /api/replay/open · POST /api/replay/seek
WS   /ws/telemetry?rate=25
WS   /ws/control                   {type: jog|stream, …} + heartbeat
```

## 7. Telemetry record (one WS message)

```
seq u32, t_host f64, t_esp u32, state u8, mode u8, owner str, fault u16,
joints[n]: {q, q_target, q_err, qd, raw_pos, raw_target, enc_raw, enc_agc, enc_status,
            load, temp, volt, present}, estop u8, rails u8,
counters: {can_err, servo_err, i2c_err, serial_err, tick_jitter_us_max}
```

Rendered from the same `DeviceFeedback` + `JointState` objects the logger
writes, so a plot in the UI and a plot from the MCAP file show the same numbers.

## 8. Order of implementation

1. `armd` skeleton with `/api/info`, `/api/state`, `/ws/telemetry` against `SimBackend`; Overview page. (with implementation step 1 in OPEN_QUESTIONS §4)
2. Jog page + `JogSource` + heartbeat; Plots page with uPlot. (step 3)
3. Faults, Config, firmware LOG stream. (step 3–4)
4. Calibration runner on top of `procedures`, used for T4/T7/T8. (step 4)
5. Poses, Replay. (step 5)
6. 3D view. (step 6)
