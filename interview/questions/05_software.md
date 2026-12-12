# Questions — PC software: tools, web app, stream mode and testing

## Q-SW-01
- level: basic
- topic: architecture
- type: concept

**Question:** Draw the software architecture of your arm. What runs where, and how do the parts talk?

**Expected answer:**
- Browser (React + TypeScript + three.js via react-three-fiber) talks JSON over a WebSocket `/ws` to a Python server (FastAPI + uvicorn) on `127.0.0.1:8770`.
- The server's `Pilote` thread owns two USB serial links at 115200 baud: ESP32 main board (`firmware/`, J1-J3 over CAN, AS5600 encoders over I2C) and Waveshare servo board (`firmware_servos/`, J4-J6 ST3215 on the servo bus).
- In simulation the same pilot talks to `faux_bras.py`, which speaks the same serial protocol.
- Command-line tools (`tools/bras.py`, `jog.py`, `commande.py`) use the same ports and protocol in blocking mode.
- Cascade: PC plans and streams setpoints at 50 Hz; boards buffer, interpolate and run the tracking law; motor drivers run their own position/current loops.

**Follow-ups:**
- Why is the browser only a client? (all checks on server and boards; UI can reload without affecting motion)
- Where would you put the boundary if you merged the two boards?

**Traps:** Saying the browser sends motor commands, or that the PC closes the position loop. The PC is open-loop on the plan; the loops are on the boards.

## Q-SW-02
- level: basic
- topic: coordination
- type: design-choice

**Question:** Why is the PC the coordinator rather than one of the microcontrollers?

**Expected answer:**
- Two independent controllers with no link between them; the PC is the only device connected to both (two USB ports: CH340 for the main ESP32, CP2102 for the Waveshare).
- The PC must synchronise them, stop one when the other fails, and hold the kinematic model and CAD meshes the ESP32s don't have.
- Planned future: servos on the main ESP32 via a "Bus Servo Adapter (A)" (`LLM_HANDOFF_firmware/CLAUDE.md:45`), one port.
- Stream mode timestamps make the two-board design acceptable: both boards replay the same PC timestamps with the same delay.

**Follow-ups:**
- What do you lose by having the PC in the chain? (soft real time, USB latency, a second failure point)
- What stays on the boards no matter what? (limits, stops, holding rule)

**Traps:** Claiming the PC is needed because the ESP32 is too slow for 50 Hz: the boards run their own 50 Hz loop with CAN and I2C.

## Q-SW-03
- level: basic
- topic: serial protocol
- type: concept

**Question:** Describe the serial protocol between the PC and the boards.

**Expected answer:**
- ASCII, one line per message, 115200 baud. Replies tagged `QUI;`, `DIAG;`, `ETAT;`, `LIMITE;`, `REP;ok|refus;angles;detail`, `EVT;`; multi-line replies end with `...;fin`.
- Blocking commands: `bouge a b c t=S`, `duree a b c` (check only), `jog`, `pas`, `etat`, `diag`, `limites`, `zero`...; any character during a motion stops it.
- Stream: `flux` -> `REP;ok;...;flux actif, retard 100 ms`; then `c <t_ms> a1 a2 a3` every 20 ms; board sends `T;t;m1;m2;m3;tampon_ms;cycle_ms` every 40 ms and optionally `D;...` per cycle; `stop` ends it; any other line also ends it (`firmware/include/flux.h:4-18`).

**Follow-ups:**
- Why text and not binary? (readable in a terminal and in logs; 32 bytes x 50 Hz = 14 % of the link)
- What happens to a `c` line received outside stream mode? (ignored, `firmware/src/main.cpp:357-358`)

**Traps:** Forgetting that a stray character is itself a stop command; that matters for the "one program per port" rule.

## Q-SW-04
- level: basic
- topic: tools
- type: concept

**Question:** What do `bras.py`, `jog.py` and `commande.py` each do?

**Expected answer:**
- `bras.py`: six-axis blocking moves (`bouge`), saved poses (`poses/poses.json`), sequences (`joue FICHIER [--verifie]`), self-test, logging to `logs/bras_*.log`.
- `jog.py`: one axis with the arrow keys; step sizes 0.2/1/5/15/45°; `m`/`M` set limits, `z` sets the zero (confirmation), `q` quits with the axis held, `L` releases one axis (confirmation).
- `commande.py`: sends one raw line to `principal` or `servos` and prints the reply; no check, the firmware decides.

**Follow-ups:**
- Why does `jog.py` read keys with `os.read` instead of `input()`? (arrow = 3-byte escape sequence; buffered stdin hid bytes; bug found at bring-up)
- Why must `jog.py` be closed before running `bras.py`?

**Traps:** Saying `jog.py` enforces limits: it only respects the firmware ceilings because it is the tool used to learn limits.

## Q-SW-05
- level: basic
- topic: web stack
- type: concept

**Question:** Which front-end stack did you use, and how is the 3D arm built?

**Expected answer:**
- React 18, TypeScript 5.6 strict, Vite 5, three.js 0.170, @react-three/fiber 8, @react-three/drei 9 (`webapp/interface/package.json`).
- Seven STL meshes exported from Fusion (`webapp/modele/maillages/`), declared in `apparence.json`, loaded with `STLLoader`.
- The kinematic chain (origins, axes, signs) comes from the server (`/api/modele`), built from `tools/cinematique.py`; each joint is a nested `<group>` rotated about its axis (`Scene.tsx:69-81`).
- Server units mm with Z up; three.js metres with Y up: group rotated −π/2 about X and scaled 0.001 (`Scene.tsx:287`).
- White arm = measured, blue ghost = target, orange = travelled path, dashed blue = planned path.

**Follow-ups:**
- Why is the same chain used for drawing, kinematics and collisions? ("what is checked is what is drawn")
- Is `dist/` committed? Why? (yes, so a user without Node can run the app)

**Traps:** Inventing a URDF or ROS; there is none.

## Q-SW-06
- level: basic
- topic: simulator
- type: concept

**Question:** What does `faux_bras.py` simulate, and why is it important?

**Expected answer:**
- Each board behind the same serial protocol (`qui`, `diag`, `etat`, `limites`, `flux`, `c`, `stop`), same interface as the real link (`ecrire`, `lire`, `fermer`).
- Motor with speed cap, trapezoidal ramp and speed quantisation; optional backlash, encoder error, noise, 12-bit quantisation.
- The stream-mode tracking law, same names and constants as the firmware (`faux_bras.py:95-209`); time advanced in 2 ms sub-steps.
- Uses: run the app without hardware (default mode), develop the tracking law before flashing it, run every integration test.

**Follow-ups:**
- Name a bug the simulator caught before hardware. (wall-clock timestamps turned a 12 ms PC hiccup into an "overspeed" stop)
- What can it not reproduce? (inertia, compliance, friction curves: the J1 oscillation)

**Traps:** Calling it a physics simulation. It is a kinematic/protocol simulator with a simple motor model.

## Q-SW-07
- level: basic
- topic: ports
- type: concept

**Question:** Why the rule "one program per serial port", and how do you check it?

**Expected answer:**
- Linux does not lock ttys: pyserial without `exclusive=True` lets a second process open the port; both then steal each other's bytes.
- The firmware treats stray input as an order: any character stops a `bouge`; any non-`c` line ends a stream.
- Happened on 2026-11-24: `libre J4` via `commande.py` while the web app streamed ended the servo board's stream; web app lost its link; nothing moved.
- Check with `fuser /dev/ttyUSB0 /dev/ttyUSB1` (lists PIDs holding them); click "Déconnecter" in the web app first.

**Follow-ups:**
- How would you enforce it in code? (`serial.Serial(..., exclusive=True)` or a lock file)
- Why `/dev/serial/by-id/...` names? (ttyUSB0/1 swap with plug order; plus `qui` identity check)

**Traps:** Saying the OS refuses the second open; the error message in `bras.py` suggests so, but on Linux it does not.

## Q-SW-08
- level: basic
- topic: stream mode
- type: numbers

**Question:** Give the key timing numbers of stream mode.

**Expected answer:**
- PC setpoint period 20 ms (50 Hz), even at rest (heartbeat).
- Board playback delay 100 ms (120 originally; 80 tried, a few late setpoints; 80/100/120 gave the same line quality).
- Motor target look-ahead 60 ms; board cycle 20 ms; `T;` lines every 40 ms (25 Hz).
- PC silence stop 400 ms; tracking-error stop 5°; overspeed refusal 1.25 x vmax; integral cap 12°.
- Measured: PC period p50 20.0 ms, p99 20.3-20.6 ms; board cycle 11 ms (main), 2 ms (servos).

**Follow-ups:**
- What sets the 400 ms? (long enough to ignore PC hiccups, short enough that a dead PC stops the arm quickly)
- What does the UI's "tampon" number show?

**Traps:** Mixing the 25 Hz UI push and the 25 Hz `T;` line rate with the 50 Hz setpoint rate.

## Q-SW-09
- level: basic
- topic: safety
- type: concept

**Question:** Where are the safety limits enforced, and what does the PC add?

**Expected answer:**
- Firmware: learned joint limits on every target; in stream mode overspeed, 5° setpoint/encoder error, 12° motor/encoder divergence, encoder jumps > 3°, 5 failed reads, 400 ms PC silence, self-test required before `flux`; on exit motors stopped and held.
- PC (web app): tightest of board limit, model range and CAD ceiling (J2 ±95°, J3 ±130°, J5 −94/+93°); 60 mm minimum height of elbow, wrist, flange; mesh collision with 10 mm margin.
- `bras.py`: model-independent worst-case height bound (100 mm), limits checked by the boards through `duree`.
- No script can disable firmware limits; the operator with the e-stop stays in the loop.

**Follow-ups:**
- Why not trust the PC with limits? (generated code, OS, USB: too many ways to be wrong)
- Is the STOP button an emergency stop? (no: WebSocket -> thread pool -> lock -> USB)

**Traps:** Calling the collision check a safety guarantee: it ignores cables, tools, objects, and the model is unverified.

## Q-SW-10
- level: basic
- topic: sequences
- type: concept

**Question:** What does a `.seq` file look like, and how do the CLI and the web app play it differently?

**Expected answer:**
- One instruction per line, `#` comments: `pose NOM [t=S]`, `angles J1..J6 [t=S]` with `=` for unchanged, `attends S`, `allure F` (F times slower, 1..20), `repete N ... fin` (nestable); web app adds `ligne X Y Z [v=MM_S]` (straight tool line, orientation kept).
- `bras.py`: checks everything first (syntax, height, limits via the boards), then stops at every pose.
- Web app: steps blended without stopping, corners rounded; only `attends` stops on the point; preview before playing.
- Errors report the line number; every repo sequence is tested to plan within limits.

**Follow-ups:**
- Why does `demo_lignes.seq` not run in `bras.py`? (`ligne` unknown there)
- What's confusing about `allure`? (in `.seq` it slows down by F; in the web app it is a speed fraction 0.05-1)

**Traps:** Saying the CLI blends steps.

## Q-SW-11
- level: intermediate
- topic: bras.py synchronisation
- type: design-choice

**Question:** In `bras.py`, how do you make steppers and servos start and finish together without a shared clock?

**Expected answer:**
- Ask each board `duree a b c`: it checks the order without moving and returns its minimum duration from its own speed and ramp limits.
- PC takes the maximum (times the sequence `allure`, or `t=S` if longer) and sends `bouge ... t=D` to both (`bras.py:343-370`).
- If any board refuses the check, nothing moves.
- During the move, poll both for `REP;`; if one returns `REP;refus`, send a stop character to the other (`bras.py:378-381`).
- Ctrl+C stops both; axes stay held.

**Follow-ups:**
- What is the residual skew? (time between two writes + USB latency; profile shapes inside D differ per board)
- Why does it stop at every pose, and how does the web app avoid it?

**Traps:** Claiming the tool paths are synchronised: only start and end times are common, intermediate shapes are not.

## Q-SW-12
- level: intermediate
- topic: server concurrency
- type: concept

**Question:** Explain the threading/async model of the web server.

**Expected answer:**
- Main thread: uvicorn asyncio loop; one `ws()` coroutine per browser with a push task (25 Hz) and a receive loop (`app.py:164-206`).
- Each order runs in the thread pool via `asyncio.to_thread(traiter, m)` so planning (about 1-2 s) never blocks the event loop.
- `Pilote` is a daemon thread at 50 Hz with absolute scheduling (`prochain += DT`), re-anchoring after >5 periods late (`pilote.py:656-679`).
- One reader thread per real port feeding a `queue.Queue` (`liaison.py:29-45`); the simulator has no thread, it catches up lazily.
- One `RLock` protects all pilot state; re-entrant because locked methods call `note()` etc.

**Follow-ups:**
- Why is planning done outside the lock, and how is the race handled? (copy state, plan, then re-check `q_ref` unchanged: optimistic concurrency, `pilote.py:359`)
- What does the GIL do to your 50 Hz loop?

**Traps:** Saying asyncio runs the control loop; it does not, it is a plain thread.

## Q-SW-13
- level: intermediate
- topic: timestamps
- type: design-choice

**Question:** Your setpoints are timestamped. With which time, and why?

**Expected answer:**
- With the planned cycle time `t_cycle − t0` (multiples of 20 ms), not wall-clock time (`pilote.py:722-726`).
- If the PC is late then catches up, two lines leave 8 ms apart but stay stamped 20 ms apart, so the board sees a regular trajectory.
- With wall-clock stamps, the board would compute speed over 8 ms: 2.5x too fast -> overspeed refusal -> stop. Seen in simulation before the fix.
- General principle: carry the sample time in the message; the receiver reconstructs on its own clock; jitter only consumes buffer margin.

**Follow-ups:**
- What would happen if the PC skipped a cycle entirely? (gap of 40 ms between stamps; interpolation bridges it if within the buffer margin)
- How does this compare with RTP in audio streaming?

**Traps:** Saying timestamps are for logging only.

## Q-SW-14
- level: intermediate
- topic: clock sync
- type: whiteboard

**Question:** Derive the clock-offset estimator used by the boards and explain the +0.002 ms term.

**Expected answer:**
- Arrival: $t^{local}_{rx} = t^{PC}_k + \theta + d_k$, transit $d_k \ge d_{min}$.
- $t_{rx} - t_k = \theta + d_k$; its minimum over samples is $\theta + d_{min}$: least-delayed packet = best estimate (NTP-like minimum filter).
- Update: $\theta \leftarrow \min(\theta + 0.002, t_{rx} - t_k)$ (`firmware/src/flux.cpp:156-160`).
- The creep (+0.1 ms/s at 50 Hz = 100 ppm) lets the estimate follow a board clock running faster than the PC; slower drift is followed immediately by the min.
- Replay at `now − θ − 100 ms`: effective delay = 100 ms + $d_{min}$; slow packets eat margin instead of shifting playback.

**Follow-ups:**
- How are the two boards synchronised with each other? (same stamps, same delay; skew = difference of their $d_{min}$)
- What if one packet arrives abnormally early? (cannot be earlier than $d_{min}$ physically; a too-large creep would be the risk)

**Traps:** Using an average of $t_{rx} - t_k$: it would include jitter and drift with load.

## Q-SW-15
- level: intermediate
- topic: buffer margin
- type: whiteboard

**Question:** With a 100 ms playback delay and a 60 ms look-ahead, how late can a setpoint arrive before it affects motion?

**Expected answer:**
- At replay time $t$, the board needs setpoints up to $t + 60$ ms for `avance`; the setpoint stamped $t+60$ normally arrived $100 - 60 = 40$ ms earlier.
- Interpolation needs the setpoint after $t+60$, stamped up to 20 ms later: stalls below about 20 ms are invisible.
- 20-40 ms: the look-ahead target briefly holds (`reference()` returns the last value, `flux.cpp:30-43`).
- About 80 ms: the reference itself holds; counted as "en retard" (`flux.cpp:181`).
- 400 ms: stream stops.
- Real arm: p99 20.3 ms, worst 96.6 ms, 0-2 cycles >30 ms per 2-minute pass, all at trajectory start.

**Follow-ups:**
- Why did 80 ms give "quelques consignes en retard"?
- Why does the 100 ms not hurt stability? (no feedback loop goes through the buffer; plan is open-loop)

**Traps:** Saying any stall under 100 ms is harmless; the look-ahead consumes part of the margin.

## Q-SW-16
- level: intermediate
- topic: latency
- type: numbers

**Question:** Estimate the latency from moving a slider to the motor moving.

**Expected answer:**
- Slider throttle 0-70 ms; WebSocket local < 1 ms.
- Next PC cycle 0-20 ms.
- Pursuit profile + 10-sample moving average: group delay $(N-1)/2 \times 20 = 90$ ms.
- Serial: 32 bytes at 11.5 kB/s = 2.8 ms + USB.
- Board playback 100 ms + $d_{min}$.
- Total about 200-300 ms before motion; measurement back to screen about 100-150 ms (`T;` every 40 ms, 25 Hz push, 50 ms display filter).
- Not measured end to end: computed from the code.

**Follow-ups:**
- Which term would you cut first for a teleoperation use case? (the playback delay, then the moving average)
- Why doesn't latency matter for sequences? (path known in advance)

**Traps:** Quoting a measured number; there is none in the repo.

## Q-SW-17
- level: intermediate
- topic: bandwidth
- type: whiteboard

**Question:** Is 115200 baud enough for stream mode? Compute it.

**Expected answer:**
- 8N1 = 10 bits/byte -> 11 520 bytes/s.
- PC -> board: 50 x ~32 bytes = 1.6 kB/s (14 %).
- Board -> PC: `T;` 25 x ~45 bytes = 1.1 kB/s (10 %); `D;` diagnostic 50 x ~115 bytes = 5.75 kB/s (50 %).
- With diagnostics on, ~60 % of the return direction: fine but not free; hence "set `FLUX_DIAGNOSTIC` back to false" in `A_FAIRE.md`.
- A 120-byte line takes ~10 ms on the wire: a blocking print could also lengthen the board cycle.

**Follow-ups:**
- What would you change for 6 axes on one board at 100 Hz? (higher baud or binary frames)
- Does the USB-UART chip limit this? (the UART rate does; USB is much faster)

**Traps:** Forgetting start/stop bits (dividing by 8).

## Q-SW-18
- level: intermediate
- topic: pilot state machine
- type: concept

**Question:** Walk through the states of the pilot, from connect to active.

**Expected answer:**
- `deconnecte` -> `connexion`: `qui` every 1 s until identities match, then `limites` + `etat`; board limits narrowed by model range and CAD ceilings; 10 s timeout.
- `repos`: boards hold the arm; PC polls `etat` every 0.5 s.
- `activer` -> `activation`: `flux` to both; wait for both `REP;ok` with current angles, which become the first setpoint; 4 s timeout or refusal -> back to `repos`.
- `actif`: setpoint every 20 ms; motion modes `tenue`, `poursuite`, `jog`, `trajectoire`.
- Exits: `desactiver` (only when still), `arret_immediat`, a board leaving the stream, an internal error, a lost link.

**Follow-ups:**
- Why can't entering stream mode cause a jump? (first setpoint = measured position; firmware refuses >2° difference)
- What does the firmware require before accepting `flux`? (self-test OK, zeros and limits, motors held, joint still, `flux.cpp:66-100`)

**Traps:** Forgetting that "Diagnostic" may be needed before "Activer" if the board's self-test flag is not set.

## Q-SW-19
- level: intermediate
- topic: override
- type: whiteboard

**Question:** The speed override can change mid-trajectory. Show it can't violate acceleration limits.

**Expected answer:**
- Path $q(\tau)$, played with $\dot\tau = s$.
- $\dot q = q' s$, $\ddot q = q'' s^2 + q' \dot s$.
- Constant $s \le 1$: velocity scales by $s$, acceleration by $s^2$ -> safe if the plan is safe at $s=1$.
- Ramps: $s$ moves in 0.9 s (`RAMPE_TAUX_S`), so $\dot s \le 1.11$/s; extra term $\le v_{max} \cdot 1.11$: J2 $3.85 \times 1.11 = 4.3$°/s² < 5°/s².
- 0.12 s first-order filter on $s$ keeps $\dot s$ continuous (bounded jerk). Pause/soft stop = ramp $s$ to 0: stops on the path (`pilote.py:780-793`).

**Follow-ups:**
- What about J1 and J3? ($9.4 \times 1.11 = 10.4 < 12$; $9.5 \times 1.11 = 10.6 < 12$)
- Why not just stop each joint independently?

**Traps:** Saying acceleration scales linearly with the override.

## Q-SW-20
- level: intermediate
- topic: smoothing
- type: whiteboard

**Question:** Your planner smooths with two moving averages. Relate $T_1 = 0.8$ s to the acceleration limits, and estimate the corner cut.

**Expected answer:**
- A box filter of length $T_1$ on a constant-speed path makes a linear velocity ramp over $T_1$: $a = v/T_1$.
- J2: 3.85/0.8 = 4.8 < 5°/s²; J1: 9.4/0.8 = 11.75 < 12; J3: 9.5/0.8 = 11.9 < 12 (`reglages.py:42-48`). Consistent by design.
- Second box $T_2 = 0.24$ s makes acceleration ramp: jerk ~ $v/(T_1 T_2)$.
- 90° corner at speed $v$: smoothed point at $vT_1(e_2 - e_1)/8$, magnitude $\approx 0.18\, v T_1$; at 20 mm/s: about 2.8 mm (first-order, joint-space smoothing).
- Where acceleration would still be exceeded, the planner slows the raw path locally and re-smooths (up to 12 iterations).

**Follow-ups:**
- What does smoothing in joint space do to a straight tool line? (small deviation; tests require < 0.2 mm)
- Why is the moving average non-causal not a problem here? (offline plan, padded ends)

**Traps:** Confusing these with the pilot's real-time 10-sample average used for sliders and jogs.

## Q-SW-21
- level: intermediate
- topic: dead-man
- type: design-choice

**Question:** How does hold-to-jog stay safe if the network or the browser fails?

**Expected answer:**
- Browser repeats `jog_art`/`jog_cart` every 100 ms while held, sends release on pointer up/cancel/lost capture (`App.tsx:10-32`).
- Server: no repeat for 0.3 s (`JOG_DELAI_S`) -> brake to the stopping point (`pilote.py:764-769`).
- Release target = $p + v|v|/(2 \cdot 0.8 \cdot a_{max})$: decelerate, never jump.
- Collision test on the braking point of the next cycle so the arm stops before the 10 mm margin.
- Fire-and-forget messages without `id`: no reply queue to back up.

**Follow-ups:**
- Does a closed tab stop a planned sequence? (no; motion continues; defensible but should be stated)
- What would you change for a teach pendant?

**Traps:** Saying the browser sends a single "start" and "stop" message.

## Q-SW-22
- level: intermediate
- topic: testing
- type: concept

**Question:** How do you test this without hardware? What do the tests actually prove?

**Expected answer:**
- 46 tests in `tools/` (parser, height guard, pose file, reply parsing, kinematics round trips, sweep on a simulated arm) and 41 in `webapp/tests/` (planner, sequences, cadence stats, pilot in real time on the simulator, serial link through a pty, collisions vs an independent CAD map). All pass (3.5 s and 57 s, run 2026-12-05).
- Every `.seq` file in the repo must plan within speed and acceleration limits (`test_planif.py:146-154`).
- `test_liaison.py` puts the fake boards behind `pty.openpty()` and connects in "reel" mode: real `PortSerie`, reader thread, line framing.
- They prove internal and CAD consistency, not that the model matches the arm (README says so).

**Follow-ups:**
- What isn't tested? (firmware C++, front end, CLI hardware paths, failure injection, physics)
- How would you make the real-time tests deterministic? (inject a clock into the pilot too; `FauxBras` already accepts one)

**Traps:** Claiming the tests validate the tracking law on the real arm.

## Q-SW-23
- level: intermediate
- topic: logging
- type: concept

**Question:** What does the web app log, and how did you keep it usable?

**Expected answer:**
- `webapp_*.log` (events, serial lines, cadence summaries), `telemetrie_*.csv` (per 20 ms: setpoint, measurement, error of 6 axes), `cycles_*.csv` (period, lock wait, compute, writes, board buffer and cycle), `diag_<carte>_*.csv` (`D;` lines per board cycle).
- Error `ecart` compares the measurement with the setpoint of the *same replay time* (T lines carry it), so the 100 ms delay is not counted as error (`pilote.py:580-584`).
- Over 100 MB per day: reduced by scripts to a few numbers, never read whole.
- `BRAS_JOURNAUX` moves logs off the Drive (sync created `.conflict` copies); tests write to a temp dir (`webapp/tests/__init__.py`).

**Follow-ups:**
- What went wrong once with test logs? (simulation lines in the real telemetry file, 15:37-15:46 on the 24th)
- Why no flush per `D;` line?

**Traps:** Saying the error includes the buffer delay.

## Q-SW-24
- level: intermediate
- topic: debugging
- type: debugging

**Question:** The web app says "Liaison perdue avec la carte servos". What do you check?

**Expected answer:**
- Was another program writing to that port? (`fuser`; the 2026-11-24 incident with `commande.py`)
- Physical: USB cable, CP2102 port name under `/dev/serial/by-id/`, 12 V on the servo board.
- Logs: last lines of `webapp_*.log` before the loss; did the board send `REP;refus;...;ARRET : ...` first (a firmware stop) or did the read thread error (`liaison.py:33-38`)?
- Arm state: the other board received `stop` (`pilote.py:545-556`) and holds; the lost board stops after 400 ms of silence and holds.
- Before reconnecting: self-test, look at the arm, then reconnect and activate.

**Follow-ups:**
- What if the board had reset without dropping USB? (PC would not notice: no `T;` freshness watchdog)
- How would you add that watchdog?

**Traps:** Restarting the stream immediately without checking why it stopped.

## Q-SW-25
- level: intermediate
- topic: debugging
- type: debugging

**Question:** Activation fails with "Activation : pas de reponse des cartes" or "premiere consigne a 2.3 deg de la position". What do you check?

**Expected answer:**
- No answer in 4 s: firmware without the `flux` command (needs version 0.2; `qui` shows "(..., flux)"), board busy in a jog session, wrong port.
- Refusal reasons from `REP;refus`: self-test not OK ("autodiagnostic en erreur : envoyer diag"), zero or limits missing, motor free ("envoyer tiens"), encoder unreadable, joint moving during the 5 readings, outside limits.
- First setpoint > 2° from measurement: the PC's `q_ref` is not the board's current angle; normally impossible since the first setpoint comes from the `REP;ok` angles; check that nothing moved the arm between activation and first cycle (e.g. after `libre` and moving by hand, the 2026-11-24 drift).
- After a hand move of a released axis: power-cycle the 24 V (arm supported), then `diag`, then zero check by eye.

**Follow-ups:**
- Why does stream mode, unlike `bouge`, suffer from hand moves? (absolute F5 orders vs the driver's internal reference; hypothesis)
- Where is the 2° threshold? (`FLUX_ECART_DEPART_DEG`)

**Traps:** Raising the threshold to make the error go away.

## Q-SW-26
- level: intermediate
- topic: metrics
- type: whiteboard

**Question:** Define a "real stop" of a wrist servo and derive the speed threshold.

**Expected answer:**
- Servo position resolution 0.088° (4096 steps per turn), readings at 25 Hz.
- A perfect axis at speed $v$ changes reading every $0.088/v$ s; it is "frozen" for 80 ms by construction if $v < 0.088/0.08 \approx 1.1$°/s.
- Definition: frozen ≥ 80 ms **while the setpoint moves faster than 3°/s** (margin ~3 over 1.1).
- Without the threshold, the metric counted sensor quantisation; an evening of conclusions on J2/J3 was wrong and retracted.
- Ripple floor from quantisation: 0.025-0.030°.

**Follow-ups:**
- What is the quantisation noise RMS of a uniform quantiser? ($\Delta/\sqrt{12}$ = 0.025° for 0.088°, which matches the floor)
- How would you measure stops on J1-J3?

**Traps:** Defining a stop as "measurement unchanged between two samples".

## Q-SW-27
- level: intermediate
- topic: jerk investigation
- type: debugging

**Question:** "The arm hesitates along straight lines." How did you find the cause?

**Expected answer:**
- Instrument layer by layer: PC cycle timing (`cycles_*.csv`, cadence summaries), setpoint vs measurement (`telemetrie_*.csv`), board internals (`D;` lines: motor vs encoder per cycle).
- Repeatable trial (`demo_lignes` at 0.5) driven by scripts through the WebSocket; one change per flash, two passes per setting, <15 % = noise.
- Ruled out: PC (20.0 ms, p99 20.6), board cycle (11/2 ms), playback delay, 1 rpm rounding, J2/J3.
- Found: J1 6.5-7 Hz oscillation at 3-6.5°/s only arm stretched, motor at half the joint amplitude, current cap irrelevant; wrists stop-and-go from servo Kp.
- Ask the operator what he saw before showing numbers.

**Follow-ups:**
- Why was a 50 Hz diagnostic needed? (25 Hz telemetry gives Nyquist 12.5 Hz, under 4 samples per 6.75 Hz period; diag doubles it and shows the motor side)
- What's still open?

**Traps:** Claiming it is fixed. J1 is open.

## Q-SW-28
- level: intermediate
- topic: wrists
- type: concept

**Question:** Why did raising the servos' Kp remove the stop-and-go, and why not raise it further?

**Expected answer:**
- ST3215 internal position P loop with Coulomb friction: no motion until $K_p e > F_c$ -> dead band $e_{db} = F_c/K_p$.
- Slow setpoint: wait for error to reach the dead band, jump, stop.
- Kp 32 (factory) -> 64 on J5, 96 on J6: real stops per pass 8-14 -> 0-6 (J5), 25-30 -> 0-3 (J6); 5826 cycles without an 80 ms stop or failed read.
- Kp 16 worse (bigger jumps); Kp 96 on J5 quivers one step at rest (limit cycle with 0.088° quantisation): J5 stays 64.
- Written into the servo EEPROM (register 21) with the new `kp` command; not stored in the repo.

**Follow-ups:**
- Why is "stored in the servo, not in the repo" a risk? (a replaced servo silently returns to 32)
- What about Kd (register 22)?

**Traps:** Saying the PC's tracking gain was changed: the change was inside the servo.

## Q-SW-29
- level: intermediate
- topic: mistakes
- type: behavioral

**Question:** Tell me about a fix that looked good on paper but made the robot worse.

**Expected answer:**
- The servo "anti stick-slip" firmware change: push the target ahead by a friction offset, refuse small reversals, minimum speed 6 steps/s.
- It reduced the mean tracking error, but J5 real stops per pass went from 8 to 36, then 57 with a doubled push (`firmware_servos/include/config.h:122`).
- Jibs saw it by eye before the numbers showed it; the fix was neutralised through its constants.
- Lessons: pick the metric that matches the complaint (stops, not mean error); ask the operator what he saw; one change per flash, two passes per setting; <15 % difference = noise.
- The actual fix was simpler: raise the servo Kp (64 / 96).

**Follow-ups:**
- Why does a mean-error metric hide stick-slip?
- Why leave the code in, neutralised, rather than delete it? (decision still open in `A_FAIRE.md`)

**Traps:** Presenting only successes.

## Q-SW-30
- level: intermediate
- topic: mistakes
- type: behavioral

**Question:** Give an example where your measurement, not the robot, was wrong. How did you handle it?

**Expected answer:**
- The first "stop" count included frozen readings caused by sensor resolution (0.088° at 25 Hz) at low speed.
- All conclusions on J2 and J3 before midnight on 2026-11-24 were wrong because of it.
- Redefined the metric (frozen ≥ 80 ms while setpoint > 3°/s), recomputed the earlier runs, wrote the retraction in the journal.
- Process change: written definitions in the `essai-flux` procedure; compute what a perfect system scores before trusting a metric; ask for the numbers, not interpretations, when delegating analysis.

**Follow-ups:**
- How do you now validate a new metric? (run it on an ideal/simulated signal first)
- What else did the journal record as a mistake? (64 microsteps, J4 sign back and forth, flash under power moved J2)

**Traps:** Minimising it; the honest retraction is the strong answer.

## Q-SW-31
- level: intermediate
- topic: ownership
- type: behavioral

**Question:** Much of this code was written with an AI coding agent. What exactly is yours, and how did you keep it under control?

**Expected answer:**
- Mine: requirements, architecture decisions, the safety rules (limits in firmware, always hold, power off before flash, one axis released at a time, no motion without explicit order), every test on the arm, every physical verdict (zeros, directions, "it hesitates").
- Controls: written rules loaded every session (`LLM_HANDOFF_firmware/CLAUDE.md`), simulator + 87 offline tests before hardware, verified vs assumed tracked in every doc, dated journals including the agent's mistakes, procedures (`.claude/skills/`) written after incidents.
- Examples where I overruled: the 25° wrong J2 zero seen by eye; the anti stick-slip regression seen by eye; the J2 "slipping transmission" diagnosis I did not believe and the test proved me right.
- I can explain every file: be ready to walk through `pilote.py` and the stream protocol.

**Follow-ups:**
- Pick one function and explain why it is written that way.
- What would you do differently next time?

**Traps:** Either hiding the AI use (the README states it) or claiming no understanding of the code.

## Q-SW-32
- level: deep
- topic: J1 oscillation
- type: whiteboard

**Question:** J1's oscillation has a fixed frequency and an amplitude proportional to speed. Give a model and check it with numbers.

**Expected answer:**
- Stick-slip on a compliant drive: motor -> belt/gearbox (stiffness $k$) -> load inertia $J$ with static > sliding friction. Spring winds up, load slips, sticks: frequency ~ $\sqrt{k/J}$, independent of speed; disappears above a critical speed (fades towards 7.5°/s).
- If joint speed swings 0..2v sinusoidally at $\omega$: position amplitude $v/\omega$, RMS $v/(\omega\sqrt2)$.
- $v$ = 3°/s, $\omega = 2\pi \cdot 6.75 = 42.4$ rad/s -> amplitude 0.071°, RMS 0.050°; measured encoder ripple 0.062° at the low end; doubles at 6°/s as observed.
- Stretched arm = larger $J$ about J1 -> mode lowered into the excited range; vertical arm: absent.
- Motor also oscillates (half amplitude): the driver yields too; 1.73° backlash probably in the 10:1 gearbox.
- Consistency check, not proof: $k$, $J$, friction never identified.

**Follow-ups:**
- What experiment would distinguish stick-slip from a control-loop oscillation? (zero the PC-side P gain; change driver damping; change inertia with a mass; check if frequency moves as $1/\sqrt{J}$)
- Why didn't more current help?

**Traps:** Calling it "USB jitter" or "the PC"; both were measured and ruled out.

## Q-SW-33
- level: deep
- topic: control theory
- type: concept

**Question:** Explain feed-forward plus feedback in your stream-mode law, and why there is no derivative term.

**Expected answer:**
- Speed sent = setpoint velocity (feed-forward) + $K_p$ x motor position error ($K_p$ = 6 /s); target = setpoint 60 ms ahead so the driver never decelerates between orders.
- Slow integral on the joint encoder ($K_i$ = 2 /s, dead band 0.10°, cap 12°) corrects backlash and belt stretch.
- Pure P on a ramp leaves $e_{ss} = v/K_p$ (9.4/6 = 1.6° on J1); feed-forward removes it: measured error < 1° on all axes on `carre_3_cotes`.
- P loop around an integrator: time constant $1/K_p$ = 0.17 s, crossover ≈ 1 Hz, far below 6.75 Hz.
- No D: damping is in the drivers' loops; differentiating noisy AS5600 readings at 50 Hz amplifies noise; feed-forward is a "D on the setpoint" without differentiating the measurement (`NOTES_RAPPORT.md`).

**Follow-ups:**
- Were the gains tuned by a method? (no identification, no margins computed: chosen then tried; say so)
- What's the phase lag of the 20 ms ZOH at 6.75 Hz? ($\omega T/2$ = 0.42 rad = 24°)

**Traps:** Calling it a PID; it is FF + P + slow I with anti-windup.

## Q-SW-34
- level: deep
- topic: performance
- type: debugging

**Question:** Your logs show a 97 ms PC cycle at the start of every sequence. Diagnose it.

**Expected answer:**
- `webapp_2026-11-24.log` 00:35: 97 ms cycle in `tenue` with 0 ms lock wait during planning, then 97 ms with 71.7 ms lock wait right after "depart".
- First: planning (~1-2 s of Python/NumPy) in the thread pool starves the pilot thread through the GIL (lock wait 0, compute small).
- Second: `executer()` holds the RLock while computing `trace_outil()` (16.5 ms for `demo_lignes` offline) and setting up the trajectory.
- Harmless: arm at rest or starting from 0 speed; buffer absorbs it.
- Fix: compute `trace_outil()` before taking the lock; plan in a process instead of a thread, or yield; already in `A_FAIRE.md` as low priority.

**Follow-ups:**
- How did you instrument lock wait vs compute vs writes? (`_noter_cadence`, `pilote.py:448-469`)
- Why also log GC pauses? (to rule out the collector: max 1.7 ms)

**Traps:** Blaming the garbage collector without evidence.

## Q-SW-35
- level: deep
- topic: robustness
- type: design-choice

**Question:** What failure modes are not handled by the PC software today?

**Expected answer:**
- No watchdog on `T;` freshness: a board resetting without USB loss would ignore `c` lines (`main.cpp:357-358`) while the PC keeps streaming and displaying stale angles.
- Closing the browser does not stop a planned trajectory or a mouse target.
- Software STOP waits for the pilot lock (e.g. during the 7-step bisection in `viser_outil` or `executer`).
- `bras.py`/`commande.py` open ports with default DTR/RTS, whereas `jog.py` and `liaison.py` avoid toggling them; their own comments say opening can reset the board.
- No exclusive port lock.
- Mitigation: firmware limits and 400 ms silence stop, e-stop on both rails (never tested on purpose).

**Follow-ups:**
- Which one would you fix first and how?
- How would you test failure injection? (pty bridge that drops or resets the fake board)

**Traps:** Claiming the system is fail-safe in all cases.

## Q-SW-36
- level: deep
- topic: Cartesian jog
- type: concept

**Question:** How does Cartesian jog work near singularities, and how do you keep the tool on its line?

**Expected answer:**
- Ramped tool twist (160 mm/s², 90°/s²), optional tool frame.
- Desired displacement = twist·DT + recall term $K(p_{ideal} - p)$ ($K$ = 4 /s, `JOG_GAIN_RAPPEL`) so drift is pulled back to the ideal line.
- Damped least squares via SVD on the weighted Jacobian (rotations weighted by 150 mm): damping only when smallest singular value < 0.9 (`pilote.py:883-887`).
- All joints scaled together to respect speed limits: the gesture slows uniformly (`pilote.py:889-891`).
- Limits, height and collision checked every cycle; stop with a reason.
- Test: Cartesian jog up stays within 0.5 mm off-axis (`test_pilote.py`).

**Follow-ups:**
- Why weight rotations by a length? (mix mm and rad in one least-squares problem)
- Why is the zero pose bad for jogging? (singular: arm vertical)

**Traps:** Saying the pseudo-inverse is used without damping.

## Q-SW-37
- level: deep
- topic: simulator fidelity
- type: design-choice

**Question:** The tracking law exists twice, in C++ and in Python. How do you keep them identical, and what are the risks?

**Expected answer:**
- Same names and constants, comments in both files say "if you change one, change the other" (`faux_bras.py:11-13`, `flux.cpp:8-9`).
- Nothing automatic checks equivalence; small existing divergence: buffer 32 vs `FLUX_TAMPON` 24; simulator "realistic" J1 backlash 0.2° vs 1.73° measured.
- Risk: a firmware tuning (e.g. Kp change, `FLUX_ACCELERATION`) not mirrored -> simulation no longer predicts the arm.
- Fix: shared test vectors (inputs/outputs recorded from the firmware's `D;` lines replayed through `Suivi`), or compile the C++ law natively and call it from Python.

**Follow-ups:**
- Could you replay real `diag_*.csv` logs through the Python law? What would that validate?
- Why not just run the firmware in an emulator?

**Traps:** Claiming the simulator validated the law on the real arm.

## Q-SW-38
- level: deep
- topic: web app vs desktop
- type: design-choice

**Question:** Why a web app with a Python server instead of a desktop GUI or ROS?

**Expected answer:**
- Browser gives a GPU 3D view (three.js) of the real CAD meshes, runs anywhere, no install for the viewer.
- Clean split: the server owns the hardware and the 50 Hz loop; the UI can crash, reload or be opened twice without affecting motion.
- The WebSocket is scriptable: diagnostic scripts drive the app exactly like the browser (`pilote_essai.py` with `wsproto`).
- Python reuses `tools/cinematique.py` and `bras.py`, NumPy/SciPy for kinematics and KD-trees.
- ROS would add a large framework for 2 serial ports and one user; MoveIt planning is overkill for a 6-axis desktop arm with custom firmware. Costs of the web choice: Node toolchain to modify the UI, extra layer before STOP.

**Follow-ups:**
- When would ROS 2 become worth it? (multiple robots, perception, standard tools like RViz/MoveIt, team)
- Security? (bound to 127.0.0.1 only)

**Traps:** Dismissing ROS without trade-offs.

## Q-SW-39
- level: deep
- topic: code quality
- type: design-choice

**Question:** If you had a week to improve the PC code, what would you do?

**Expected answer:**
- Telemetry-freshness watchdog (stop if no `T;` for ~200 ms while active).
- Exclusive serial open and consistent DTR/RTS handling in every tool.
- One source for port names and geometry (`HAUTEUR_EPAULE` exists in `bras.py` and `cinematique.py`); one sequence parser; rename the two meanings of *allure*.
- Move `trace_outil()` and other heavy work out of the lock; split `pilote.py` (942 lines) by motion mode.
- `pyproject.toml` with dependencies; FastAPI lifespan instead of `on_event`; remove dead settings (`ECART_AVERT_DEG`, `JOG_AMORTI`).
- Deterministic tests with an injected clock; failure-injection tests through the pty bridge; equivalence test firmware vs simulator.
- Fix stale docs (stream mode "never tried", test counts, "120 ms" buffer).

**Follow-ups:**
- Which of these affects safety? (watchdog, exclusive open, DTR/RTS)
- How do you prioritise against the J1 oscillation?

**Traps:** Proposing a rewrite.

## Q-SW-40
- level: deep
- topic: collisions in the loop
- type: concept

**Question:** Collision checking takes 1.6 ms median and 8 ms worst per pose. How do you fit it in a 20 ms loop, and what is checked when?

**Expected answer:**
- Point clouds sampled every 4 mm on each mesh, KD-trees (`scipy.spatial.cKDTree`), bounding-sphere pre-filter; 10 mm margin; my offline timing ~1.7 ms per pose.
- Manual modes: one check per cycle, on the braking point (`pilote.py:818-834`) so the arm stops before the margin; jog checks the next pose with "may move away if already inside" (`collisions.py:221-244`).
- Planned trajectories: checked at planning time on every 5th sample (100 ms) of the smoothed path (`planif.py:246-247`), not re-checked during execution.
- Without SciPy or meshes the detection is inactive and the log says so.
- Limits: neighbours not checked (axis ceilings instead), no cables/tools/objects, model unverified on the arm.

**Follow-ups:**
- Could a collision hide between two checked samples? (at most ~1° of J1 per 100 ms; small vs 10 mm at these reaches, but not zero)
- How was the detector validated? (1485-cell J2 x J3 map from python-fcl, same result)

**Traps:** Saying the trajectory is checked every cycle during execution.
