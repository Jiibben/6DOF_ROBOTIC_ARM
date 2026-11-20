# Coding guidelines

Practices that matter on a robot arm, distilled from the research notes and
from the traps found in this project's hardware. Short on purpose.

## 1. Units and conventions

- **SI internally**: radians, rad/s, rad/s², metres, seconds, newton-metres. Device units (motor counts, RPM, servo steps, encoder LSB) exist only in `arm/model` (host) and in the device drivers (firmware). Nowhere else.
- Every joint has a written, versioned definition: zero pose, positive direction, ratio, counts per revolution, which encoder is on which side, limits. `calibration/joints.yaml` is that document; code reads it, humans read it.
- Angles are unwrapped once, at the edge (AS5600 wrap, servo 0–4095); the rest of the code never sees a wrap.
- Frames are named (`base`, `flange`, `tool`) and every pose variable says which frame it is in (`T_base_tool`).
- Two traps specific to this hardware, encoded as assertions in the driver layer: Makerbase `speed = 0` is a *stop*; ST3215 `speed = 0` is *maximum*.

## 2. Timing and the control loop

- The control loop never blocks: every bus transaction has a timeout; a missing device is a counter, not a wait.
- Periodic work uses absolute time (`esp_timer`, `vTaskDelayUntil`, `time.monotonic_ns()`), never accumulated `sleep`s.
- No heap allocation, no logging I/O and no float formatting in the 100 Hz path (firmware). On the host, the loop thread does no file I/O; logging goes through a queue.
- Setpoints are never extrapolated. If data is late, repeat the last safe setpoint and log it.
- Motion starts from the measured state, not the last commanded state.

## 3. Safety as code

- Clamps on the ESP32 are independent of the host; the host clamps too. Both log when they clip.
- State transitions are explicit functions with a reason string; no implicit state in flags scattered across modules.
- Slow mode is the default; full limits require a deliberate call that is easy to grep for.
- A fault is a value with a code, a timestamp and context, never a bare `print`.

## 4. Calibration and configuration

- Calibration is data, not constants: YAML with a schema (pydantic), a version and a hash. The firmware acks the hash; mismatch refuses to run.
- Every calibration file records how it was produced (procedure, date, residuals, raw-data file name).
- Config and calibration files are committed; raw calibration sweeps are kept with the logs.

## 5. Testing

- Pure logic (codec, CRC, unit conversion, clamps, state machine, backlash model, IK) is hardware-free and tested on the laptop, in both languages.
- A mock bridge replays recorded FEEDBACK so the host stack runs without the arm.
- Every trajectory runs in simulation first; CI checks limits and step caps on planner output.
- Hardware tests are short, slow, enable-gated, with a person at the E-stop. They are scripts in the repo, not one-offs.

## 6. Logging

- Log everything at tick rate with both clocks (host monotonic, ESP µs) and sequence numbers; MCAP with schemas; run metadata (firmware, config, calibration hashes) in every file.
- Log the *reason* for every state change and every clamp hit.

## 7. Code style

- Firmware: C++17, ESP-IDF, `-Wall -Wextra -Werror`, packed structs with `static_assert`, no exceptions/RTTI in the control path, fixed-size buffers, one owner per buffer.
- Host: Python 3.11+, `ruff`, `mypy --strict` on the core packages, `numpy` for math, dataclasses/pydantic for data, type hints everywhere, no global mutable state.
- Protocol definitions live in one table that generates both the C++ structs and the Python `struct` formats; the version byte changes whenever the table does.
- Small, reviewable commits; the spec `REQ-id` in the commit message when a requirement is implemented or changed.

## 8. Modularity (REQ-M01…M07)

- One module, one job, one public interface. The interfaces in SOFTWARE_STRUCTURE §2.2 and §3.3 are written by hand before any implementation and changed only with a reason in the commit.
- Layers only point down (`import-linter` contract in `pyproject.toml`; firmware components list their dependencies in `CMakeLists.txt` and nothing else). If a module needs something from a higher layer, that is a design error, not a reason for an exception.
- Hardware is a table, not a condition: no `if joint == 2` anywhere; properties come from `joints.yaml` (host) or `channels.cpp` (firmware).
- Every interface has a fake (`MockTransport`, `FakeCanPort`, `SimBackend`, …) and every module's tests use the fakes of the layer below, not the real thing.
- Configuration is data with a schema; defaults live in the schema, not scattered in code.
- Header docstring per module: purpose, public names, depends on, REQ-ids, how to test. Files < ~400 lines, functions < ~40; split along the existing module boundaries when generated code grows.

## 9. Working with AI-generated code

- Start every session from `software/AGENTS.md` (points here, to SOFTWARE_STRUCTURE.md and to the test commands). State the module, the REQ-ids and the tests that must pass. One module per task.
- Generated code is accepted only with its tests, run locally (`pytest`, `pio test -e native`) and clean under `ruff`, `mypy --strict` and `import-linter`.
- Golden files (`protocol/golden/*.bin`, example YAML, a short MCAP) are fixtures. A diff that edits a golden file to make a test pass is reviewed by hand.
- The protocol table, the state-machine table and the clamp rules are never "improved" by a generator without the version bump and both test suites in the same commit.
- Hardware-touching scripts stay enable-gated behind an explicit `--i-am-at-the-estop` flag, and the generator is never asked to remove a gate.
