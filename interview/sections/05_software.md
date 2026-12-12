# PC software: tools, web app, stream mode and testing

This section covers everything that runs on the Linux PC: the command-line tools in `tools/`, the browser application in `webapp/` (Python server + React/three.js interface), the simulator that stands in for the two boards, the 50 Hz stream mode (*mode flux*) seen from the PC, the investigation of the jerks (*saccades*) of November 24-25, and the test strategy. The firmware internals (CAN driver, encoder reading, the tracking law in C++) belong to the Firmware section; the forward/inverse kinematics, the Jacobian maths, the planner's smoothing and the collision geometry belong to the Kinematics section. Here they appear only at the interface level: what goes in, what comes out, how long it takes.

Legend used throughout:

- **[measured]**: measured on the real arm, with the file where the number comes from;
- **[implemented, not verified]**: in the code, exercised in simulation or tests only;
- **[theory]**: general background, not specific to this project.

All file references are `path:line` in the working tree of 2026-12-05 (uncommitted changes included).

## 1. The big picture

::: numbers
**Key numbers.**

| Quantity | Value | Where |
|---|---|---|
| Setpoint period PC -> boards | 20 ms (50 Hz) | `webapp/serveur/reglages.py:33` |
| State pushed to the browser | 40 ms (25 Hz) | `webapp/serveur/reglages.py:34` |
| Playback delay on the boards (*retard de lecture*) | 100 ms (was 120) | `firmware/include/config.h:153` |
| Look-ahead of the motor target (*avance*) | 60 ms | `firmware/include/config.h:154` |
| PC silence that stops the boards | 400 ms | `firmware/include/config.h:155` |
| Measurement line `T;` from each board | every 2 cycles = 40 ms (25 Hz) | `firmware/include/config.h:184` |
| Serial link | 115200 baud, one ASCII line per message | `webapp/serveur/reglages.py:30` |
| Web server | FastAPI + uvicorn on `127.0.0.1:8770` | `webapp/lancer.py:22,44` |
| PC cycle period on the real arm | p50 20.0 ms, p99 20.3 to 20.6 ms | `logs/webapp_2026-11-24.log`, README |
| Offline tests | 46 (`tools/`) + 41 (`webapp/tests/`), all pass (run 2026-12-05) | |
:::

The PC software has two generations that coexist:

1. **Blocking command tools** (November 17-18, bring-up): `tools/bras.py`, `tools/jog.py`, `tools/commande.py`. They send one high-level command (`bouge`, `jog`, `etat`, `diag`...) and wait for the board's answer. Each board plans and executes its own motion profile. Motion stops at every pose.
2. **The web app and stream mode** (from November 21, used on the real arm from November 24): the PC plans continuous trajectories, generates one timestamped setpoint per board every 20 ms, and the boards only follow. This is what gives straight tool lines and blended sequences.

Both talk to the same two firmwares over the same USB serial ports, with the same text protocol; stream mode just adds three messages (`flux`, `c ...`, `stop`) and two board-to-PC lines (`T;...`, `D;...`).

## 2. Architecture: who owns what

### 2.1 Block diagram

```text
                    Browser (React + three.js)            diagnostic scripts
                    webapp/interface/src/*                tools/diagnostic_flux/*.py
                          |  WebSocket /ws (JSON)              |  same WebSocket
                          |  GET /api/modele, /maillages/*.stl |
                          v                                    v
 +-------------------------------- PC (Linux, Python) ----------------------------------+
 |  uvicorn/asyncio event loop (main thread)                                             |
 |    app.py : one handler per browser = push task (25 Hz) + receive loop                |
 |             each order -> asyncio.to_thread(traiter)  (thread pool)                   |
 |                                   |  method calls under Pilote.verrou (RLock)          |
 |  Pilote thread (daemon, 50 Hz)    v                                                   |
 |    pilote.py : state machine, setpoint generation, checks, logs                       |
 |      uses planif.py (trajectories), modele.py (FK/Jacobian), collisions.py (meshes)    |
 |      owns two "liaisons" with the same interface: ecrire(), lire(), fermer()           |
 |         |                                  |                                           |
 |   PortSerie (liaison.py)              FauxBras (faux_bras.py)  <- simulation mode       |
 |   + 1 reader thread per port          stepped lazily, 2 ms sub-steps                   |
 +---------|-----------------------------|-----------------------------------------------+
           | USB serial 115200 (CH340)    | USB serial 115200 (CP2102)
           v                              v
   ESP32 main board (firmware/)     Waveshare ESP32 servo board (firmware_servos/)
     CAN -> 3 x MKS SERVO42D/57D      serial bus 1 Mbit/s -> 3 x ST3215
     I2C -> TCA9548A -> 3 x AS5600      (J4 = ID 4, J5 = ID 6, J6 = ID 5)
       J1, J2, J3                          J4, J5, J6
```

Ownership rules, which are the core of the design:

| Concern | Owner | Why |
|---|---|---|
| Joint limits, overspeed, tracking-error stop, silence watchdog, "always hold" | **firmware** | Safety must not depend on the PC software being right (README "Safety model"). |
| Trajectory shape (smoothing, acceleration limits, straight lines, blending) | **PC** (`planif.py`) | Needs kinematics, numpy, the CAD meshes; easy to change and test. |
| Time base for all six axes | **PC** (timestamps in `c` lines) | The two boards have no link to each other. |
| Closing the loop on joint encoders (J1-J3) | **main firmware** | Needs CAN and I2C reads at 50 Hz without USB in the loop. |
| Current/position loops of the motors | **MKS drivers / ST3215** | Factory loops; the project does not touch torque. |
| Collision and minimum height | **PC** (in addition to firmware limits) | Needs the 3D model. |
| Which program may use a serial port | **the operator** (rule "one program per port") | Linux does not enforce it (section 2.5). |

### 2.2 Why the PC is the coordinator today

The arm has two controllers that cannot talk to each other: the ESP32 DevKit (CAN + encoders, J1-J3) and the Waveshare "Servo Driver with ESP32" (servo bus, J4-J6). Each one appears as its own USB serial port (CH340 for the main board, CP2102 for the Waveshare). The only thing connected to both is the PC, so the PC must:

- **synchronise** the two boards (common duration in `bras.py`, common timestamps in stream mode);
- **stop the other board** when one fails (`tools/bras.py:378-381`, `webapp/serveur/pilote.py:645-652`);
- **hold the model** (kinematics, meshes) that neither ESP32 has the resources or the code for.

The project notes plan to merge everything onto one ESP32 when a "Bus Servo Adapter (A)" arrives (`LLM_HANDOFF_firmware/CLAUDE.md:45`): the servo bus would then hang off the main ESP32 and the PC would talk to a single port. Not done; not documented further in the repo.

::: why
**Why this choice.** It was the fastest path with the hardware on the bench: the Waveshare board already speaks the ST3215 protocol, and adding a second USB cable cost nothing. The price is paid in software: two ports to open, identify (`qui`), keep in step and tear down consistently. Stream mode turned this weakness into something clean: since every setpoint carries a PC timestamp and each board replays it at "PC time + fixed delay", the six axes are synchronised without any board-to-board link (section 7.3).
:::

### 2.3 Two serial protocols on the same port

Both firmwares share one line-based ASCII protocol, 115200 baud, one command per line (`GUIDE_UTILISATION.md` section 7). Replies start with a tag: `QUI;`, `DIAG;`, `ETAT;`, `LIMITE;`, `REP;ok;...` or `REP;refus;...`, `EVT;`, and in stream mode `T;` and `D;`. Multi-line replies end with a `...;fin` line (`DIAG;fin`, `ETAT;fin`, `LIMITE;fin`).

| Mode | PC sends | Board answers | Used by |
|---|---|---|---|
| Blocking | `bouge a b c t=S`, `duree a b c`, `jog J2`, `pas 5`, `etat`, `diag`, `limites`, `zero`... | `REP;ok;J1 x, J2 y, J3 z;duree 5.32` etc. **Any character received during a motion stops it.** | `bras.py`, `jog.py`, `commande.py`, `balayage_encodeurs.py` |
| Stream (*flux*) | `flux`, then `c <t_ms> <a1> <a2> <a3>` every 20 ms, then `stop` | `REP;ok;...;flux actif, retard 100 ms`, then `T;<t>;<m1>;<m2>;<m3>;<tampon_ms>;<cycle_ms>` every 40 ms, optional `D;...` every 20 ms, finally `REP;ok;...;flux termine (...)` or `REP;refus;...;ARRET : <raison>` | web app, diagnostic scripts |

Protocol definition: `firmware/include/flux.h:4-18`. Inside the stream loop, any line that is not `c ...` ends the stream (`firmware/src/flux.cpp:133-135`): `stop` cleanly, anything else as "commande recue pendant le flux". A `c` line received outside stream mode is silently ignored (`firmware/src/main.cpp:357-358`).

::: why
**Why ASCII lines and not a binary protocol.** At 50 Hz with three floats per board, a text line like `c 123460 12.345 -4.210 75.000` is about 32 bytes, i.e. 1.6 kB/s, 14 % of a 115200-baud link (11.5 kB/s). Text is human-readable in a serial terminal, in the logs, and in `commande.py`; the cost (parsing with `sscanf`, a few bytes more) is irrelevant here. A binary framed protocol with CRC would be the step up if the link got busier (see the `D;` diagnostic load in section 7.6).
:::

### 2.4 Thread and async model of the server

Read from `webapp/serveur/app.py`, `pilote.py`, `liaison.py`:

| Execution context | What runs there | Rate |
|---|---|---|
| Main thread: uvicorn asyncio loop | HTTP (`/api/modele`, static files), one `ws()` coroutine per browser (`app.py:164-206`) | event-driven |
| One asyncio task per browser | `pousser()`: snapshot of the state, JSON, send (`app.py:169-188`) | every 40 ms |
| Default thread pool | each received order: `await asyncio.to_thread(traiter, m)` (`app.py:196`) | per order |
| `Pilote` thread (daemon) | `run()`: read lines, state machine, generate one setpoint, write it, log (`pilote.py:656-679`) | 50 Hz, absolute schedule |
| One reader thread per real port | `PortSerie._lecture`: reads bytes, splits lines, puts them in a `queue.Queue` (`liaison.py:29-45`) | blocking read, 20 ms timeout |
| Simulation | no thread: `FauxBras._avancer` catches the physics up to "now" in 2 ms sub-steps each time the pilot calls `ecrire()` or `lire()` (`faux_bras.py:292-306`) | lazily |

All shared state lives in the `Pilote` object and is protected by one re-entrant lock, `self.verrou = threading.RLock()` (`pilote.py:55`). Re-entrant because locked methods call other locked methods (`note()` is called from inside `connecter()`, `_perte()`, etc.).

Three design details an interviewer may probe:

1. **Heavy work outside the lock.** `planifier()` copies the start state under the lock, then plans without it (`pilote.py:343-351`); planning `demo_lignes` takes about 0.9 s on this PC (my offline timing) and 2.2 s on the real-arm session (from the log, between order and "depart"). `executer()` then re-takes the lock and refuses if the position moved meanwhile: "la position a change pendant le calcul : recommencer" (`pilote.py:359-360`). This is optimistic concurrency: compute without holding the lock, validate before committing.
2. **Absolute scheduling of the 50 Hz loop.** `prochain += DT` then sleep until `prochain` (`pilote.py:674-679`), not `sleep(DT)` after the work. The period therefore does not drift with the work time. If the loop falls more than 5 periods behind, it re-anchors on "now" instead of firing a burst of catch-up cycles (`pilote.py:676-677`).
3. **The loop never dies.** Any exception inside a cycle is caught, logged, the boards are sent `stop`, and the pilot goes back to rest (`pilote.py:666-671`).

::: theory
**Background: Python, the GIL and soft real time.** CPython runs one thread at a time (the Global Interpreter Lock); a thread that computes in pure Python can delay another one by up to the switch interval (5 ms by default) at each hand-over, and longer if it holds the GIL in C code. The garbage collector can also pause a thread. A 50 Hz loop in Python is therefore *soft* real time: usually on time, occasionally late. This design accepts that because the hard real-time part is on the boards, and the 100 ms playback buffer absorbs PC lateness (section 7.4). It also measures it: `gc.callbacks` records every GC pause (`pilote.py:86,438-446`), and each cycle logs its period, lock wait, compute time and serial write time (`pilote.py:448-491`).
:::

::: numbers
**Measured PC timing on the real arm [measured]** (`logs/webapp_2026-11-24.log`, `demo_lignes` passes of 5825 cycles each, around 23:41 to 00:37):

- period p50 20.0 ms, p99 20.3 ms, p99.9 20.7 to 21.1 ms;
- 0 to 2 cycles over 30 ms per pass, worst 96.6 ms, none over 100 ms;
- GC: 3 pauses per pass, worst 1.7 ms;
- `T;` lines arrive every 40.0 ms (p50), p99 40.5 to 41.8 ms, worst 115 ms.
:::

::: pitfall
**Where the slow cycles come from (found while writing this section, from the log).** The few slow cycles are not random: they sit at the *start* of each trajectory. Example at 00:35 (`logs/webapp_2026-11-24.log`): at 00:35:07.923 a 97 ms cycle in state `tenue` with 0 ms lock wait (the planner was running in the thread pool and starving the pilot thread through the GIL), then at 00:35:10.115, right after "sequence demo_lignes : depart", a 97 ms cycle with **71.7 ms lock wait** (`executer()` holds the lock while computing `trajet.trace_outil()`, about 16.5 ms for this sequence in my offline timing, plus the rest of its work). The arm is at rest or just starting at those instants, so it is harmless, and it is consistent with the journal's conclusion that the PC is not the cause of the jerks. `A_FAIRE.md` already lists "sortir `trace_outil()` du verrou" as low priority.
:::

### 2.5 "One program per serial port", and why `fuser`

Rule (`GUIDE_UTILISATION.md` section 3, skills `flasher-carte` and `essai-flux`): only one program may use a board's port at a time; before any terminal command, check `fuser /dev/ttyUSB0 /dev/ttyUSB1` prints nothing, and click "Déconnecter" in the web app first.

Why it matters, in three layers:

1. **Linux does not lock serial ports.** pyserial opens a tty without an exclusive lock unless `exclusive=True` is passed; none of the tools pass it. A second program therefore opens the port *successfully*, and the two readers steal each other's bytes. (The error message in `tools/bras.py:277-278` and `pilote.py:165-166` suggests a busy port would fail to open; on Linux it will not, which is exactly why the rule exists. I infer this from pyserial's documented default; not tested on the bench.)
2. **The firmware treats stray input as an order.** In blocking mode any character stops a motion; in stream mode any non-`c` line ends the stream.
3. **It happened [measured].** On 2026-11-24 a `libre J4` sent through `tools/commande.py` while the web app was streaming was taken by the servo board as an end of stream; J4 was not released and the web app reported "Liaison perdue avec la carte servos" (memory note `feedback-un-programme-par-port`). Nothing moved.

`fuser` lists the PIDs that have a file open, so it is the quickest way to see whether the web app (or a forgotten `jog.py`) still holds the port.

::: why
**Why stable port names.** All tools use `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` (main board, CH340) and `/dev/serial/by-id/usb-Silicon_Labs_CP2102_...` (servo board) instead of `ttyUSB0/1`, which swap depending on plug order (`tools/jog.py:43-46`). On top of that every program checks identity with `qui` (`QUI;bras6dof-principal` / `QUI;bras6dof-servos`) before doing anything, and the web app says "Les deux ports sont-ils inverses ?" if the answer is wrong (`pilote.py:590-595`).
:::

## 3. The command-line tools

### 3.1 `tools/bras.py`: six axes, poses, sequences

Run as `uvx --from pyserial python3 tools/bras.py <commande>` (`uvx` gives an ephemeral environment with pyserial). Commands: `etat`, `diag`, `bouge J1..J6 [t=S]` (`=` keeps an axis), `pose liste|enregistre|va|supprime`, `joue FICHIER [--verifie]` (`tools/bras.py:8-18`).

**Structure.** The file is split in two halves on purpose: "Parties sans materiel" (pure functions: parsing, height guard, pose file, reply parsing; `bras.py:65-251`) and "Parties avec materiel" (`Journal`, `Carte`, `Bras`; `bras.py:254-424`). `import serial` is done inside `Carte.__init__` (`bras.py:272`) so the tests import the module without pyserial. And `main()` refuses everything that can be refused **before opening the ports** (`bras.py:432`): a typo in a sequence never touches the arm.

**The six-axis abstraction.** `CARTES` maps each board to its port, expected identity and axes (`bras.py:47-48`). `Bras.angles()` asks `etat` on both boards and merges the `ETAT;Jx;...;articulation 12.34 deg` lines (`bras.py:333-341`, parser `bras.py:234-243`); a missing axis is an error ("zero non defini, ou carte muette").

**Synchronising steppers and servos without a shared clock** (`Bras.aller`, `bras.py:357-394`):

```text
 PC                          main board (J1-J3)            servo board (J4-J6)
 |-- etat / etat ----------->|  angles                      |  angles
 |   height guard (PC)        |                              |
 |-- duree a b c ----------->| checks, no motion            |
 |<- REP;ok;...;duree 7.10 --|                              |
 |-- duree d e f ------------------------------------------>| checks, no motion
 |<- REP;ok;...;duree 2.40 ---------------------------------|
 |   D = max(7.10, 2.40) x allure, or t=S if longer          |
 |-- bouge a b c t=7.10 ---->| executes in 7.10 s           |
 |-- bouge d e f t=7.10 ----------------------------------->| executes in 7.10 s
 |   poll both for REP; if one answers REP;refus -> send "\n" (stop) to the other
```

Each board computes its own minimum duration with its own speed and ramp limits, the PC takes the maximum, and both boards receive the same duration, so all six axes start and finish together (`bras.py:343-355,366-370`). If any board refuses the check, nothing moves. The start skew between boards is the time between two serial writes (sub-millisecond on the PC side, plus USB latency); the shapes of the velocity profiles inside the duration are each board's own.

**Error handling.**

- `Erreur` is the one exception class whose message is shown verbatim to the user (`bras.py:61-62,494-497`).
- If one board stops on its own (`REP;refus`), the PC immediately stops the other (`bras.py:378-381`) and reports "mouvement arrete, axes tenus sur place" (`bras.py:392-393`).
- `Ctrl+C` sends a stop character to both boards, waits 1.5 s, drains replies, and says the axes stay held (`bras.py:382-389`).
- Every command and every reply is logged with a millisecond timestamp in `logs/bras_YYYY-MM-DD.log` (`bras.py:258-267`).

**Height guard** (`hauteur_outil_mini`, `bras.py:69-83`): a deliberately pessimistic bound that does not trust the (then unverified) kinematic model. It takes the worse of the two possible senses of J3 relative to J2 and assumes the tool points straight down from the wrist; refuses below 100 mm above the base (`bras.py:58`). The web app uses a different, model-based guard (60 mm on elbow, wrist and flange, `planif.py:64-68`); see section 10.

**Sequences** (`analyser_sequence`, `bras.py:120-197`): a small recursive-descent parser of a line-based language:

```text
pose NOM [t=S]                 go to a saved pose
angles J1 J2 J3 J4 J5 J6 [t=S] "=" keeps an axis
attends S                      pause, arm held (0..600 s)
allure F                       multiply minimum durations (1 = fastest .. 20)
repete N ... fin               repeat (1..100), nestable
# comment
```

Errors carry the line number. A bug in repeated blocks (shared lists between copies) was found by the tests before any run on the arm (`JOURNAL_2026-11-17_18.md` line 61; fix visible at `bras.py:151-152`). `joue` first checks the whole sequence without moving: syntax, height guard at every step following the pose, then each step's limits *by the boards themselves* through `duree` (`bras.py:396-406`). Then it plays step by step, stopping at each pose.

**Poses**: `poses/poses.json`, a plain JSON dict name -> six angles (current file: `droit`, `reverence`, `salut`, `tete_haute`). The web app reads and writes the same file through the same functions (`app.py:19,31-35,150`).

### 3.2 `tools/jog.py`: keyboard jog, zeros and limits

Used to learn limits and zeros axis by axis (`tools/jog.py:12-22`): arrow up/down = one step, left/right = step size among 0.2, 1, 5, 15, 45 degrees, `m`/`M` = current position becomes low/high limit, `z` = new zero (asks for `o` confirmation, because existing limits shift with it), `0` = go to zero, `q` = quit with the axis **held**, `L` = release this one axis (confirmation required), any key during a motion = immediate stop.

Details worth knowing:

- **Raw terminal and direct `os.read`.** The terminal is put in raw mode (`tty.setraw`) and restored in `finally` (`jog.py:149-151,192-193`). Keys are read with `select` + `os.read` on the file descriptor (`jog.py:74-90`) because an arrow key arrives as 3 bytes (`ESC [ A`) and Python's buffered `stdin` hid part of them: this was a real bug found during bring-up with simulated keystrokes (`JOURNAL_2026-11-17_18.md` line 36; comment at `jog.py:77-78`).
- **No reset on open.** `ouvrir()` clears DTR and RTS before opening (`jog.py:57-68`) so that the ESP32 auto-reset circuit is not triggered. Background: on 2026-11-18 opening the port reset the ESP32, whose first firmware released all motors at boot: J2 fell (`JOURNAL_2026-11-17_18.md` lines 39-41). That incident produced the holding rule (*regle de tenue*).
- **Self-test first**: `qui`, then `diag` (exit if `DIAG;fin;ERREUR`), then `limites`, then `jog <axe>` (`jog.py:130-145`).
- "Le firmware fait tout le travail de securite" (`jog.py:27-28`): the jog session only respects the firmware's physical ceilings, since it is the tool used to learn the limits.

### 3.3 `tools/commande.py`: raw command

`python3 tools/commande.py principal etat` or `servos "tiens J5"` (`tools/commande.py:1-9`). No check at all: the firmware accepts or refuses. It opens the port, waits 4 s (opening may reset the board), sends one line, prints until a `REP;` line, a `...;fin` line, or 1.5 s of silence (`commande.py:25-48`).

::: pitfall
**Lesson learned: a raw tool that reopens the port is dangerous during a motion.** The journal records two stops "à la demande" during a `bouge` on 2026-11-24, never explained; the note says `commande.py` reopens the port at each call and the firmware stops on the first character received: "ne rien envoyer pendant un mouvement" (`JOURNAL_2026-11-24_25.md`, "Ce qui a été raté"). Also note the inconsistency below: `commande.py` and `bras.py` open the port with pyserial's defaults (`commande.py:28`, `bras.py:275`), which drive DTR/RTS, while `jog.py`, `liaison.py` and `mesure_jitter.py` explicitly clear them to avoid resetting the ESP32. Their own comments say "l'ouverture du port peut redemarrer la carte". Since a reset of the main board can let J1-J3 move (`JOURNAL_2026-11-24_25.md`: J2 moved from −15.6° to +2.7° at a flash under power), aligning all tools on `dtr = rts = False` is a cheap improvement. Whether these two tools actually reset the board on open is not documented in the repo.
:::

### 3.4 Other tools (pointers only)

- `tools/cinematique.py`: forward/inverse kinematics, the single source of lengths, signs and limits for everything else (Kinematics section).
- `tools/balayage_encodeurs.py`: drives each stepper axis across its range in small steps both ways and records motor position vs AS5600 joint encoder, to measure backlash, encoder accuracy and the effective gear ratio; produces `logs/balayage_encodeurs/<date>/rapport.md`, `mesures.csv`, `resume.json` (Firmware/Calibration sections).
- `tools/update_bom.py`: regenerates `BOM.md` from the Google Sheet.

## 4. The web app server

### 4.1 Stack and start-up

- **Python 3, FastAPI** (0.118 installed on this PC) served by **uvicorn** with WebSocket support, **NumPy** for the model and planner, **SciPy** (`cKDTree`) for collision detection, **pyserial** only for the real arm (`webapp/LISEZ_MOI.md` section 1). There is no `requirements.txt` or `pyproject.toml`; dependencies are listed in the README.
- `python3 webapp/lancer.py` starts in simulation; `--reel` starts disconnected so that the operator chooses "Bras réel" in the page; `--port` changes the port (`webapp/lancer.py:1-11`).
- Before starting uvicorn, `lancer.py` tries to bind the port itself with `SO_REUSEADDR` and exits with a clear message if it is taken (`lancer.py:25-36`).
- The server binds **127.0.0.1 only** (`lancer.py:44`): nobody on the network can drive the arm.

::: why
**Why port 8770.** Arbitrary, but fixed so that the browser bookmark, the Vite dev proxy (`webapp/interface/vite.config.ts`), the diagnostic scripts (`tools/diagnostic_flux/pilote_essai.py:16`) and the docs all agree. It avoids the crowded defaults (8000, 8080, 5173 for Vite itself).
:::

### 4.2 Endpoints and WebSocket messages

HTTP:

| Route | Content |
|---|---|
| `GET /api/modele` | kinematic chain (origins and axes of the joints), segment appearance (meshes or simple shapes), limits and speeds, saved poses, sequence names, work pose, tool speed defaults, minimum height (`app.py:42-52`) |
| `/maillages/*.stl` | the seven CAD meshes, static (`app.py:209-210`) |
| `/` | the built interface `webapp/interface/dist/` (committed to git), or a hint to build it (`app.py:212-218`) |

WebSocket `/ws`, JSON both ways (`app.py:164-206`):

- **Server -> browser, every 40 ms**: `{"etat": {...}}` from `Pilote.instantane()` (`pilote.py:398-423`): connection mode and state, motion mode, measured angles `q`, setpoint `ref`, target `cible`, tool pose and measured tool position, aimed point, trajectory progress, override (*allure*), singularity flag, tracking error `ecart`, limits, per-board buffer and cycle time, and only the new log messages (incremental by message number). Every 5th push adds the new points of the tool trace (`trace`), and the planned path (`prevu`) is sent only when its version changes (`app.py:178-186`). Incremental updates keep the 25 Hz push small.
- **Browser -> server**: `{"cmd": ..., "id": n, ...}`. If `id` is present the server answers `{"rep": n, "ok": true|false, "erreur": ...}`; hold-to-jog signals are sent without `id` (fire-and-forget).

| `cmd` | Effect |
|---|---|
| `connecter {mode}`, `deconnecter`, `diagnostic`, `activer`, `desactiver` | connection state machine |
| `arret_immediat` | `stop` to both boards, back to rest (STOP button, Escape key) |
| `arreter` | soft stop along the path |
| `pause {valeur}`, `allure {valeur}` | pause/resume, speed override 0.05 to 1 |
| `cible {q}` | sliders: joints go to these angles |
| `jog_art {axe, sens}`, `jog_cart {v, repere}` | hold-to-jog, must be repeated (dead-man) |
| `viser_outil {pos}` | mouse-dragged tool target |
| `aller`, `trajet`, `sequence`, `pose_aller` (+ `apercu: true` for preview) | planned motions |
| `pose_enregistrer`, `pose_supprimer`, `effacer_trace` | housekeeping |

Errors: `Refus` and `ErreurTrajet` become `ok: false` with their message; malformed orders (`KeyError`, `TypeError`, `ValueError`, `IndexError`) become "ordre mal forme" (`app.py:197-200`). The browser is only a client: every check is done again on the server and then in the boards.

### 4.3 The pilot (`pilote.py`): state machine

```text
 deconnecte --connecter--> connexion --(qui OK, limites read)--> repos
     ^                        |  10 s without answer: deconnecte     |
     |                                                          activer
     |   deconnecter                                                 v
     +------------------ repos <--(REP;refus / 4 s timeout)-- activation
                           ^                                         |
                           |  desactiver (only if 'tenue'),          | both boards REP;ok
                           |  arret_immediat, board left flux,       v
                           +--- internal error ----------------- actif (50 Hz setpoints)
```

- **connexion**: sends `qui` every second until each board has answered with the right identity, then `limites` and `etat` (`pilote.py:732-755`). Board limits are narrowed by the model range and the CAD ceilings: `cinematique.limite_utile()` (`pilote.py:596-610`). Timeout 10 s.
- **repos**: the boards hold the arm; the PC only polls `etat` every 0.5 s (`pilote.py:692-699`; `PERIODE_ETAT_S`, `reglages.py:35`).
- **activation**: sends `flux` to both; waits for both `REP;ok` carrying the current angles; these become the first setpoint (`pilote.py:631-644,700-715`). The firmware refuses unless the self-test passed, zeros and limits exist, motors are held and the joint is not moving (`firmware/src/flux.cpp:66-100`); and the first setpoint must be within 2° of the measured position (`flux.cpp:142-144`). So entering stream mode can never cause a jump.
- **actif**: one setpoint per board every 20 ms, even at rest (it doubles as a heartbeat; `pilote.py:4-8`).

### 4.4 Motion modes in `actif`

| Mode | Triggered by | How the setpoint is generated |
|---|---|---|
| `tenue` | default | setpoint does not change |
| `poursuite` | slider (`cible`), joint jog (`jog_art`) | per axis, a velocity profile toward the target with acceleration `ACCEL_MAX` and braking `v = sqrt(2 · 0.8 · a · abs(e))` (`pilote.py:795-807`), then a 10-sample moving average (0.2 s) (`pilote.py:771-772`) |
| `jog` | Cartesian jog (`jog_cart`) or mouse target (`viser_outil`) | ramped tool twist, damped least-squares inverse of the weighted Jacobian (`pilote.py:859-942`), same 10-sample average |
| `trajectoire` | `aller`, `trajet`, `sequence`, `pose_aller` | sample of a pre-computed `Trajectoire` at a time `tau` that advances at the override speed (`pilote.py:780-793`) |

Some mechanisms worth explaining in an interview:

- **Dead-man for hold-to-jog.** The browser repeats `jog_art`/`jog_cart` every 100 ms while the button is held (`App.tsx:10-32`); without a repeat for 0.3 s (`JOG_DELAI_S`, `reglages.py:78`) the server brakes to a stop (`pilote.py:764-769`). A lost WebSocket or a frozen tab therefore stops a jog by itself.
- **Release = brake, not jump.** When a jog button is released, the target becomes the point where each axis can stop with 80 % of its max deceleration: $p + v|v|/(2 \cdot 0.8\, a_{max})$ (`pilote.py:558-564,810-812`).
- **Speed override as time scaling.** During a trajectory, `tau` advances by `taux_lisse · DT` per cycle (`pilote.py:787`). `taux` ramps toward the override in 0.9 s (`RAMPE_TAUX_S`) and is low-pass filtered with a 0.12 s time constant (`pilote.py:781-786`). Pause and soft stop just ramp `taux` to 0: the arm decelerates *along its path* and stops on it. See the derivation in section 7.7.
- **Mouse target with bisection.** If the dragged point is unreachable or too low, `viser_outil` bisects 7 times along the segment tool -> target to find the farthest feasible point (`pilote.py:322-333`) and goes there, returning the reason (red marker in the 3D view). If the tool stops progressing by 0.5 mm in 1.5 s, it gives up (`pilote.py:41-45,902-914`).
- **Collision in manual modes is checked where the arm would stop**, not where it is: in `poursuite`, the collision test is run on the braking point of the next cycle (`pilote.py:818-834`), so the arm stops *before* the 10 mm margin. If the arm is already inside the margin, it may still move away (`collisions.py:221-244`).

### 4.5 What the server writes to disk

All in `logs/` or in the folder given by `BRAS_JOURNAUX` (`reglages.py:16`), one file per day, `;` separated:

| File | One line per | Content |
|---|---|---|
| `webapp_YYYY-MM-DD.log` | event | every serial line sent/received (except `T;`, `D;`), messages, cadence summaries |
| `telemetrie_YYYY-MM-DD.csv` | active PC cycle (20 ms) | `heure;t_ms;mouvement;ref1..6;mes1..6;ecart1..6` (`pilote.py:109-126`) |
| `cycles_YYYY-MM-DD.csv` | active PC cycle | period, lock wait, compute, serial write, board buffer and cycle time (`pilote.py:471-491`) |
| `diag_<carte>_YYYY-MM-DD.csv` | board cycle (if `FLUX_DIAGNOSTIC`) | the `D;` line verbatim: motor position, encoder, remaining distance, speed sent, integral correction, failure code, read time (`pilote.py:128-146`) |

The tracking error `ecart` is computed carefully: a `T;` line carries the *replay* time `t` of the board (PC time minus 100 ms), and the pilot compares the measurement with the setpoint it had generated for that same `t`, kept in a 2 s history (`pilote.py:580-584`). So `ecart` is not polluted by the 100 ms buffer delay.

::: pitfall
**Logging lessons.** (1) One day of telemetry is over 100 MB (123 MB on 2026-11-24, `A_FAIRE.md`); writing into the Google Drive folder made the sync client create `.conflict` copies of 100 MB files mid-write, hence `BRAS_JOURNAUX=~/bras6dof_journaux` and the `.gitignore` entries. (2) The tests once wrote simulation lines into the real `logs/telemetrie_2026-11-24.csv` between 15:37 and 15:46; fixed by setting `BRAS_JOURNAUX` to a temp folder in `webapp/tests/__init__.py:9` before any import, but the polluted lines stayed in the file. Analysing logs from that window requires care.
:::

## 5. The front end

### 5.1 Stack

From `webapp/interface/package.json`: **React 18.3**, **TypeScript 5.6** (strict), **Vite 5.4**, **three.js 0.170**, **@react-three/fiber 8.18** (React renderer for three.js) and **@react-three/drei 9.122** (helpers: `OrbitControls`, `Line`, `Grid`, `ContactShadows`, `Environment`, `RoundedBox`). `npm run build` = `tsc --noEmit && vite build`; the built `dist/` is committed so that a user without Node can run the app. `npm run dev` serves on port 5173 and proxies `/api`, `/ws`, `/maillages` to 8770 (`vite.config.ts`).

Files: `main.tsx` (mount), `App.tsx` (panels, 330 lines), `Scene.tsx` (3D, 310 lines), `liaison.ts` (WebSocket client and shared state, 143 lines), `style.css`.

### 5.2 State management: two speeds on purpose

`liaison.ts:1-4,47-59`: the fast state (25 Hz from the server) is stored in a **mutable module-level object `direct`**, read directly by the 3D scene in `useFrame` at display rate; React components are only notified **8 times per second** (`setInterval(prevenir, 125)`, `liaison.ts:101`) through a tiny subscribe hook `useDirect()` (`liaison.ts:125-133`).

::: why
**Why not put everything in React state.** A React re-render of all panels 25 times a second (plus 60 fps animation) would waste CPU for nothing: a text field does not need 25 Hz, an animated arm needs 60 fps. Decoupling the render loop (three.js, reads `direct`) from the UI refresh (React, 8 Hz) keeps both smooth. The cost is a non-idiomatic global mutable object, which is acceptable in a 4-file app.
:::

Other details:

- **Smoothing of the displayed arm**: measured angles arrive every 40 ms; the arm drawn is filtered with $k = 1 - e^{-\Delta t/0.05}$ per frame (`Scene.tsx:57-67`), i.e. a first-order filter with a 50 ms time constant, independent of the frame rate. The ghost (target) is drawn unfiltered.
- **Coordinates**: the server works in millimetres with Z up; three.js uses metres with Y up. All arm content sits in a group rotated by $-\pi/2$ about X and scaled by 0.001 (`Scene.tsx:287`).
- **Kinematic tree in the scene**: each joint is a nested `<group>` at its origin, rotated about its axis (`Scene.tsx:69-81`); the meshes come from `/maillages/*.stl` through `STLLoader`. The chain (origins, axes, signs) comes from the server (`/api/modele`), which builds it from `tools/cinematique.py` (`webapp/serveur/modele.py:32-44`): the 3D drawing, the kinematics and the collision checker use the same chain, so "what is checked is what is drawn" (`collisions.py:3-6`).
- **Hold buttons** use pointer capture and send `fin` on pointer up, cancel or lost capture (`App.tsx:10-32`); sliders are throttled to one `cible` every 70 ms (`App.tsx:81-86`); a mouse drag sends `viser_outil` at most every 50 ms and always sends the last point on release (`Scene.tsx:153-185`).
- **Reconnect**: on WebSocket close, all pending replies resolve with "serveur injoignable" and the client retries every second (`liaison.ts:78-85`).
- **Escape key = STOP** (`App.tsx:292-296`); connecting to the real arm asks "Êtes-vous à côté du bras, arrêt d'urgence à portée de main ?" (`App.tsx:55-57`).
- `window.bras = { direct, ordre }` exposes the client for console experiments (`App.tsx:329-330`).

### 5.3 3D view semantics

White arm = measured pose; translucent blue arm = target (only shown when it differs by more than 0.6°, `Scene.tsx:95-100`); orange line = path actually travelled by the tool (measured); dashed blue = planned path; ring on the floor = maximum reach; orange ball at the flange = drag handle; blue/red dot = aimed point (red = unreachable, the reason is shown) (`webapp/LISEZ_MOI.md` section 2).

## 6. The simulator (`faux_bras.py`)

`webapp/serveur/faux_bras.py` simulates **each board behind the same serial protocol**: `qui`, `diag`, `etat`, `limites`, `flux`, `c`, `stop` (`faux_bras.py:6-13,228-269`). The pilot cannot tell the difference: `PortSerie` and `FauxBras` share the interface `ecrire(ligne)`, `lire() -> lignes`, `fermer()` (`liaison.py:1-2`).

What it models:

| Layer | Model | Code |
|---|---|---|
| Motor | position follows its target with a speed cap and a trapezoidal ramp ($v = \min(v_{cmd}, \sqrt{2 a \lvert e \rvert})$), speed quantised like the real driver (1 rpm for MKS, 1 step/s for servos), optional "sticking" distance for friction | `faux_bras.py:63-78` |
| Transmission | optional backlash: the joint only moves when the motor is more than half the backlash away | `faux_bras.py:79-83` |
| Joint sensor | optional sinusoidal error (`faussete`), Gaussian noise, quantisation to 360/4096° | `faux_bras.py:85-92` |
| Stream-mode tracking law | **the same law as the firmware, same names and constants**: timestamped buffer, clock offset, 100 ms delay, interpolation, feed-forward + P + slow I, stops on 5° error, 400 ms silence, overspeed | `faux_bras.py:95-209` |
| Time | catches up with real time in 2 ms sub-steps on every `ecrire`/`lire` call; a fake clock can be injected | `faux_bras.py:216-223,292-306` |

`bras_simule(realiste=True)` adds backlash (J1 0.2°, J2 2.0°, J3 0.3°), encoder error amplitudes (1, 1.5, 3°), 0.03° noise and 12-bit quantisation (`faux_bras.py:309-326`).

::: why
**Why it matters.** (1) The whole app, planner and UI can be developed and demonstrated without the arm ("Try it without hardware" in the README; the app starts in simulation by default). (2) The stream-mode tracking law was written and debugged in Python *before* being flashed: the firmware comments say "Meme loi et memes noms que dans webapp/serveur/faux_bras.py, ou elle a ete essayee en simulation" (`firmware/include/config.h:145-151`). One concrete bug found that way: timestamping setpoints with the real time made a 12 ms PC hiccup look like an overspeed and stopped the arm, in simulation, before any hardware run (`NOTES_RAPPORT.md` section 1). (3) Every webapp integration test runs against it in real time.
:::

::: pitfall
**Limits of the simulator.** It does not model inertia, belt/gearbox compliance, Stribeck friction or the MKS internal loop, so it **cannot reproduce the J1 oscillation** at 6.5-7 Hz (section 8). Its "realistic" J1 backlash (0.2°) is also far below the 1.73° measured by the sweep of 2026-11-24. And it is a hand-written copy of the C++ law: nothing checks automatically that the two stay identical (small existing difference: Python buffer of 32 setpoints vs `FLUX_TAMPON = 24` on the boards). A shared test vector (same inputs fed to both, outputs compared) would close that gap.
:::

## 7. Stream mode (*mode flux*) end to end

### 7.1 One cycle, from planner to motor

```text
PC, cycle k (t_k = t0 + 20 ms·k, planned time, not wall-clock time)
  1. read all lines received since last cycle (T;, D;, REP;, EVT;)       pilote.py:683-689
  2. generate q_ref(t_k) for the current motion mode                   pilote.py:759-793
  3. log telemetry; remember (t_k, q_ref) for 2 s                       pilote.py:726-728
  4. write "c t_k a1 a2 a3" to main board, "c t_k a4 a5 a6" to servos   pilote.py:729-730
           |  USB serial, ~32 bytes, ~2.8 ms on the wire at 115200 baud
           v
Board (each one independently)
  5. on reception: range check, overspeed check (|Δa|/Δt > 1.25·vmax), store in ring buffer,
     update clock offset  θ = min(θ + 0.002, local_rx − t_k)              flux.cpp:136-161
  6. every 20 ms (own clock): replay time  t = now − θ − 100 ms             flux.cpp:180
     ref = interp(t), suite = interp(t + 20 ms), avance = interp(t + 60 ms) flux.cpp:183-185
  7. read motor counter (CAN) and joint encoder (I2C), safety checks
  8. integral correction from joint encoder; speed = feed-forward + P;
     target = avance + offsets; send F5 (absolute position + speed) over CAN  flux.cpp:219-250
  9. every 2nd cycle: "T;t;m1;m2;m3;buffer_ms;max_cycle_ms" back to the PC  flux.cpp:276-280
```

The tracking law itself (step 8) is the Firmware section's subject; the one-line summary is in `NOTES_RAPPORT.md`: *velocity feed-forward + proportional term on the motor position + slow integral term on the joint encoder, no derivative, on top of the drivers' own position/current loops*. The constants: `FLUX_GAIN_SUIVI` = 6 /s (P), `FLUX_GAIN_CORRECTION` = 2 /s (I), dead band 0.10°, integral cap 12° (beyond: stop "moteur et encodeur divergent") (`firmware/include/config.h:160-176`).

### 7.2 Why timestamp at the *planned* time

`pilote.py:722-726`: the timestamp is `t_cycle − t0`, the instant the cycle *should* have run, not the wall-clock time. If the PC is 12 ms late and then catches up, two setpoints are sent 8 ms apart, but their timestamps are still 20 ms apart, so the board sees a regular trajectory. With wall-clock stamps, the board would compute the speed between those two setpoints over 8 ms instead of 20, i.e. 2.5 times too fast, and its overspeed check (`> 1.25 · vmax`) would stop the arm. This exact failure was seen in simulation before the fix (`NOTES_RAPPORT.md`).

::: theory
**Background: separate "when it was meant" from "when it arrived".** In any sampled control system fed over a jittery link, carry the sample time inside the message. The receiver then reconstructs the signal on its own clock and the transport jitter disappears from the signal; it only consumes buffer margin. Audio/video streaming (RTP timestamps + jitter buffer) works the same way.
:::

### 7.3 Clock offset estimation and cross-board synchronisation

Each board estimates $\theta$ = (its clock) − (PC clock) from the setpoints it receives (`flux.cpp:156-160`, Python copy `faux_bras.py:136-137`):

$$\theta_{new} = \min(\theta_{old} + 0.002\ \text{ms},\ t^{local}_{rx} - t^{PC}_k)$$

Derivation [theory, applied]. Write the arrival time as $t^{local}_{rx} = t^{PC}_k + \theta + d_k$ where $d_k \ge d_{min}$ is the transit delay (PC scheduling + USB + UART). Then $t^{local}_{rx} - t^{PC}_k = \theta + d_k$ and its minimum over many samples is $\theta + d_{min}$: the least-delayed packet gives the best estimate of the offset (the same idea as NTP's minimum-delay filter). The board therefore replays setpoint $t$ at local time $t + \theta + d_{min} + 100$ ms: the effective delay is 100 ms plus the *minimum* transit time, and every slower packet eats into the 100 ms margin instead of shifting the replay.

The $+0.002$ ms per sample (i.e. $+0.1$ ms/s at 50 Hz, 100 ppm) lets the estimate creep upwards: if the board's crystal runs faster than the PC clock, the true offset grows, and a pure minimum would stay stuck on an old value. A drift up to 100 ppm is tracked; a drift in the other direction is tracked immediately by the minimum.

**Synchronisation of the six axes.** Both boards replay the same PC timestamps with the same 100 ms delay. Their mutual skew is therefore the difference of their $d_{min}$ estimates (sub-millisecond to a few ms; not measured in the repo), not the difference of their arrival times. That is how a project with two unconnected controllers gets coordinated multi-axis motion.

### 7.4 The playback buffer (jitter buffer) and its margin

Each board keeps the last 24 setpoints (480 ms) in a ring buffer (`flux.cpp:16-28`). `reference(t)` interpolates linearly between the two setpoints around $t$; before the first or after the last setpoint it returns the nearest one, i.e. **it holds** (`flux.cpp:30-43`). A late setpoint therefore makes the reference freeze briefly instead of jumping.

How much lateness is tolerated? The board needs, at replay time $t$, setpoints up to $t + 60$ ms (for `avance`). Normally the setpoint stamped $t+60$ arrived 40 ms earlier (100 − 60). So [my analysis, not measured]:

- a PC stall below about 20 ms is invisible;
- a stall of 20 to 40 ms briefly freezes the *look-ahead target* (`avance`), not the reference;
- a stall beyond about 80 ms freezes the reference itself (counted by the board as "en retard", `flux.cpp:181`);
- a silence of 400 ms stops the stream (`flux.cpp:173-176`).

Real-arm numbers put this in perspective: p99 period 20.3 ms, 0 to 2 cycles above 30 ms per two-minute pass, worst 96.6 ms, at trajectory start (section 2.4). The 100 ms delay was chosen after trying 120 (original), 80 ("quelques consignes en retard") and 100; at half speed 80, 100 and 120 ms gave the same line quality [measured] (`firmware/include/config.h:153`, `JOURNAL_2026-11-24_25.md`).

::: theory
**Background: the trade-off of a jitter buffer.** Delay $D$ buys robustness: any arrival jitter below $D$ minus the look-ahead is absorbed. But $D$ is pure latency for anything interactive, and in a feedback loop closed *through* the buffer it would cost phase $\omega D$. Here no feedback loop goes through the buffer: the PC generates setpoints open-loop (the plan does not depend on the measurement), and the fast loops are on the board, after the buffer. So the 100 ms delay only costs responsiveness for manual commands, not stability.
:::

### 7.5 Latency budget

[Estimates from the code, not measured end to end.]

| Stage | Slider -> motion | Measurement -> screen |
|---|---|---|
| Browser throttle / WebSocket (local) | 0 to 70 ms (slider throttle), < 1 ms transport | 0 to 40 ms (25 Hz push) |
| Wait for the next PC cycle | 0 to 20 ms (avg 10) | 0 to 20 ms (lines read once per cycle) |
| Pursuit profile + 10-sample moving average | about 90 ms group delay ($(N-1)/2 \cdot 20$ ms) | n/a |
| Serial transmission | about 3 ms (32 bytes) + USB | about 4 ms (`T;` line) |
| Board playback delay | 100 ms + $d_{min}$ | n/a |
| Measurement period | n/a | 0 to 40 ms (`T;` every 2 cycles) |
| Display filter | n/a | 50 ms time constant |
| **Total** | **about 200 to 300 ms before the motor moves** | **about 100 to 150 ms** |

For planned trajectories latency does not matter: the whole path is known in advance and only the start is delayed by 100 ms.

### 7.6 Serial bandwidth

At 115200 baud with 8N1 framing, 10 bits per byte: 11 520 bytes/s.

- PC -> board: 50 lines/s × about 32 bytes = 1.6 kB/s, 14 %.
- Board -> PC, `T;` lines: 25/s × about 45 bytes = 1.1 kB/s, 10 %.
- Board -> PC, `D;` diagnostic: 50/s × about 115 bytes (`JOURNAL_2026-11-24_25.md`: "115 octets par cycle") = 5.75 kB/s, **50 %**.

So with diagnostics on, the board -> PC direction runs at about 60 % of the link. That is one reason the to-do list says to set `FLUX_DIAGNOSTIC` back to `false` when the investigation is over (`A_FAIRE.md`, "Logiciel et firmware").

### 7.7 Control theory as it applies here

::: theory
**Sampling and zero-order hold.** The board sends one F5 order (target + speed) every $T$ = 20 ms; between orders the driver keeps executing the last one. That is a zero-order hold, whose average delay is $T/2$ = 10 ms, i.e. a phase lag of $\omega T/2$. At 6.75 Hz ($\omega$ = 42.4 rad/s) that is 0.42 rad = 24°. Add the CAN exchange (up to 6 ms acknowledgement wait per order, `FLUX_ATTENTE_CAN_MS`) and the 11 ms cycle time measured on the main board. Any loop that tries to act near 7 Hz through this path is acting with a large delay.
:::

::: theory
**Feed-forward vs feedback.** For a motor commanded in speed, position is the integral of speed. If the speed command is exactly the derivative of the desired trajectory (feed-forward $\dot q_{ref}$), the position follows with zero error in the ideal case and the feedback only has to correct disturbances. With pure P feedback ($v = K e$), a ramp input $q_{ref} = \omega_0 t$ leaves a steady-state error $e_{ss} = \omega_0 / K$: at 9.4°/s and $K$ = 6 /s that would be 1.6°. With feed-forward, measured tracking errors stay under 1° on every axis during `carre_3_cotes` [measured, README]. Closed-loop bandwidth of the P part: the loop $v = K e$ around an integrator has a time constant $1/K$ = 0.17 s, crossover about $K/(2\pi)$ = 1 Hz, far below 6.75 Hz. The slow I term on the joint encoder ($K_i$ = 2 /s) handles backlash and belt stretch that the motor encoder cannot see.
:::

::: theory
**Why "target 60 ms ahead".** The MKS F5 command is "go to absolute position X at speed V". If X were the current setpoint, the driver would decelerate to arrive there and stop until the next order: stop-and-go every 20 ms. Giving it the setpoint 60 ms ahead means it never arrives within one cycle, so it keeps running at speed V; the speed, not the target, does the tracking. Hence the comment "le moteur ne rattrape jamais sa cible en cours de route : pas d'a-coups" (`firmware/include/config.h:157-159`).
:::

::: theory
**Time scaling of the override (derivation).** A planned path $q(\tau)$ is played with $\tau(t)$, $\dot\tau = s$ (override). Then $\dot q = q'(\tau)\, s$ and $\ddot q = q''(\tau)\, s^2 + q'(\tau)\, \dot s$. For constant $s \le 1$: velocities scale by $s$, accelerations by $s^2$, so lowering the override can never violate a limit the plan respected at $s = 1$. While $s$ ramps (0 -> 1 in 0.9 s, so $\dot s \le 1.11$ /s), the extra term $q' \dot s$ is at most $v_{max} \cdot 1.11$: for J2, $3.85 \times 1.11$ = 4.3°/s², under its 5°/s² limit. The 0.12 s first-order filter on $s$ keeps $\dot s$ continuous, hence a bounded jerk at pause and resume (`pilote.py:780-787`).
:::

::: theory
**Moving-average smoothing (planner, interface level).** A raw constant-speed path passed through a box filter of length $T_1$ gets an acceleration phase of duration $T_1$ with $a = v/T_1$; a second box of length $T_2$ makes the acceleration itself ramp (bounded jerk $v/(T_1 T_2)$). With $T_1$ = 0.8 s (`LISSAGE_1_S`, `reglages.py:48`): J2 at 3.85°/s gets $a$ = 4.8°/s², under its 5°/s² limit; J1 at 9.4°/s gets 11.75 under 12; J3 at 9.5°/s gets 11.9 under 12 (`reglages.py:42-43`). The three numbers are consistent by design. Corner cut: at a 90° corner traversed at speed $v$, one box filter places the smoothed point at $vT_1(e_2 - e_1)/8$ from the corner, magnitude $\sqrt 2\, v T_1/8 \approx 0.18\, v T_1$; at 20 mm/s (40 mm/s at override 0.5) that is about 2.8 mm [theory; smoothing is done in joint space, so this is only the local first-order picture]. Details in the Kinematics section.
:::

## 8. The jerk investigation (*saccades*), November 24-25

### 8.1 Symptom and method

In Jibs's words: "Le bras tremble ; la ligne est globalement droite mais a de petites variations, on voit qu'il hésite" (`JOURNAL_2026-11-24_25.md`). Session from 14:30 on the 24th to 01:00 on the 25th, Jibs at the arm, Claude Code on the PC.

The approach was to **instrument first and suspect later**, layer by layer from the PC to the motor:

| Layer | Instrument | Output |
|---|---|---|
| PC loop | per-cycle period, lock wait, compute, writes; GC pauses; arrival intervals of `T;` lines (`pilote.py:438-512`, pure helpers in `cadence.py`) | `cycles_*.csv`, cadence summaries in `webapp_*.log` |
| Setpoint vs measurement | telemetry per 20 ms cycle | `telemetrie_*.csv` |
| Board internals | `D;` line per board cycle: motor counter, encoder, remaining distance, speed sent, integral correction, failure code, read time (`flux.cpp:266-275`) | `diag_<carte>_*.csv` |
| Repeatable trials | scripts driving the web app through the same WebSocket as the browser: `essai_seq.py NOM ALLURE`, `essai_j1.py`, `essai_poignet.py`; they stop at the first error message with an immediate stop | console + `essai_journal.txt` |
| Standstill noise | `mesure_jitter.py`: 20 s of `etat` polling with ports opened once, no reset | per-axis mean, std, range |
| Analysis | `analyse_demo.py` (one pass of `demo_lignes`: real stops, ripple, lag for J1/J5/J6), `metriques_agent.py` (all axes, ripple + FFT peak), `analyse_j1_diag.py` (J1 motor vs encoder ripple and dominant frequency from the 50 Hz diag) | numbers only |

Reference trial: `sequences/demo_lignes.seq` at override 0.5 (rectangle 80 × 240 mm at 40 mm/s nominal, then 80 mm up and down; one pass = 5825 cycles = 116.5 s).

Working rules adopted (`JOURNAL_2026-11-24_25.md`, skill `essai-flux`): one change per flash; two passes per setting; differences under 15 % between two settings are noise (that is the spread between two passes of the same setting); same trial on both sides of a comparison; ask Jibs what he saw before showing the numbers.

### 8.2 Metrics, and the metric mistake

- **Ripple** (*ondulation*): measured minus setpoint, slow trend removed (moving average 0.36 to 1 s depending on the script), RMS over the samples where the axis moves above a speed threshold. Quantisation floor 0.025 to 0.030°.
- **Real stop** (*arrêt réel*): reading frozen for at least 80 ms **while the setpoint of that axis moves faster than 3°/s**.
- **Lag**: shift that best aligns measurement and setpoint (`analyse_demo.py:21-24`).

::: pitfall
**The metric mistake [behavioral].** The first "stop" metric counted any frozen reading. On the servos the reading has 0.088° steps and arrives at 25 Hz; at 1°/s a perfect axis changes reading only every $0.088/1$ = 88 ms, i.e. it is "frozen" for 80 ms by construction. Derivation of the threshold: for a frozen 80 ms window to be abnormal, the axis must normally move more than one step in 80 ms, $v > 0.088/0.08 \approx 1.1$°/s; the 3°/s threshold gives a margin of almost 3. Without it, "all conclusions on J2 and J3 before midnight were wrong" (`JOURNAL_2026-11-24_25.md`). The metric was redefined and earlier runs recomputed, and the retraction is written in the journal. Lesson: before trusting a metric, compute what a perfect system would score on it.
:::

### 8.3 What was found

**1. J1 oscillates at 6.5-7 Hz when it turns slowly with the arm stretched [measured].** This is the visible hesitation.

- Present from 3 to 6.5°/s, fades towards 7.5°/s. Frequency independent of speed; amplitude proportional to speed. J1 almost stops in every cycle (26 % of samples without progress at 3°/s).
- At the tool: about ±0.55 mm along the line at override 0.5, ±1 mm at full speed, on every line with a Y component.
- Absent with the arm vertical (J1 alone, same speeds): linked to the inertia of the stretched arm.
- Identical in every firmware version of the day: no software change created or fixed it.
- With the 50 Hz diagnostic, the **motor oscillates too**, about half the joint amplitude (arm stretched: motor 0.033 to 0.065°, encoder 0.062 to 0.125°). So both the driver and the transmission yield.
- Raising the J1 current cap from 1600 to 3000 mA changed nothing.
- The speed sent to the driver oscillates between 15 and 21 rpm with the arm stretched: the tracking law reacts to the oscillation.
- Mechanical check by Jibs on the 25th: belt tensioned, no skipping, no needless friction, no backlash felt by hand. The 1.73° motor/encoder backlash measured by the sweep is probably in the 10:1 gearbox of the NEMA 17.

**2. Wrists advanced by stop-and-go. Fixed [measured].** Real stops per pass with the factory position gain: J5 8 to 14, J6 25 to 30. After raising the ST3215 internal Kp (register 21 in the servo's EEPROM, new `kp` command, `firmware_servos/src/sts.cpp:164-177`) to **64 on J5 and 96 on J6**: 0 to 6 and 0 to 3. With the 50 Hz diagnostic: no stop of 80 ms or more and no failed read in 5826 cycles. Kp 16 was worse (bigger jumps); Kp 96 on J5 made it quiver by one step at rest, so J5 stays at 64. J4 keeps the factory 32.

**3. Ruled out [measured]**: PC cadence (20.0 ms, p99 20.6 ms), board cycle time (11 ms main, 2 ms servos), J2 and J3 (at the sensor noise level at override 0.5), playback delay (80, 100, 120 ms equal), rounding of the speed command to 1 rpm.

**4. Other defects measured, not treated**: after each reversal J1 lags 0.3 to 0.55° for 2 to 3 s while its 1.7° backlash is taken up (2.6 to 3.3 mm at one corner, the biggest error of each pass); at full speed only, J2 jumps up to 1.4° at a reversal (the tool dropped 13.5 mm once); X lines are limited to about 7 mm/s at override 0.5 by J2's speed cap.

### 8.4 Theory that fits the observations

::: theory
**Stick-slip on a compliant drive (hypothesis consistent with the data).** Model the base as motor -> compliant transmission (belt + gearbox, stiffness $k$) -> load inertia $J$ with static friction greater than sliding friction. Driven slowly at speed $v$, the spring winds up until it overcomes static friction, the load slips, overshoots, and sticks again: a self-sustained cycle whose frequency is set by the mechanics ($\omega \approx \sqrt{k/J}$), not by the speed, and which disappears above a critical speed. Order-of-magnitude check: if the joint velocity swings between 0 and $2v$ sinusoidally at $\omega$, the position ripple amplitude is $v/\omega$ (RMS $v/(\omega\sqrt2)$). At $v$ = 3°/s and $\omega = 2\pi \cdot 6.75$ = 42.4 rad/s: amplitude 0.071°, RMS 0.050°, the same order as the 0.062° RMS measured at the encoder; at 6°/s it doubles, matching "amplitude proportional to speed". The stretched arm has a much larger $J$ about J1 than the vertical arm, which lowers $\omega$ into the range where the slow drive excites it; vertical, the mode is higher and not excited. This is a consistency argument, not a proof: no identification of $k$, $J$ or the friction curve was done.
:::

::: theory
**Two-mass resonance and why the outer loop cannot fix it.** For motor inertia $J_m$ (reflected through the ratio) and load $J_L$ coupled by stiffness $k$, the anti-resonance/resonance pair sits near $\omega_r = \sqrt{k(1/J_m + 1/J_L)}$. A controller that only sees the motor encoder at 50 Hz with about 10 ms ZOH delay plus CAN latency cannot add damping at 7 Hz; at best it can avoid reacting to it (lower or zero P gain on J1, which is the first planned experiment), or the driver's internal loop (MKS 42D parameters Kp 220, Ki 100, Kd 270, Kv 320 by factory, CAN command 96H) can be retuned for more damping. Alternatively, mechanics: a stiffer belt raises the frequency and lowers the amplitude.
:::

::: theory
**Why raising Kp fixed the wrists.** The ST3215 runs a position P loop internally. With Coulomb friction $F_c$ and gain $K_p$, the servo does not move until $K_p \cdot e > F_c$: a dead band $e_{db} = F_c/K_p$. A slowly moving setpoint is followed by "wait until the error reaches $e_{db}$, jump, stop": stop-and-go. Doubling or tripling $K_p$ shrinks the dead band by the same factor, so the steps get smaller and more frequent until the motion looks continuous. Too much gain with 0.088° position quantisation creates a one-step limit cycle at rest (J5 at Kp 96).
:::

### 8.5 What was tried and failed

::: pitfall
**The "anti stick-slip" fix that made things worse [behavioral].** A firmware fix on the servo board pushed the target ahead of the motion by a friction offset, refused small reversals and set a minimum speed of 6 steps/s. It **reduced the mean tracking error** but raised J5's real stops from 8 to 36 per pass, and to 57 with a doubled push (`firmware_servos/include/config.h:122` records the numbers). It is neutralised through its constants (`FLUX_FROTTEMENT_DEG` 0, `FLUX_RECUL_TOLERE_PAS` 0, `FLUX_VITESSE_MIN` 20). Lessons: the average error is the wrong objective for smoothness; and Jibs saw it by eye before the numbers showed it.
:::

Other misses recorded in the journal: 64 microsteps on J2/J3 made J3 lag 5° (driver speeds are calibrated for 16), and the `microstep` command makes the axes drift 2 to 3°; the sign of J4 went back and forth three times between firmware and model; a reset of the main board at a flash under power moved J2 from −15.6° to +2.7°.

### 8.6 State and next steps

Flashed state at the end: playback delay 100 ms on both boards, `D;` diagnostics on, servo Kp J4 32 / J5 64 / J6 96 (stored in the servos, not in the repo), J1 current back to 1600 mA at the next 24 V cut. Next, in order (`A_FAIRE.md` priority 1): make J1's tracking gain, its slow correction and the 42D internal tuning settable by command (one flash), try them one by one with `essai_j1.py` + `analyse_j1_diag.py`; try `FLUX_ACCELERATION = 0`; last resort: avoid 3-6.5°/s on J1 in the planner or notch-filter J1's setpoint around 6.5-7 Hz.

::: pitch
**How to say it in the interview (30 s).** "When the arm hesitated on straight lines, I didn't guess. I logged every layer: the PC's 50 Hz cycle, setpoint versus measurement every 20 ms, and a per-cycle diagnostic line from each board with motor and encoder side by side. That cleared the PC, which was at 20.0 ms with a p99 of about 20.5, cleared the buffer delay and two of the three steppers, and isolated a 6.5 to 7 Hz oscillation of the base, only with the arm stretched, with motor and joint both oscillating. That points to a compliant transmission with high inertia, not to software. The wrists were a separate problem, a friction dead band in the servos' internal P loop, fixed by raising their Kp. I also had to retract a whole evening of conclusions because my first stop metric was counting sensor quantisation; I now check what a perfect system would score before I trust a metric."
:::

## 9. Testing strategy

### 9.1 What exists and what I ran

| Suite | Command | Count | Run on 2026-12-05 |
|---|---|---|---|
| Tools | `python3 -m unittest discover -s tools -p "test_*.py"` | 46 | OK in 3.5 s |
| Web app | `python3 -m unittest discover -s webapp/tests -t webapp` | 41 | OK in 56.7 s |

No test needs hardware. Stack: plain `unittest`, no pytest, no mocking library.

What they cover:

- **`tools/test_bras.py`**: sequence parser (instructions, nested repeats, copies not shared, line numbers in errors, empty file), height guard (vertical arm, worst J3 direction, step-by-step along a sequence), duration and angle parsing, parsing of board replies, the pose file, and "commands refused without opening the ports".
- **`tools/test_cinematique.py`** and **`test_balayage_encodeurs.py`**: kinematics (2000 random FK/IK round trips, singularities) and the sweep against a simulated arm with known backlash (Kinematics and Firmware sections).
- **`webapp/tests/test_cadence.py`**: the pure percentile/summary functions.
- **`webapp/tests/test_planif.py`**: model identical to `tools/cinematique.py`, Jacobian, planner (exact start and end, straight lines are straight, blending without stopping, local slow-down at a U-turn, pauses, refusals), the sequence parser, and **every `.seq` file in the repo is plannable within speed and acceleration limits** (`test_planif.py:146-154`).
- **`webapp/tests/test_pilote.py`**: the full pilot in real time against the simulator: slider, joint jog, Cartesian jog stays on its line (< 0.5 mm off-axis, orientation within 5e-3), straight line with pause/resume (deviation < 0.2 mm, final error < 0.5 mm, tracking error < 0.3°), mouse target including the "as far as possible" behaviour at the minimum height, refusals, immediate stop holds the arm.
- **`webapp/tests/test_liaison.py`**: the *real* serial code path. Each simulated board is put behind a pseudo-terminal pair (`pty.openpty()`), and the pilot connects in "reel" mode with pyserial to the slave tty names, activates, plays a trajectory and checks the measured angles (`test_liaison.py:22-77`). This tests `PortSerie`, its reader thread, line framing and the stream protocol without a board.
- **`webapp/tests/test_collisions.py`**: collision detector against the independent J2 × J3 contact map computed from the CAD with python-fcl (1485 cells), table and base contacts, "can always move away", speed (fits in a 20 ms cycle), and the pilot stopping a jog before an obstacle. Skipped without the meshes or SciPy.

::: why
**Why this strategy.** The arm is slow to set up, unforgiving (no brakes), and every motion needs the operator present. So the rule is "hardware-free verification first": pure functions separated from I/O (both halves of `bras.py`, `cadence.py`), the simulator behind the real protocol, a pty to exercise the real serial class, and tests that encode physical intent ("the line is straight", "the jog stops before the obstacle") rather than implementation details. The README says honestly what that proves: "The tests prove the software is consistent with itself and with the CAD. They do not prove the model matches the physical arm."
:::

### 9.2 What is not covered

- **Firmware C++**: no unit tests; the law is only exercised through its Python copy in `faux_bras.py`.
- **Physics the simulator lacks**: inertia, compliance, friction curves, the drivers' loops, CAN timing. The J1 oscillation cannot appear in any test.
- **Front end**: no automated tests (the README mentions trials in a headless browser with software rendering).
- **CLI hardware paths**: `Carte`, `Bras.aller`, `jog.py`, `commande.py` and the diagnostic scripts are not tested.
- **Failure injection**: unplugging a board, a board resetting mid-stream, a browser closing mid-trajectory are not tested.
- **Real-time tests are timing-dependent** (`time.sleep`, real clock): about a minute, and potentially flaky on a loaded machine. `FauxBras` accepts an injected clock (`faux_bras.py:216`), which would allow deterministic fast tests, but the pilot itself uses `time.monotonic()` directly.

## 10. Safety in software

::: why
**Principle.** Limits and stops live in the firmware; the PC adds checks that need the 3D model, but nothing safety-critical depends on the PC being right. And a person with the emergency stop in reach stays in the loop for every motion (`LLM_HANDOFF_firmware/CLAUDE.md`, "Securite").
:::

**Checks on the board (both modes).** Learned joint limits on every target; in stream mode also: setpoint overspeed (> 1.25 × vmax), setpoint-encoder error > 5°, integral correction > 12° (motor and encoder diverge), joint outside limits, 5 failed reads in a row, encoder jump > 3° between cycles, PC silent > 0.4 s, self-test required before entering stream mode. On exit for any reason: motors stopped and **held** (`firmware/include/flux.h:17-18`).

**Additional checks on the PC before anything is sent.**

| Check | Web app | `bras.py` |
|---|---|---|
| Joint limits | tightest of board limit, model range (`LIMITES`), CAD ceiling (`PLAFONDS_CAD`: J2 ±95°, J3 ±130°, J5 −94/+93°) (`pilote.py:605`) | delegated to the boards via `duree` |
| Minimum height | elbow, wrist and flange above 60 mm, using the model (`planif.py:64-68`) | worst-case bound, 100 mm, model-independent (`bras.py:69-91`) |
| Collisions | mesh point clouds, 10 mm margin, self/base/table (`collisions.py`) | none |
| When | sliders/jogs: every cycle, on the braking point; planned trajectories: at planning time, every 5th sample (100 ms) of the smoothed path (`planif.py:246-247`) | before each move and before the whole sequence |

The planned trajectory is not re-checked during execution: it is deterministic, and it was checked every 100 ms of trajectory (at most about 1° of J1 between two checked samples at full speed, well inside a 10 mm margin at these reaches).

**What happens on a disconnect.**

| Event | What happens | Where |
|---|---|---|
| Hold-to-jog button released, tab frozen or WebSocket lost during a jog | server brakes to a stop after 0.3 s without a repeat | `pilote.py:764-769` |
| Browser tab closed during a planned trajectory or a mouse target | **the motion continues to its end**: the server does not stop on WebSocket close | `app.py:203-206` |
| Server process killed or PC frozen | boards stop and hold after 0.4 s of silence | `flux.cpp:173-176` |
| USB cable of one board unplugged | reader thread records the error; next cycle: `stop` to the other board, disconnect, back to `deconnecte`; the unplugged board stops by silence | `liaison.py:33-38`, `pilote.py:545-556` |
| A board leaves the stream on its own (`REP;refus`) | the other board gets `stop`, pilot back to rest | `pilote.py:645-652` |
| Exception in the pilot loop | logged, `stop` to both, back to rest | `pilote.py:666-671` |
| STOP button / Escape | `stop` to both boards (they stop and hold); goes through WebSocket, thread pool, lock and USB: **not an emergency stop** | `app.py:111-112`, `pilote.py:217-224` |

::: pitfall
**Gaps an interviewer could find (from reading the code, not tested).** (1) The pilot has no watchdog on the *freshness* of `T;` lines: if a board reset during streaming without the USB link dropping, it would silently ignore the following `c` lines (`main.cpp:357-358`), the PC would keep streaming and showing stale angles, and nothing on the PC side would stop. A check "no `T;` for 200 ms while active -> stop and go to rest" would close it. (2) Closing the browser does not stop a planned trajectory; that is a defensible choice (a sequence should not depend on a tab), but it should be stated. (3) The software STOP waits for the pilot's lock: if the lock is held (e.g. the 7-step bisection of `viser_outil`, or `executer`), the stop is delayed by that much. The hardware emergency stop on the 24 V and 12 V rails is the real safety device, and it has never been tested on purpose (`GUIDE_UTILISATION.md` section 8).
:::

## 11. Code-quality choices an interviewer will ask about

**Why Python on the PC.** NumPy/SciPy for kinematics, Jacobians and KD-trees; pyserial; fast iteration; one language for the CLI tools and the server, so the web app reuses `tools/bras.py` (poses) and `tools/cinematique.py` (single source of lengths, signs, limits) directly. The cost is soft real time (GIL, GC), measured and absorbed by the board buffer.

**Why a web app and not a desktop GUI.** A browser gives a GPU 3D view (three.js) of the real CAD meshes for free, works on any machine, and forces a clean client/server split: the server owns the hardware and the 50 Hz loop; the UI can crash, reload or be opened twice without affecting the motion. The same WebSocket is scriptable, which is exactly what the diagnostic scripts use (`pilote_essai.py` drives the app like a browser with `wsproto`). Costs: a Node toolchain to modify the UI, and one more layer between the operator and the STOP.

**Why FastAPI + uvicorn.** Async WebSockets and static files in a few lines, with plain Python functions for the logic (`traiter` is synchronous and run in a thread). Alternatives: Flask + flask-sock (simpler, threaded), aiohttp, or a bare `websockets` server. `@app.on_event("startup")` (`app.py:25`) is deprecated in recent FastAPI in favour of lifespan handlers; it still works.

**French identifiers.** The owner works in French and all docs are French; identifiers and comments avoid accents (ASCII only), which keeps the C++ and serial logs free of encoding problems. The README is the English entry point. In an interview, have the vocabulary ready: *pilote* = driver/controller thread, *consigne* = setpoint, *cible* = target, *écart* = error, *allure* = speed override, *tenue* = hold, *poursuite* = pursuit (point-to-point tracking), *liaison* = link, *journal* = log, *refus* = refusal.

**File split.** By responsibility: `app.py` (transport), `pilote.py` (state, loop, safety), `planif.py` (trajectories), `modele.py` (chain, appearance), `collisions.py`, `sequences.py` (parser), `liaison.py` (serial), `faux_bras.py` (simulated boards), `reglages.py` (every tunable value in one place), `cadence.py` (pure timing statistics). `pilote.py` at 942 lines is the outlier; the four motion modes could be split into strategy objects.

**Error handling as user interface.** Three exception types (`Erreur` in `bras.py`, `Refus` in `pilote.py`, `ErreurTrajet` in `planif.py`) carry a French message shown verbatim to the operator, with the line number for sequence errors. Repeated warnings are de-duplicated (collision warnings within 3 s, `pilote.py:828-832`; mouse-target reasons, `pilote.py:915-923`).

**Weak spots to acknowledge.**

- Duplicated constants: port names in five files (`bras.py`, `jog.py`, `commande.py`, `reglages.py`, `mesure_jitter.py`); `HAUTEUR_EPAULE` in both `tools/bras.py:53` and `tools/cinematique.py:28` (the uncommitted change of 2026-11-25 had to edit both, exactly the risk).
- Two sequence parsers (`tools/bras.py` and `webapp/serveur/sequences.py`) for one format, and the word *allure* means two opposite things: in `.seq` files `allure F` makes motion F times *slower* (1 to 20), in the web app the override `allure` is a speed *fraction* (0.05 to 1).
- `sys.path.insert` to import `tools/` from the server (`modele.py:18`, `lancer.py:16`) instead of a package.
- No dependency file; diagnostic scripts with hard-coded paths and dates (`analyse_demo.py:4`, `analyse_j1_diag.py:4`).
- Dead settings: `ECART_AVERT_DEG` and `JOG_AMORTI` (`reglages.py:84,89`) are never used.

::: pitch
**How to say it in the interview (AI-assisted code, 30 s).** "Most of the code was written by an AI coding agent working under my direction, and the README says so. My job was the architecture decisions, the safety rules it had to follow, the hardware tests and the verdicts. For example the rule that limits live in the firmware, that a powered motor is always held, one program per port, and the test discipline of one change per flash and two passes per setting. I can walk through any file and explain why it's written that way, and I know where it's weak: duplicated constants, no telemetry watchdog, a 942-line pilot class."
:::

## 12. Documentation vs code: discrepancies found

These are worth fixing before showing the repo, and worth knowing in case the interviewer reads it.

| Document says | Code / reality | Where |
|---|---|---|
| Stream mode "n'a pas encore été essayé sur le bras" | used on the arm since 2026-11-24 | `GUIDE_UTILISATION.md` section 1 table; `webapp/LISEZ_MOI.md` sections 3 and 8 (header table is up to date) |
| "35 tests" (web app), "quarante-cinq" (tools) | 41 and 46 | `GUIDE_UTILISATION.md` section 9, `webapp/LISEZ_MOI.md` section 7 (README is right) |
| Board buffer "120 ms prévus" | `FLUX_RETARD_MS` = 100 | UI tooltip `App.tsx:70`, `LISEZ_MOI.md` section 3 step 3 |
| "JAMAIS ESSAYE SUR LE BRAS au 2026-11-21" | flashed and used | `firmware/include/config.h:145-151` comment |
| Trajectories "pas faits", arm stops at every pose | true for `bras.py`, false for the web app | `GUIDE_UTILISATION.md` section 8 |
| Busy port gives "carte injoignable... un autre programme utilise-t-il le port ?" | on Linux a second open succeeds (no exclusive lock) | `bras.py:277`, `pilote.py:165` |
| Simulator "realistic" J1 backlash 0.2° | measured 1.73° | `faux_bras.py:316` |

## Cheat sheet

1. Two boards, two USB serial ports at 115200 baud, line-based ASCII; the PC is the only link between them, so it coordinates (common duration in `bras.py`, common timestamps in stream mode).
2. Stream mode: one `c <t_ms> a b c` line per board every 20 ms, even at rest (heartbeat); boards answer `T;` every 40 ms and optionally `D;` every 20 ms.
3. Setpoints are stamped at the *planned* cycle time, not wall-clock time: PC jitter never looks like overspeed.
4. Boards replay at local time − offset − 100 ms, offset = running minimum of (arrival − stamp), creeping +0.002 ms per sample (100 ppm drift).
5. Jitter margin: invisible below about 20 ms, look-ahead freezes 20-40 ms, reference holds beyond about 80 ms, stop after 400 ms of silence.
6. PC on the real arm: period p50 20.0 ms, p99 20.3-20.6 ms, worst 96.6 ms at trajectory start (lock + GIL), GC pauses under 2 ms.
7. Server: FastAPI/uvicorn on 127.0.0.1:8770; one 50 Hz `Pilote` thread with one RLock; orders via `asyncio.to_thread`; one reader thread per port; state pushed at 25 Hz; React refreshed at 8 Hz, 3D at frame rate.
8. Pilot states: deconnecte -> connexion -> repos -> activation -> actif; motion modes tenue / poursuite / jog / trajectoire.
9. Override = time scaling: velocity × s, acceleration × s²; pause and soft stop ramp s to 0 in 0.9 s along the path.
10. Simulator `faux_bras.py` speaks the same protocol and runs the same tracking law as the firmware; `test_liaison.py` puts it behind a pty to test the real serial class.
11. Tests: 46 tools + 41 web app, all pass offline; they prove internal and CAD consistency, not that the model matches the arm.
12. Jerks: J1 oscillates at 6.5-7 Hz, arm stretched, 3-6.5°/s, motor at about half the joint amplitude, ±0.55 mm at the tool at override 0.5; not software; open.
13. Wrists: stop-and-go from the servo P-loop dead band; fixed with Kp 64 (J5) and 96 (J6): real stops per pass 8-14 / 25-30 -> 0-6 / 0-3.
14. Real stop = frozen ≥ 80 ms while setpoint > 3°/s (the 0.088° step at 25 Hz makes slower axes look frozen).
15. Ruled out: PC cadence, board cycle (11 ms / 2 ms), playback delay (80/100/120 equal), 1 rpm rounding, J2/J3.
16. Safety: limits and stops in firmware; PC adds tightest-limit merge, 60 mm height, 10 mm mesh collision; jog dead-man 0.3 s; software STOP is not an emergency stop.
17. One program per port: Linux does not lock ttys; any stray character stops a `bouge` or ends a stream; check with `fuser`.
18. Logs: telemetry (20 ms), cycles (20 ms), diag (board cycle), event log; > 100 MB per day; `BRAS_JOURNAUX` keeps them off the Drive.

## Open points and honest limits

- **J1 oscillation is open.** Present it as a well-localised problem: instrumented, PC and software ruled out, mechanism hypothesised (compliant drive + inertia + friction), and a ranked experiment plan (P gain, I gain, driver tuning, `FLUX_ACCELERATION = 0`, then planner-side avoidance or a notch filter).
- **No end-to-end latency or cross-board skew measurement.** The latency budget in section 7.5 is computed from the code.
- **The kinematic model has never been compared with an external measurement**, so every millimetre figure is a joint reading passed through the model.
- **Simulator fidelity**: the firmware law is copied by hand into Python with no automated equivalence test; the simulator has no compliance or inertia.
- **Robustness gaps**: no telemetry-freshness watchdog on the PC; closing the browser does not stop a planned trajectory; software STOP waits for the lock; the hardware emergency stop has not been tested on purpose.
- **Housekeeping**: stale statements in the French guides (section 12), duplicated constants, two parsers, no dependency file, `D;` diagnostics still on (half the serial bandwidth).
- **Architecture will change** when the servos move onto the main ESP32 (one port, no PC-side cross-board coordination). Present the current two-board design as a deliberate bring-up choice whose timestamp scheme already removes most of its drawbacks.
