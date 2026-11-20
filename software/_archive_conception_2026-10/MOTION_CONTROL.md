# Motion control

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: J2 row of the units table (reduction 88.33 instead of 70).

How the six actuators are driven so that all joints move together, smoothly,
and predictably. The exact protocol details come from the Makerbase CAN
manual V1.0.9 (research/mks_can.md, read in full) and from the Feetech SDK
sources (research/st3215.md). Confidence tags as in README.

## 1. The integration problem and the chosen approach

Both actuator families run their **own** position loop and their **own**
velocity ramp. If the host sends a far-away target with a speed and an
acceleration, each driver executes its own trapezoid on its own clock, and the
six joints desynchronise. If the host instead sends a *dense stream of
setpoints* (one per 10 ms tick) taken from a profile it computed itself, and
sets the driver's speed cap each tick to the profile's velocity, the drivers
only ever have to cover one tick of travel at the right speed: the host owns
the timing, the drivers only track.

**Chosen: dense setpoints, host-owned profile** (REQ-F02, REQ-P05).

### 1.1 Setpoint per tick

For each joint at tick k (period Δt = 10 ms), with the profile giving
position q(t) and velocity q̇(t):

- target = q(t_k + L·Δt) with lookahead L = 1 (tune 1–2) so the driver is always slightly behind a point it can reach at the commanded speed;
- speed cap = |q̇(t_k)| × (1 + margin), margin ≈ 10–20 %, converted to device units, **never zero** (§2.2);
- acceleration parameter = fixed per joint so the driver's own ramp is at least 2× steeper than the profile's maximum acceleration, i.e. the driver's ramp is never the limiting factor (§2.3, §3.2).

The profile itself is jerk-limited (KINEMATICS §5), so q̇ changes smoothly and the speed cap changes smoothly; the drivers see small, consistent increments.

### 1.2 What the drivers' internal loops still do

- Makerbase: closes a 10 kHz FOC position loop on its motor encoder [V]. It removes stepper resonance and holds position under load. Its linear ramp (§2.3) only smooths the one-tick increment.
- ST3215: closes its loop on its output-shaft encoder; speed and acc registers shape the move [V].

### 1.3 Latency budget [D]

host profile time → serial (≤ 3 ms) → tick alignment (≤ 10 ms) → driver ramp (≈ 1 tick) ⇒ the arm lags the profile by 10–20 ms, constant. That is invisible for paths and acceptable for teleop (REQ-P06). It is *constant* because the host clock drives the profile, not the drivers' clocks.

### 1.4 Why not sparse waypoints

Sending one target per segment with per-axis speed/acc chosen so that all axes arrive together would work for point-to-point moves, but the profiles are trapezoidal inside the drivers (jerk-unlimited), the Makerbase ramp steps in 1 RPM increments [V], and only F5 accepts a re-target mid-move [V]. It is the fallback if the dense stream proves too jittery (TEST T3).

## 2. Makerbase MKS SERVO42D/57D over CAN (J1–J3)

### 2.1 Driver configuration (once, per driver, stored) [V]

| Setting | Value | Why |
|---|---|---|
| Work mode `82` | `05` SR_vFOC | the only bus mode with FOC closed loop and 3000 RPM ceiling; bus motion commands are valid only in SR_* modes |
| Microsteps `84` | 16 (default) | the speed field is defined at 16 microsteps; other values change its meaning |
| Interpolation `89` | on (default) | internal 256× interpolation smooths microstepping |
| Working current `83` | 57D: start 2000 mA, 42D: 1200 mA; raise after thermal check | manual advises against running at the maximum |
| CAN ID `8B` | 1, 2, 3 for J1, J2, J3 | default is 1 on all three: set one at a time |
| Bitrate `8A` | 500 kbit/s (default) | |
| Response mode `8C` | `00 00` (silent) | no per-frame acks at 100 Hz; feedback via 31H reads |
| Heartbeat `98` | 100 ms | second-layer watchdog (REQ-S02); the driver e-stops if no frame arrives |
| Position-reached threshold `95` | disable | irrelevant with silent mode; its units are inconsistent in the manual |
| Stall protection `88`, position-deviation `9D` | see OPEN_QUESTIONS Q6 | on trigger the driver **releases the shaft** |
| Power-on zeroing `9A`, auto-start `FF` | **off** | the arm must never move at power-up |
| Encoder calibration `80` | once, motor unloaded, before mounting | required for closed loop; state visible in 40H |

### 2.2 Units and traps [V]

| Quantity | Unit | Note |
|---|---|---|
| Position (F4/F5, 31H) | encoder counts, **16384 per motor revolution**, signed int24 in commands, int48 in 31H | multi-turn counter resets at power-on → absolute reference must come from the AS5600 (ENCODERS §4) |
| Speed | RPM at the motor, 0–3000, 12-bit field, direction bit 7 of byte 2 | **speed 0 = stop command**, not "hold" and not "max"; clamp the streamed speed to ≥ 1 RPM |
| Acceleration `acc` | 0–255; speed changes by 1 RPM every (256−acc)×50 µs ⇒ slope = 20000/(256−acc) RPM/s; `acc = 0` = no ramp | linear ramp, not S-curve |
| Angle error 39H | 0–51200 = 360° | useful as a load/tracking indicator |
| Direction sign | manual contradicts itself between command bit, 31H and 32H | **TEST T4** settles it per driver; store the sign in calibration |

Stop frame: `F5 00 00 acc 00 00 00` (speed 0 and target 0). A real target of
coordinate 0 must therefore be sent with a non-zero speed, which the ≥ 1 RPM
rule guarantees.

### 2.3 Per-joint conversion [D]

Let R be the motor-to-joint ratio. Counts per joint degree k = 16384·R/360.
Motor RPM for a joint rate ω (°/s): RPM = ω·R/6. Driver ramp needed for a
joint acceleration α (°/s²): RPM/s = α·R/6, and acc = 256 − 20000/(2·α_max·R/6) (2× margin), clamped to 1…255.

| Joint | R | counts / joint ° | RPM per °/s | max joint speed @3000 RPM | F5 range (±8 388 607 counts) | acc for α_max = 300°/s² |
|---|---|---|---|---|---|---|
| J1 | 36.25 | 1649.8 | 6.04 | 496°/s | ±14.1 joint rev | 251 (245 would be 1×) |
| J2 | 88.33 | 4020.1 | 14.72 | 204°/s | ±5.8 joint rev | 254 (251 would be 1×) |
| J3 | 36 | 1638.4 | 6.00 | 500°/s | ±14.2 joint rev | 251 (245 would be 1×) |

All within the int24 range for the joint limits. Initial software speed limit 60°/s (REQ-P07) = 362 RPM on J1, 700 RPM on J2, 360 RPM on J3, all below the 1000 RPM above which the manual discourages immediate stops.

### 2.4 Boot sequence per driver [V][D]

1. `40H` read: firmware ≥ 1.0.9 and calibrated flag set, else FAULT.
2. `82 05`, `8C 00 00`, `98 <ms>`, limits as per table (idempotent writes).
3. `F3 01` enable (in SR modes the EN pin is ignored; F3 is the enable).
4. Read the AS5600 (calibrated) → joint angle θ₀. Send `92` (current position = coordinate 0). The host stores θ₀; from now on `target_counts = (θ_target − θ₀)·k·sign`.
5. First commanded move is in slow mode (REQ-S05).

No homing motion is ever needed (REQ-F03). The within-backlash ambiguity at boot is handled by the compensation model (ENCODERS §6.3).

### 2.5 Streaming and feedback per tick

- `F5 | speed | acc | target` to each ID (the only command documented to accept a new target and speed while running [V]).
- `31H` read from each ID → cumulative motor position (int48). Optionally replace the three request frames by the driver's periodic auto-report `01H 31 00 0A` (every 10 ms) once it is verified to be stable (TEST T4).
- `32H` (RPM) and `39H` (angle error) read at 10 Hz, rotated across ticks, for logging and load monitoring.
- Controlled stop = `F5` stop frame with `acc ≠ 0`; `F7` (immediate) only below 1000 RPM and only from the safety task.

### 2.6 Hold under gravity

In SR_vFOC the driver holds position with self-adaptive current up to `Ma` [V]. J2 and J3 carry the arm's weight; the holding behaviour (steady-state error, heating) is measured in TEST T6 and `Ma` set accordingly. The "Hold Ma" percentage is not used in vFOC [V].

## 3. Feetech ST3215 over the servo bus (J4–J6)

### 3.1 Units and traps [V unless noted]

| Quantity | Unit | Note |
|---|---|---|
| Position (reg 42, 56) | 0–4095 steps = 360°, 0.0879°/step, 2048 = centre | absolute from the servo's magnetic encoder; multi-turn mode exists but is **not** used (keep joints within one turn) |
| Speed (reg 46) | steps/s; 50 steps/s ≈ 0.73 RPM; max ≈ 3073 steps/s ≈ 270°/s | **speed 0 = maximum**, the opposite convention from the Makerbase |
| Acceleration (reg 41) | 1 byte, 0 = max; ≈ 100 steps/s² per LSB ≈ 8.8°/s²/LSB [M, from a third-party table] | TEST T7 measures it |
| Goal time (reg 44) | written 0 | semantics when non-zero unconfirmed; not used |
| Torque enable (reg 40) | 0 = free (manual teaching), 1 = hold | |
| Position offset (reg 31) | ±4095 | joint zero stored *in the servo* via CalibrationOfs, mirrored in `calibration/` |
| Angle limits (reg 9–12) | steps | set to the joint limits as a hardware-side guard |
| Protection | over-temp 70 °C, over-current, overload > 80 % stall for 2 s | all readable; logged |

Conversion: steps per joint degree = 4096/360 = 11.38; speed (steps/s) = ω(°/s)·11.38.

### 3.2 Per tick

- One `SYNC WRITE 0x83` at address 41, 7 bytes per servo (`acc, pos L/H, 0, 0, speed L/H`) for all three IDs: ≈ 320 µs on the wire, simultaneous start [V].
- Speed cap from the profile (floor 1 step/s; never 0). `acc` fixed per joint: for α_max = 300°/s² with the 2× margin of §1.1 → ≈ 68 (≈ 34 is a 1× margin; the per-LSB unit is unconfirmed, U2); LeRobot runs its ST3215 arms with Acceleration = 254 (ramp effectively off) and a reduced P gain to avoid shaking [M, verify in `lerobot/motors/feetech`]. Start with acc from the formula, compare with 254 in TEST T7.
- Feedback: `READ` 56…70 per servo (position, speed, load, voltage, temperature, moving, current) ≈ 0.3 ms each; `SYNC READ 0x82` exists in the protocol [V] and halves the cost if the servos support it (TEST T7).

### 3.3 Smoothness knobs

Dead zones (reg 26/27) at 1 step; position Kp/Kd/Ki (reg 21–23) left at default until a measured reason appears; torque limit (reg 48) at 100 % for breakaway. Behaviour when a new goal arrives mid-move is undocumented: the dense stream makes every goal a near one, which sidesteps the question, but TEST T7 records it.

## 4. Synchronising the two families

Both receive their tick-k command inside the same 1 ms window (ARCHITECTURE §2.3) from one profile with one clock. Residual desynchronisation comes only from the two families' different internal lags; it is measured in TEST T3 by commanding a straight Cartesian line and comparing J2/J3 (CAN) against J5 (servo) tracking error. If needed, a per-family lookahead (L_can vs L_servo) compensates it. No attempt is made to use the Makerbase multi-motor sync (4A/4B) feature: it applies only inside the CAN family and adds a broadcast frame per tick.

## 5. Teleoperation specifics (REQ-F06, REQ-P06)

Input (gamepad axis, 3D mouse twist, leader joint angles) → low-pass 5–15 Hz → velocity and acceleration clamps → Ruckig as the online smoother with the *current measured state* as its start each tick → the dense stream above. Deadman switch required for ACTIVE in teleop. On input loss, Ruckig decelerates to zero at the limits (not an abrupt stop).

## 6. Bench tests that this document depends on

See OPEN_QUESTIONS §3: T3 (dense stream vs sparse), T4 (Makerbase signs, 31H reset behaviour, auto-report), T6 (hold under gravity, Ma), T7 (ST3215 acc unit, SYNC READ, mid-move re-target, LeRobot settings).
