# Software structure

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: CAN pins (TX 4 / RX 5), encoder mux channels (5, 6, 7), servo IDs (J5 = 6, J6 = 5), J2 reduction (53-tooth pulley, 88.33), I²C speed. The servo bus on GPIO17/16 is the future single-ESP32 target; today the servos are on the Waveshare board (GPIO18/19).

How the code is cut into modules, who may depend on whom, and where each
hardware fact from `../electronics/WIRING.md` lands. This is the document to
open before writing or generating any code. Decisions still waiting for an
answer are marked **[Qnn]** and listed in OPEN_QUESTIONS.md §1.

Status 2026-10-27: specification. No code exists yet.

## 0. Three tiers, one protocol

```
┌─ browser ────────────────────────────────────────────────────────────┐
│  web UI (debug / control / calibration / replay)      WEBAPP.md      │
└────────────── HTTP + WebSocket, localhost only ──────────────────────┘
┌─ laptop: armd (one process owns the arm) ────────────────────────────┐
│  daemon/api server ── Arm facade ── runtime: arbiter, control loop,  │
│  motion sources (trajectory, teleop, jog, procedures), supervisor    │
│  model (SI ⇄ device, calibration, backlash) ── kinematics ── logging │
│  backends: Serial (ESP32) · Sim (MuJoCo) · Replay (MCAP)             │
└────────────── USB serial 921600, COBS + CRC-32, 100 Hz ──────────────┘
┌─ ESP32-WROOM-32: real-time executor ─────────────────────────────────┐
│  safety (1 ms) · control tick (10 ms) · timestamped setpoint queue   │
│  channels: 3× MKS over TWAI · 3× ST3215 over UART2 · 3× AS5600 I²C   │
└──────────────────────────────────────────────────────────────────────┘
      GPIO4(TX)/5(RX) TWAI ── SN65HVD230 ── CAN IDs 1,2,3 (J1,J2,J3)
      GPIO17/16 UART2 ── Waveshare adapter ── servo IDs 4,6,5 (J4,J5,J6)
      GPIO21/22 I²C ── TCA9548A 0x70 ch5..7 ── AS5600 0x36 ×3
```

Responsibilities, in one line each:

| Tier | Owns | Never does |
|---|---|---|
| ESP32 | the 10 ms tick, device buses, clamps in device units, state machine, heartbeat, fault ring, timestamped setpoint queue (Q10, decided) | kinematics, calibration, trajectory shape, anything in SI units |
| armd | planning (trajectories, IK, teleop filtering), calibration, logging, arbitration between motion sources, the public API | touch a bus directly; bypass clamps |
| web UI | show state, send *requests*, run procedures interactively, plot, replay | own any control loop; hold any state the daemon does not also hold |

One generated protocol (`protocol/messages.yaml`, §4) feeds all three.

## 1. Repository layout

```
software/
├── protocol/
│   ├── messages.yaml          single source: frame types, fields, enums, fault codes, version
│   └── gen/                   codegen → C++ header, Python module, TypeScript enums
├── firmware/                  PlatformIO, ESP-IDF, C++17            (§2)
│   ├── components/{proto,core,hal,dev_mks,dev_sts,dev_as5600,app}
│   └── test/                  native (laptop) unit tests
├── host/                      Python 3.11+, uv, one package "arm"   (§3)
│   ├── arm/…                  sub-packages by layer
│   ├── tests/
│   └── pyproject.toml         extras: [sim] [web] [teleop]
├── web/                       Vite + TypeScript front-end             (WEBAPP.md)
├── calibration/               versioned YAML (committed)
├── urdf/                      arm.urdf + meshes
├── docs/                      bench results (T1…T10), these specs
└── AGENTS.md                  context file for AI-assisted coding (§6)
```

One Python distribution (`arm`) with optional extras keeps `uv sync` simple.
Splitting into several packages is not needed while one person works on it;
the layer rules in §3.2 give the same isolation.

## 2. Firmware (ESP32, ESP-IDF, C++17)

### 2.1 Components and their dependencies

```
app ──► core ──► proto
 │        ▲
 ├──► dev_mks ──┐
 ├──► dev_sts ──┼──► hal (interfaces)   hal/idf (implementations, IDF only)
 └──► dev_as5600┘
```

| Component | Content | IDF-free (native-testable) |
|---|---|---|
| `proto` | generated packed structs, enums, `Cobs`, `Crc32`, `Framer` (byte stream → frames) | yes |
| `core` | `Clamp`, `SetpointQueue`, `StateMachine`, `FaultRing`, `Heartbeat`, `ChannelTable`, `TickScheduler` (pure logic) | yes |
| `hal` | interfaces `ICanPort`, `ISerialPort`, `II2cPort`, `IGpio`, `IAdc`, `IClock`; `hal/idf` implements them with TWAI, UART, `i2c_master`, GPIO, ADC, `esp_timer` | interfaces yes, `hal/idf` no |
| `dev_mks` | `MksFrame` (encode/decode, CRC = sum incl. ID), `MksNode` (one CAN ID: F5 stream, 31H/32H/39H reads, config writes), `MksChannel : IActuatorChannel` | codecs yes |
| `dev_sts` | `StsPacket` (FF FF ID LEN INST … CHK), `StsBus` (SYNC WRITE 0x83 + per-ID reads, scheduling), `StsServo`, `StsChannel : IActuatorChannel` | codecs yes |
| `dev_as5600` | `Tca9548a`, `As5600`, `As5600Channel : ISensorChannel` | codecs yes |
| `app` | `main.cpp`, the eight tasks (ARCHITECTURE §2.2), `channels.cpp` (the wiring table), `board.hpp` (pins), `SelfTest` | no |

### 2.2 The channel abstraction

The control tick never names a joint. It iterates over a fixed table of
*channels*. A channel is one actuator (and optionally one output encoder).

```cpp
struct ChannelCmd  { int32_t target; uint16_t speed; uint8_t acc; uint8_t flags; };   // device units
struct ChannelFb   { int64_t pos; int16_t vel; int16_t load; uint8_t status; uint8_t ok; /* … */ };

class IActuatorChannel {
 public:
  virtual void     command(const ChannelCmd&)      = 0;  // enqueue for this tick
  virtual ChannelFb feedback() const               = 0;  // latest snapshot
  virtual bool     present() const                 = 0;  // answered within 3 ticks
  virtual void     stop(StopKind)                  = 0;  // controlled / hold / torque-off
  virtual ~IActuatorChannel() = default;
};

class ISensorChannel {                                   // AS5600 on a TCA channel
 public:
  virtual EncoderFb read() const = 0;                    // raw, agc, status, age
};
```

`app/channels.cpp` is the only place that knows the hardware map:

| ch | joint | actuator | bus / ID | sensor | source |
|---|---|---|---|---|---|
| 0 | J1 | `MksChannel` (SERVO42D, 3 A max) | TWAI, CAN ID 1 | `As5600Channel` TCA ch5 | WIRING §2.2, §2.8; Q14 |
| 1 | J2 | `MksChannel` (SERVO57D, 5.2 A max) | TWAI, CAN ID 2 | `As5600Channel` TCA ch6 | |
| 2 | J3 | `MksChannel` (SERVO57D, 5.2 A max) | TWAI, CAN ID 3 | `As5600Channel` TCA ch7 | |
| 3 | J4 | `StsChannel` | UART2, ID 4 | none (internal) | |
| 4 | J5 | `StsChannel` | UART2, ID 6 | none | |
| 5 | J6 | `StsChannel` | UART2, ID 5 | none | |
| 6 | tool | `StsChannel` (reserved) | UART2, ID 7 | none | Q8 |

`MAX_CHANNELS = 8` at compile time; the active count comes from CONFIG.
Adding the gripper = one row here, one entry in `calibration/joints.yaml`,
nothing else.

### 2.3 Pins (`app/board.hpp`), from WIRING.md and the schematic

| Net | GPIO | Note |
|---|---|---|
| TWAI TX → SN65HVD230 CTX | 4 | |
| TWAI RX ← CRX | 5 | strapping pin; the SN65HVD230 R output idles high |
| UART2 TX → Waveshare TX | 17 | un-crossed per Waveshare wiki; swap if PING fails (T5) |
| UART2 RX ← Waveshare RX | 16 | |
| I²C SDA / SCL | 21 / 22 | 100 kHz as built (400 kHz planned), 2.2 kΩ pull-ups |
| **+24V_SW sense (ADC)** | 34 **[Q16, proposal]** | input-only, ADC1; divider to < 3.1 V; this is the E-stop observation (REQ-S07) |
| **+12V_SW sense (ADC)** | 35 [Q16, proposal] | input-only, ADC1 |
| **TCA9548A RESET** | 27 [Q16, proposal] | active-low, pull-up |
| status LED | 2 | on-board LED of the DevKit |

The three proposed nets are not in the schematic yet; see OPEN_QUESTIONS Q16.
Avoid GPIO6–11 (flash), GPIO12 (strapping, must be low), GPIO0/2/15
(strapping) for anything but the LED.

### 2.4 Control tick, with the setpoint queue (Q10, decided 2026-10-27)

```
t_ctrl (10 ms, esp_timer):
  1. sp = queue.sample(now_tick)         // linear interpolation between the host's timestamped points
  2. for ch in channels: cmd[ch] = clamp[ch].apply(sp[ch], fb[ch])   // limits, step, speed, acc
  3. dispatch cmd[] to t_can / t_servo queues (zero timeout)
  4. if queue underflow for > 2 ticks → hold (repeat last clamped cmd), log once
  5. at t+6 ms: FEEDBACK = snapshot of all channels + sensors + state + counters
```

`SetpointQueue` is a ring of (due_tick, target[8], speed[8], acc[8]) sorted by
`due_tick`. The host stamps each SETPOINT with the tick it is due (2–4 ticks
ahead). This decouples USB jitter from motion smoothness and is the smallest
change that makes the ESP32 "the controller for the movement" without moving
the trajectory generator onto it. This is the decided design (Q10-B). Should it
ever change, variant A is the same queue with depth 1 and variant C replaces it
with a `WaypointInterpolator` behind the same `sample()` call. Nothing outside
`core` changes.

### 2.5 Firmware tests (`firmware/test/`, PlatformIO `native`)

| Suite | Checks |
|---|---|
| `test_proto` | COBS round-trip, CRC-32 vectors (`zlib.crc32` of the same bytes), struct sizes = `messages.yaml` sizes, version mismatch rejected |
| `test_core` | clamps (limits, step, speed floor 1, Makerbase speed 0 trap), state machine table (every transition in ARCHITECTURE §2.5, illegal ones rejected with a reason), heartbeat timeout, queue sampling and underflow, fault ring |
| `test_dev_mks` | frame CRC against manual examples, F5 encoding (sign, 24-bit split), 31H int48 decode |
| `test_dev_sts` | checksum, SYNC WRITE layout (7 B per ID at addr 41), feedback parse 56–70, speed 0 = max trap |
| `test_dev_as5600` | TCA control byte, RAW ANGLE assembly, STATUS bit decode, AGC band check |

Fakes for `ICanPort`/`ISerialPort`/`II2cPort` record what was sent and feed
canned replies, so device logic is tested without hardware.

## 3. Host (Python)

### 3.1 Sub-packages

```
arm/
  proto/        generated messages + Framer (cobs, crc32); nothing else           L0
  transport/    Transport protocol; SerialTransport (pyserial, reader thread),
                MockTransport (scripted), ReplayTransport (MCAP → frames)          L1
  calibration/  pydantic schemas for calibration/*.yaml, loader, hash, writer      L1
  model/        JointModel, ArmModel: SI ⇄ device, zero/dir/ratio, AS5600 map,
                backlash comp, limits, slow-mode scaling                          L1
  bridge/       EspBridge: typed frames ⇄ dataclasses, CONFIG/INFO handshake,
                ack tracking, fault decoding, seq/timestamp bookkeeping            L2
  kinematics/   URDF load, FK, Jacobian, IK (numerical; closed-form if Q1),
                manipulability, branch selection                                   L2
  trajectory/   Ruckig wrapper, TOPP-RA path timing, splines, Cartesian sampler    L2
  logging/      McapWriter/Reader, rerun exporter, RunMeta                          L2
  backends/     Backend protocol; SerialBackend(bridge), SimBackend(mujoco),
                ReplayBackend(mcap)                                                L3
  control/      ControlLoop, MotionSource protocol, MotionArbiter, Supervisor
                (host-side state mirror + policies), sources: Hold, Trajectory,
                Jog, Stream (teleop), Procedure                                    L3
  teleop/       InputSource protocol; Gamepad, Keyboard, SpaceMouse; filters,
                deadman                                                            L3
  procedures/   Procedure protocol (steps, prompts, progress, outputs);
                bench tests T1…T10, zeroing, AS5600 sweep, backlash, servo char    L3
  runtime/      ArmRuntime: wires backend + loop + arbiter + supervisor + logger;
                event bus                                                          L4
  api/          Arm facade (sync + asyncio), MotionRequest types,
                Arm.local(backend) and Arm.connect(url)                            L4
  daemon/       FastAPI app: REST + WebSocket, telemetry decimator, session,
                procedure runner endpoint                                           L5
  cli/          armctl: info, enable, move, jog, run, calibrate, replay            L5
  sim/          MuJoCo world builder from URDF (used by SimBackend)                L2
```

### 3.2 Layer rule (enforced by `import-linter` in CI)

A module imports only from the same or a lower layer. L0 `proto` imports
nothing from `arm`. `model` is the **only** place with device units
(REQ-I02). `backends` is the only place that knows whether the arm is real,
simulated or recorded. `api` is the only module user scripts import.

### 3.3 The interfaces that make it pluggable

```python
class Transport(Protocol):                      # arm/transport
    def send(self, frame: bytes) -> None: ...
    def frames(self) -> Iterator[bytes]: ...     # blocking iterator of complete frames
    def close(self) -> None: ...

class Backend(Protocol):                        # arm/backends
    def configure(self, cfg: DeviceConfig) -> InfoAck: ...
    def command(self, cmd: Command) -> Ack: ...                 # ENABLE, CLEAR, …
    def send_setpoint(self, sp: DeviceSetpoint) -> None: ...   # device units
    def feedback(self) -> Iterator[DeviceFeedback]: ...         # 100 Hz, device units
    def raw(self, req: RawRequest) -> RawResponse: ...         # bench/calibration only

class MotionSource(Protocol):                   # arm/control
    def start(self, state: JointState, t0: float) -> None: ...
    def sample(self, t: float) -> JointSetpoint | None: ...     # SI; None = finished
    def stop(self) -> None: ...                                 # controlled stop request

class InputSource(Protocol):                    # arm/teleop
    def read(self) -> InputSample: ...                          # axes, buttons, deadman, t

class Procedure(Protocol):                      # arm/procedures
    id: str; title: str; requires: StateReq
    def steps(self) -> list[Step]: ...                           # text + action + expected output
    def run(self, ctx: ProcedureContext) -> ProcedureResult: ... # writes calibration/ or docs/
```

`ControlLoop` is 60 lines: wait FEEDBACK k → `model.to_si` → `arbiter.active.sample(t+L)`
→ `model.to_device` (backlash comp) → `backend.send_setpoint`. It has no
branches on hardware type. The same loop runs against `SimBackend` (REQ-F10)
and `ReplayBackend` (REQ-D02).

### 3.4 Motion arbitration

Exactly one `MotionSource` owns the arm at a time: `Hold` (default),
`Trajectory` (from `move_j` / `move_l` / `follow_path`), `Jog` (web UI or
CLI, needs a heartbeat from its client), `Stream` (teleop), `Procedure`.
Taking over requires the current owner to be finished or an explicit
`takeover=True` that is logged. A source that stops feeding (client heartbeat
lost, exception) is replaced by `Hold` within one tick. The owner's name is
in every FEEDBACK log record and on the UI.

### 3.5 The `Arm` facade (what scripts and the daemon call)

```python
arm = Arm.local(SerialBackend("/dev/ttyUSB0"))     # in-process, owns the port
arm = Arm.local(SimBackend("urdf/arm.urdf"))        # same script, simulation
arm = Arm.connect("ws://127.0.0.1:8765")            # talks to a running armd

arm.enable(); arm.set_slow_mode(False)              # explicit, greppable (REQ-S05)
arm.move_j(q, speed=0.5)                            # blocking; async variants exist
arm.move_l(T_base_tool, v=0.05)
arm.follow_path(path, v=0.05)
with arm.jog() as j: j.step(joint=2, delta=deg(1))
arm.stream(InputSource)                             # teleop
arm.run_procedure("T8_sweep", joint=2)
arm.state, arm.q, arm.T_base_tool, arm.faults, arm.events()
```

Requests are objects (`MotionRequest` subclasses), so the remote and local
paths serialize the same thing and the daemon can validate them in one place.

### 3.6 Host tests (`host/tests/`)

| Area | Test |
|---|---|
| proto | golden frames shared with firmware tests (`protocol/golden/*.bin`) |
| model | SI ⇄ device round-trips per joint; backlash hysteresis; slow-mode scaling; wrap placement |
| calibration | schema validation, hash stability, example files load |
| kinematics | FK against roboticstoolbox; IK→FK round-trip; branch selection respects limits |
| trajectory | limits never exceeded; time sync (all joints end together); step cap per tick |
| control | loop with MockTransport: late feedback → repeat, never extrapolate; arbiter takeover; heartbeat loss → Hold |
| backends | ReplayBackend replays a recorded MCAP bit-exactly; SimBackend reaches targets |
| daemon | API contract tests with the FastAPI test client; WS telemetry decimation |

## 4. Protocol as a single source

`protocol/messages.yaml` describes header, every message, every enum
(states, commands, fault codes, flags) and the protocol version.
`protocol/gen/` renders:

- `firmware/components/proto/include/proto_gen.hpp` (packed structs, `static_assert` sizes, enums);
- `host/arm/proto/gen.py` (`struct.Struct` formats, dataclasses, enums);
- `web/src/gen/proto.ts` (enums and fault-code texts only).

Message set v1 (full field lists in ARCHITECTURE §4): SETPOINT, FEEDBACK,
CONFIG, COMMAND, ACK, HEARTBEAT, FAULT, LOG, INFO_REQ/INFO, RAW_REQ/RAW_RSP.
`RAW_*` is a device passthrough allowed only in IDLE/READY, logged, used by
`procedures` for T4/T7 and for calibration writes (MKS 92H, ST3215 reg 31).

## 5. Where each requirement lives

| REQ | Module(s) |
|---|---|
| F01 | `api`, `daemon`, `bridge` (COMMAND) |
| F02, P05, P07 | `trajectory` (Ruckig), `control`, firmware `core/Clamp` |
| F03 | `model` (boot absolute), `bridge` handshake, `dev_as5600`, `dev_sts` |
| F04, F05 | `kinematics`, `trajectory` |
| F06, P06 | `teleop`, `control/Stream` |
| F07 | `api` pose store, `daemon`, web Poses page |
| F08, F11 | `model` backlash, `procedures/T8`, `control/Supervisor` (trim) |
| F09, I05 | `logging`, `daemon` telemetry |
| F10 | `backends/SimBackend`, `sim` |
| P01, P02 | firmware `app` tasks, `transport`, T1/T2 |
| S01 | firmware `core/Clamp` (+ `model` clamps on host) |
| S02 | firmware `core/Heartbeat`; `bridge` sends HEARTBEAT |
| S03, S09 | firmware `core/StateMachine`, `core/FaultRing`; `control/Supervisor` mirrors |
| S04 | `control/ControlLoop.start_from_measured` |
| S05 | `model` slow-mode scale; firmware CONFIG `slow_mode` |
| S06 | firmware channels `present()`; `Supervisor` |
| S07 | firmware `hal/idf Adc` on GPIO34/35 [Q16] |
| I01 | `protocol/`, `proto` on both sides |
| I02 | `model` |
| I03 | `calibration` hash → CONFIG `cal_hash` |
| I04 | `kinematics`, `sim`, web 3D page |
| D01, D02 | tests above, `ReplayBackend` |
| D03 | `trajectory` CI check, `SimBackend` |
| S10 | `model` limits, firmware `core/Clamp` (count window + hard margin), `dev_as5600` arc check, `procedures/P-LIMITS` (HOMING_AND_LIMITS.md) |
| D05, D06 | `procedures`, `cli`, BRINGUP.md ladder |
| U01–U14 | `daemon`, `web/` (WEBAPP.md) |
| M01–M07 | this document, `import-linter`, `protocol/gen` |

## 6. Working with AI-generated code

Most code will be generated. The structure above is what keeps that safe:

1. `AGENTS.md` at `software/` root points to this file, the layer rule, the
   protocol workflow and the test commands. Every coding session starts there.
2. One module per task. A task names the module, the REQ-ids and the tests
   that must pass. Nothing is merged with failing or missing tests.
3. Interfaces (§2.2, §3.3) are written first, by hand, and changed rarely.
   Implementations behind them can be regenerated freely.
4. A change to `messages.yaml` bumps the version, regenerates all three
   targets and runs both test suites in the same commit.
5. Golden files (frames, YAML examples, a 10 s MCAP recording) are the
   fixtures; a generator that "fixes" a golden file to make a test pass is a
   red flag to review by hand.
6. Files stay under ~400 lines and functions under ~40; when generated code
   grows past that, split along the module boundaries already defined here.

## 7. Configuration files (where the gear ratios live)

All mechanical facts are data in `calibration/`, validated by pydantic
schemas in `arm/calibration`. **Ratios are never typed as one number**: each
reduction stage is listed and the model multiplies them, so changing a pulley
is a one-line edit and the derivation stays visible.

### 7.1 `calibration/joints.yaml` (schema `JointsFile` v1)

```yaml
version: 1
joints:
  - name: J1                       # base yaw
    channel: 0
    actuator:
      kind: mks
      model: SERVO42D              # Q14
      can_id: 1
      counts_per_motor_rev: 16384  # MT6816, 14-bit [V]
      work_current_ma: 1200        # start value, MOTION §2.1; T6 may raise it
    reduction:                     # motor → joint, product of all stages
      - {type: planetary, name: MG17, ratio: 10}
      - {type: belt, profile: GT2, drive_teeth: 40, driven_teeth: 145}   # 3.625
    # total ratio 36.25 : 1 → 1649.8 counts per joint degree  (computed by the model)
    direction: +1                  # +1 if +motor counts = +joint angle; set by T4
    output_encoder:
      kind: as5600
      mux_channel: 5               # as built
      direction: +1                # set during zeroing
      zero_raw: null               # raw LSB at the zero pose; filled by procedure P-ZERO
      map_file: as5600_J1.yaml     # eccentricity map; filled by T8
    limits_deg: {min: -170, max: 170, margin: 3}      # soft limits inside the stops; see HOMING_AND_LIMITS.md
    zero_pose: "link1 aligned with the base +X mark (docs/zero_pose.md)"

  - name: J2                       # shoulder pitch
    channel: 1
    actuator: {kind: mks, model: SERVO57D, can_id: 2, counts_per_motor_rev: 16384, work_current_ma: 2000}
    reduction:
      - {type: planetary, name: EG23, ratio: 50}
      - {type: belt, profile: HTD3M, drive_teeth: 30, driven_teeth: 53}      # 1.767
    # total 88.33 : 1 → 4020.1 counts per joint degree
    direction: +1
    output_encoder: {kind: as5600, mux_channel: 6, direction: +1, zero_raw: null, map_file: as5600_J2.yaml}
    limits_deg: {min: -100, max: 100, margin: 5}      # larger margin: gravity load and belt compliance
    zero_pose: "upper arm vertical (spirit level on the biceps plate)"

  - name: J3                       # elbow pitch
    channel: 2
    actuator: {kind: mks, model: SERVO57D, can_id: 3, counts_per_motor_rev: 16384, work_current_ma: 2000}
    reduction:
      - {type: planetary, name: PLE23, ratio: 10}
      - {type: belt, profile: HTD3M, drive_teeth: 20, driven_teeth: 72}      # 3.6  (72 vs 80 teeth: confirm, ASSEMBLY §5)
    # total 36 : 1 → 1638.4 counts per joint degree
    direction: +1
    output_encoder: {kind: as5600, mux_channel: 7, direction: +1, zero_raw: null, map_file: as5600_J3.yaml}
    limits_deg: {min: -130, max: 130, margin: 5}
    zero_pose: "forearm in line with the upper arm"

  - name: J4                       # forearm roll
    channel: 3
    actuator: {kind: sts, model: ST3215, bus_id: 4, steps_per_rev: 4096, offset_reg31: 0}
    reduction: []                  # direct drive → 11.378 steps per degree
    direction: +1
    output_encoder: {kind: internal}
    limits_deg: {min: -180, max: 180, margin: 2}
    zero_pose: "spindle turned 90°, J5 axis parallel to J2/J3 (ASSEMBLY §4.6)"

  - name: J5                       # wrist pitch
    channel: 4
    actuator: {kind: sts, model: ST3215, bus_id: 6, steps_per_rev: 4096, offset_reg31: 0}
    reduction: []
    direction: +1
    output_encoder: {kind: internal}
    limits_deg: {min: -95, max: 95, margin: 2}
    zero_pose: "tool axis in line with the forearm"

  - name: J6                       # tool roll
    channel: 5
    actuator: {kind: sts, model: ST3215, bus_id: 5, steps_per_rev: 4096, offset_reg31: 0}
    reduction: []
    direction: +1
    output_encoder: {kind: internal}
    limits_deg: {min: -180, max: 180, margin: 2}
    zero_pose: "flange mark up"
```

Derived quantities the model computes from this file (and the firmware never
sees in SI): counts per joint degree `k = counts_per_motor_rev · R / 360`,
RPM per °/s `= R / 6`, motor counts per AS5600 LSB `= k · 360 / 4096`
(145 / 353 / 144 for J1 / J2 / J3, ENCODERS §2), limits in counts and in
AS5600 LSB for CONFIG, slow-mode speed caps. Changing `driven_teeth` from 72
to 80 on J3 changes all of them without touching code.

### 7.2 Other files

| File | Content | Written by |
|---|---|---|
| `limits.yaml` | per joint: discovered mechanical stop (raw and deg), chosen soft limit, margin, date, who was at the E-stop | procedure P-LIMITS (HOMING_AND_LIMITS.md §4) |
| `as5600_Jn.yaml` | eccentricity map (harmonic fit or LUT), residuals, AGC baseline, magnet check | T8 |
| `backlash.yaml` | per joint dead band `b`, compliance slope, approach rule | T8 |
| `mks_current.yaml` | working current per driver after the gravity-hold test | T6 |
| `servo_params.yaml` | ST3215 acc unit, speed scale, P/D, protection settings | T7 |
| `daemon.yaml` | serial port, baud, bind address, telemetry rate, log directory | by hand |
| `urdf/arm.urdf` | geometry, masses, joint limits (must equal `limits_deg` minus margin; CI checks) | Fusion export / T10 |

Every file carries `version`, `date`, `procedure`, `raw_data` and its hash
goes into the `cal_hash` the firmware acks (REQ-I03).
