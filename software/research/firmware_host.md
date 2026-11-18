> Research note produced 2026-10-27 for the software specification. Confidence tags inside: [V]/[SRC] verified in a fetched source, [D] derived, [M]/[MIRROR] unverified, [UNCONFIRMED]/[VERIFY] open. Local file paths mentioned in the note refer to the research scratch area and are not part of the repository.

# 6-DOF Arm: ESP32 Firmware and Host Architecture Research Note

Scope: ESP32 WROOM-32 DevKitC as a real-time I/O bridge. Three subsystems: CAN (TWAI + SN65HVD230, 500 kbit/s, 3x MKS SERVO42D/57D), half-duplex TTL servo bus (UART2, 1 Mbit/s, 3x Feetech ST3215 via Waveshare adapter), I2C (3x AS5600 behind TCA9548A on GPIO21/22). Host: Python 3.11+ over USB serial at 50-100 Hz each way. No ROS.

Legend: **[V]** = seen in a source fetched during this research. **[D]** = derived by calculation here (show your working, re-check). **[M]** = from background knowledge, not verified in this session; check before relying on it.

---

## 1. Firmware architecture on ESP32

### 1.1 Framework choice: Arduino-ESP32 vs pure ESP-IDF

- Arduino-ESP32 3.x is built on ESP-IDF. The fetched docs say the current docs cover Arduino Core 3.3.12 on ESP-IDF 5.5 [V] https://docs.espressif.com/projects/arduino-esp32/en/latest/
- The ESP-IDF TWAI, UART and I2C drivers are the same drivers in both frameworks. Arduino is a wrapper. The fetched Arduino page did not mention a CAN/TWAI API, so confirm the exact header and class names in the version you pin [V for the gap, M for the existence of the driver headers].
- PlatformIO can select either framework (`framework = arduino` or `framework = espidf`) [M] https://docs.platformio.org/en/latest/frameworks/espidf.html
- **Trade-offs for this project**

| Concern | Arduino-ESP32 | Pure ESP-IDF |
|---|---|---|
| TWAI access | Via IDF driver underneath, but wrapper APIs vary by core version [V for IDF API, gap for Arduino API] | Direct, documented [V] |
| UART half-duplex RS485 mode | Reachable through IDF calls; the Arduino `HardwareSerial` wrapper does not expose the RTS-driven mode directly [M] | `uart_set_mode(UART_MODE_RS485_HALF_DUPLEX)` [V] |
| I2C | Wire library is blocking and simple; fine for 3 devices at 400 kHz [M] | New `i2c_master` API with per-device handles and timeouts [V] |
| Timing | `millis()`/`micros()` are fine for logging; use `esp_timer` for periodic work [M] | `esp_timer`, `vTaskDelayUntil`, `esp_timer` callbacks, direct TWDT control [V/M] |
| Watchdogs | Configurable via IDF menuconfig; more hidden in Arduino [M] | Full control [V] |
| Unit testing | PlatformIO Unity works; native tests are awkward because of Arduino.h [M] | Unity via `idf.py test` or PlatformIO; better separation of hardware-free logic [M] |
| Build times | Faster to get a first blink; full rebuilds of the core are slow [M] | Longer initial setup, incremental builds fine [M] |
| Debug | JTAG works with IDF config; Arduino often needs extra flags [M] | OpenOCD/ESP-Prog with `idf.py openocd`/GDB, documented [M] |

**Recommendation [D]:** Use **pure ESP-IDF via PlatformIO (`framework = espidf`)** for the firmware. The control loop needs direct TWAI, RS485-mode UART, `esp_timer`, TWDT subscription and core pinning. These are all first-class in IDF and awkward through Arduino. Arduino is acceptable for a throwaway bring-up sketch. Pin the IDF version in `platformio.ini` so that the TWAI API does not change under you. The TWAI API changed between IDF releases; the fetched 5.5-era doc uses the `twai_node_*` / `twai_onchip_node_config_t` API, while older releases use `twai_driver_install()` [V].

### 1.2 Core assignment

- Under Arduino-ESP32, `loop()` and the Arduino task run on core 1 by default, and the Wi-Fi and lwIP stacks run on core 0 [M]. The fetched Arduino page did not state this; confirm in `CONFIG_ESP_MAIN_TASK_AFFINITY` and the Arduino `main.cpp` for your version.
- Under pure IDF, `app_main` runs on core 0 by default in older releases and the affinity is configurable [M]. Check the version.
- **Layout [D]:**
  - Core 1 (application core): control tick, CAN task, servo-bus task, I2C task, serial bridge task. Nothing else runs here by default.
  - Core 0 (protocol/system core): Wi-Fi (if used), USB/CDC housekeeping, logging flush, watchdog-feeding idle tasks.
  - Pin the control tick and the three I/O tasks to core 1. Keep USB serial I/O on core 0 if the stack allows it, or on core 1 at a lower priority than the control tick. Do not run Wi-Fi at all for this application; it is unnecessary and adds jitter.

### 1.3 Task layout, priorities and periods

Priorities are FreeRTOS priorities (higher number = higher priority). Exact numbers are a suggestion [D]; the relative order is what matters.

| Task | Core | Priority | Period | Purpose |
|---|---|---|---|---|
| `t_ctrl` (control tick) | 1 | 10 | 10 ms (100 Hz) | Read shared snapshot, compute setpoint, clamp, dispatch to I/O task command queues, publish feedback snapshot |
| `t_can` | 1 | 9 | event-driven, paced from `t_ctrl` | TWAI TX/RX for 3 MKS drivers |
| `t_servo` | 1 | 8 | event-driven, paced from `t_ctrl` | Feetech half-duplex bus |
| `t_i2c` | 1 | 7 | 10 ms, offset from `t_ctrl` | TCA9548A channel select + AS5600 reads |
| `t_serial_rx` | 0 | 6 | event (UART/USB RX) | Parse incoming setpoint frames, validate CRC, write to setpoint double buffer |
| `t_serial_tx` | 0 | 5 | event or 100 Hz | Serialise feedback frame, write to USB/UART |
| `t_safety` | 1 | 11 | 1 ms or 2 ms | E-stop GPIO sampling, supply-voltage sampling, heartbeat timeout check |
| `t_log` | 0 | 2 | 100 ms | Flush fault/event ring buffer to host or SD (if fitted) |
| idle | both | 0 | - | TWDT subscribed on core 0 and core 1 |

Rationale [D]:
- The safety task sits above the control task so that an E-stop or heartbeat timeout is handled even if the control tick is late.
- Each I/O task runs at a priority below the control tick but above serial, so bus transactions cannot be starved by host traffic.
- Periodic work uses `esp_timer` periodic callbacks (or a `vTaskDelayUntil` loop) with absolute timing, not `vTaskDelay`, to avoid drift [V on the drift-vs-absolute distinction, see 1.4].

### 1.4 Periodic timing: hardware timers, esp_timer, vTaskDelayUntil

- `vTaskDelay(n)` is relative to the call time and drifts. `vTaskDelayUntil()` takes an absolute reference and does not accumulate drift [V] https://FreeRTOS.org/vtaskdelayuntil.html (cited via search result; the page was not fetched in full).
- Espressif's Task Control guide measures `vTaskDelay(1)` with `esp_timer_get_time()`: first delay about 4.45 ms against a 10 ms tick, steady state about 9.8 ms, so delay granularity is the RTOS tick, not the requested delay [V] https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/get-started/code-development/common-freertos-api/task-control.html
- The same guide notes that FreeRTOS is not designed for microsecond delays [V, via the search summary of the esp-techpedia page; treat as paraphrase].
- **Recommendation [D]:** Drive the 100 Hz control tick from an `esp_timer` periodic callback (microsecond resolution, runs in the esp_timer task, not an ISR), which then does `xTaskNotifyGive` / queue send to the control task. Alternatively use `vTaskDelayUntil` in the control task with `configTICK_RATE_HZ=1000` (check the sdkconfig value). Do not use `vTaskDelay` for the tick.
- Use a hardware timer (`gptimer`) only if the jitter budget is tighter than about 100 us.
- **Jitter figures:** I did not find a reliable, sourced microsecond jitter figure for `vTaskDelayUntil` on ESP32. Measure it yourself: log `esp_timer_get_time()` deltas at the top of the control tick over 10 minutes, with CAN, UART and I2C traffic running. Report min/max/p99 [gap].

### 1.5 Watchdogs

- ESP-IDF has two watchdogs: the Interrupt Watchdog (detects long periods with interrupts disabled or stalled task switching) and the Task Watchdog (TWDT, detects tasks that do not yield) [V] https://docs.espressif.com/projects/esp-idf/en/v4.4.3/esp32/api-reference/system/wdts.html
- TWDT watches idle tasks by default. Other tasks subscribe with `esp_task_wdt_add()`, and the TWDT can also be enabled at runtime [V] (same URL).
- The interrupt watchdog's default response is the panic handler; it can be configured to reset [V] (same URL).
- **Recommendation [D]:** Subscribe `t_ctrl` and each I/O task to the TWDT with a timeout of 100-200 ms (generous for debugging, tighter later). Make the control task feed the watchdog once per tick and check that each I/O task reported a completion in the last N ticks, rather than feeding from each task independently. On a TWDT trip, the safety state machine (section 6) should go to FAULT and cut actuator power, not reboot silently.

### 1.6 Heap, shared state, and double-buffering

- Do not allocate in the control loop. Allocate all TX/RX buffers, frame structs and queues at init. Heap checks: `heap_caps_get_minimum_free_size()` logged at boot and on each fault [M].
- TWAI: the TX queue is allocated at handle creation (documented as about 168 + 4 x `tx_queue_depth` bytes from heap) [V] https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/twai.html
- **Shared state options:**
  - Mutex around a struct: simple, but priority inversion and blocking risk in the control tick. Acceptable for logging snapshots only [D].
  - Queues: good for commands and events (one producer, one consumer). Use `xQueueSend` with timeout 0 from the control tick. Good for TWAI/UART command passing [D].
  - Double-buffer with a sequence counter (seqlock): the producer writes into the inactive buffer and then publishes an index with `std::atomic` or `__atomic` release/acquire. The reader copies the buffer and re-checks the sequence. Best for the setpoint and feedback snapshots: never blocks, no heap, bounded time [D].
- **Recommendation [D]:** Queues for commands and events, seqlock/atomic double-buffer for setpoint and feedback snapshots, one mutex-free producer per buffer.

### 1.7 Unit testing

- Keep the protocol, state machine, clamps and unit conversion in pure C++ with no IDF headers, and test them on the host with Unity or GoogleTest [D].
- PlatformIO `native` environment runs the same test code on the laptop [M] https://docs.platformio.org/en/latest/plus/unit-testing.html
- IDF's own unit test runner runs on target [M].

---

## 2. TWAI / CAN specifics

### 2.1 Driver behaviour (ESP-IDF TWAI)

- Bus-off happens when TEC reaches 256. The node stays bus-off until it recovers [V] https://esp-idf.readthedocs.io/en/latest/api-reference/peripherals/twai.html (search summary).
- Error warning limit: the driver's error warning state is entered when TEC or REC reaches 96; error passive at 128; bus-off at TEC 256 [V] https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/twai.html
- Alerts: bus-off, recovery in progress, recovery complete, error-active/error-passive transitions, above/below error-warning-limit [V] (esp-idf twai page, search summary).
- Recovery (per the latest fetched page): call `twai_node_recover()` from task context while in bus-off. The controller rejoins only after 129 consecutive recessive bits (11 bits each). Track completion via `on_state_change` or `twai_node_get_info()`. Queued frames transmit after recovery [V] https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/twai.html
- Callbacks run in ISR context. Do not call blocking APIs there. `twai_node_transmit()` can be called from an ISR; its timeout is ignored and it returns an error if the queue is full. `twai_node_receive_from_isr()` may only be called from `on_rx_done` [V] (same URL).
- `CONFIG_TWAI_ISR_CACHE_SAFE` requires callback code and context to be in internal RAM [V] (same URL).
- Public TWAI APIs are thread-safe [V] (same URL).

### 2.2 Timing at 500 kbit/s

- The fetched doc gives an 80 MHz example: `brp=8, prop_seg=10, tseg_1=4, tseg_2=5, sjw=3`. Check the arithmetic: 80 MHz / 8 = 10 MHz time quanta; bit time = (1 + prop_seg + tseg_1 + tseg_2) TQ = 1+10+4+5 = 20 TQ... that is the 500 kbit/s value only if the sum is 20 TQ, i.e. 10 MHz / 20 = 500 kbit/s [D]. Sample point = (1+10+4)/20 = 75 %. Re-verify in the page's table before use; the page's text I read gave the 200 kbit/s example for the bitrate field [V for the numbers, D for the arithmetic].
- Prefer the SN65HVD230 timing: the bit-timing config should target a sample point of about 75-87.5 % and SJW 1-3 TQ; check the arithmetic in code, not from memory [D].
- The `bitrate` field of `twai_onchip_node_config_t` is the simpler route; the driver computes the timing [V].

### 2.3 Request/response latency and polling strategy

- Classic CAN frame with 11-bit ID and 8-byte payload: about 111 bits before stuffing overhead, with worst-case stuffing about 135 bits [D; standard CAN frame layout, verify against ISO 11898-1].
- At 500 kbit/s, one frame: 111 bits / 500 kbit/s = 222 us; worst-case stuffed 135 bits = 270 us [D].
- One request + one response to one node: about 0.45-0.55 ms on the wire, plus node processing time (MKS driver reply time, not measured here; expect hundreds of us to a few ms) [D, the node reply time is a gap].
- Three nodes, sequential: 3 x (request + reply) = about 1.4-1.7 ms on the wire, plus processing. This fits within a 10 ms tick with margin [D].
- Pipelined: send all three requests back to back (each ~0.22 ms), then collect replies as they arrive. Wire time falls to about 0.7-0.9 ms plus the slowest reply. This is only better if replies are fast and distinguishable by ID; use distinct response IDs per node [D].
- **Recommendation [D]:** Sequential with a per-node timeout, pipelined only if the sequential budget (about 2-3 ms including processing) is found too tight. Measure reply times first.

### 2.4 Detecting a node that disappeared

- E-stop cuts actuator power; the ESP32 stays powered. The bus will show no ACKs from missing nodes. A transmitter with no ACK gets an error and its TEC rises, which can eventually take the controller bus-off [V for TEC behaviour].
- Do not block on a missing node. Use a per-node deadline (e.g. 3 ms) and mark the node `TIMEOUT` after N consecutive misses (e.g. 3). Move the node into a fault set; stop commanding it. The safety state machine decides what to do.
- Keep the node-presence check out of the control tick's critical path: use a counter, not a blocking wait [D].
- Expect ACK errors when a node is unpowered. Do not let the controller's TEC run away: back off on repeated TX errors, and drop to a low-rate retry while the node is absent [D].

### 2.5 Electrical notes (brief)

- CAN needs 120 ohm termination at each end of the bus. Check the MKS driver's onboard terminator and the length of the bus [M].
- Use a common ground reference (or a shield/drain at one end) between the ESP32, transceiver and drivers. A missing ground reference causes common-mode shift and intermittent errors [M].
- The SN65HVD230 is a 3.3 V transceiver; check its Rs (slope) pin tie [M].

---

## 3. Half-duplex UART servo bus (Feetech ST3215 via Waveshare adapter)

### 3.1 ESP-IDF RS485 half-duplex mode

- Select with `uart_set_mode(uart_num, UART_MODE_RS485_HALF_DUPLEX)`. The driver controls the transceiver direction through RTS [V] https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/uart.html
- The driver asserts RTS when TX FIFO writes start and de-asserts it after the last bit is transmitted [V] (same URL).
- RTS switching happens in the interrupt handler, so there is latency on RTS compared with DTR [V] (same URL).
- Hardware flow control must be disabled in this mode [V] (same URL).
- The page does not describe a TX-done handshake for RTS in this mode. The separate `uart_wait_tx_done()` exists [V] (same URL).
- Pin: RTS must be assigned to a GPIO with `uart_set_pin()`. Use `UART_PIN_NO_CHANGE` for unused signals [V] (same URL).
- Buffers: RX buffer must be larger than the HW FIFO length (`UART_HW_FIFO_LEN`). TX buffer size 0 makes writes block until sent. Event queue handle may be NULL [V] (same URL).
- **Gap:** The Waveshare Bus Servo Adapter (A) does its own TX/RX direction switching in hardware or in its own circuit. If the adapter handles direction automatically (no RTS needed), set the ESP32 UART to plain half-duplex with echo suppression and do not toggle RTS. Check the Waveshare schematic and whether the adapter has a DIR input [gap, M].

### 3.2 How libraries handle TX/RX switching

- The Feetech SCS/STS protocol is a packet protocol with a header, ID, length, instruction, parameters and checksum. Servo replies carry a status error byte [M].
- The Feetech library used by LeRobot (`src/lerobot/motors/feetech/` in the `lerobot` repository) is the reference Python implementation. The fetched listing confirms the folder exists but not its contents [V https://github.com/huggingface/lerobot/tree/main/src/lerobot/motors]. Read `feetech/` and `motors_bus.py` directly for sync-read behaviour and the TX/RX handling.
- Waveshare's public examples for the ST3215 use the same packet protocol [M]. Check Waveshare's wiki and example code for the exact packet bytes and the adapter timing they rely on.
- An Elixir client library for the same family exists and states the default baud rate of 1,000,000 with the STS3215 control table [V] https://hexdocs.pm/feetech/0.2.2/readme.md . It is not an authoritative protocol reference.

### 3.3 Cost of reading feedback from three servos

- UART 8N1: 10 bits per byte [D]. At 1 Mbit/s that is 10 us per byte.
- A position-read request is about 8 bytes [D, depends on instruction]: 80 us on the wire.
- A reply with 2 data bytes is about 8 bytes: 80 us [D].
- Round trip per servo (request + reply + turn-around + inter-packet gap): about 0.2-0.3 ms [D].
- Three servos sequentially: about 0.6-0.9 ms for a position read. Adding load and voltage/temperature reads multiplies this, so read the minimum set per tick and rotate the extra reads over several ticks [D].
- **SYNC_READ / SYNC_WRITE:** The Feetech protocol family is believed to include sync-write and sync-read instructions, which would let one request address all three servos [M]. Confirm in the Feetech protocol manual or in `lerobot/motors/feetech/`. The search did not find documentation for this.
- Sync-write for setpoints: one packet to all three servos, about 8 + 3 x N bytes [D], so one transaction per tick instead of three.

### 3.4 Buffers, timeouts and drops

- Use an RX buffer of at least 256 bytes (two full packets plus margin) and an event queue to detect a complete packet by length [D].
- Timeouts: a reply should arrive within a few ms at 1 Mbit/s. Use a per-servo deadline (e.g. 2 ms) and count consecutive misses [D].
- Checksum errors and short replies should be counted and logged, not silently ignored [D].
- Stale feedback: if a servo misses N reads in a row, mark its feedback stale in the snapshot, and let the safety layer decide [D].

---

## 4. I2C with TCA9548A on ESP32

- ESP-IDF I2C master: standard mode up to 100 kHz, fast mode up to 400 kHz. The page warns the SCL frequency in master mode should not exceed 400 kHz [V] https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/i2c.html
- Slave clock stretching is not supported on ESP32 as slave [V] (same URL). Master clock stretching by the slave is handled by the master controller; `scl_wait_us` should not be too small [V] (same URL).
- Transfer timeouts (`xfer_timeout_ms`), with -1 meaning wait forever. Do not use -1 in the control path [V] (same URL).
- `i2c_master_transmit_receive` is a write then read with no STOP between them, which suits register reads [V] (same URL).
- API (new `i2c_master` driver): `i2c_new_master_bus`, `i2c_master_bus_add_device`, `i2c_master_transmit`, `i2c_master_receive`, `i2c_master_transmit_receive`, `i2c_master_probe`, `i2c_master_bus_reset`, `i2c_del_master_bus` [V] (same URL).
- **Per-encoder cost at 400 kHz [D]:** Each byte is 9 bits including ACK, so 9 bits / 400 kHz = 22.5 us per byte.
  - Channel select to TCA9548A (address 0x70 + 1 data byte): 2 bytes + start/stop, about 60 us.
  - AS5600 angle read: write register address (1 byte), repeated start, read 2 bytes. Total about 4 bytes plus address bytes, about 100-120 us.
  - Per encoder about 170-200 us; three encoders about 0.5-0.6 ms per tick, plus overhead.
- **Address check:** The AS5600 address is fixed at 0x36 and the TCA9548A occupies 0x70-0x77 [M]. Verify on the datasheets.
- **Recovery:** The fetched I2C page documents `i2c_master_bus_reset()` but gives no guidance on when to call it. It does not document a 9-clock bus clear [V for the gap]. Implement a 9-clock SCL pulse with GPIO bit-bang as a last resort, then re-init the bus [D, widely used practice, verify against the NXP I2C spec UM10204 at https://www.nxp.com/docs/en/user-guide/UM10204.pdf (URL from memory, not fetched)].
- **Isolation:** Run I2C in its own task (`t_i2c`) with a short timeout. The control tick never waits on I2C; it reads the latest encoder snapshot [D].
- **Error detection:** Count ESP_ERR_TIMEOUT, ESP_FAIL (NACK), and out-of-range angles. Mark an encoder stale after N misses. The fetched doc says ESP_ERR_TIMEOUT while `xfer_timeout_ms` is parsed points to pull-ups [V]. Check the 4.7 k pull-up on SDA/SCL and the length of the wires, especially through the mux.

---

## 5. Host-to-ESP32 serial link design

### 5.1 Framing

- Plain text/JSON in the real-time path is too slow to parse and too large. It also has no integrity check. Use binary frames [D].
- **COBS (Consistent Overhead Byte Stuffing):** worst case one extra byte per 254 bytes of data, plus the 0x00 delimiter; packets up to 254 bytes get exactly one byte of overhead [V] https://www.stuartcheshire.org/papers/COBSforSIGCOMM/ and https://stuartcheshire.org/papers/COBSforToN/ (both appear in the search results; paper text from search summary).
- **SLIP:** simpler, byte-escape based; worst case about 2x for binary data [M]. COBS is preferred because 0x00 is an unambiguous frame delimiter and the overhead is bounded.
- **Integrity:** CRC-16/CCITT for small frames at 100 Hz or CRC-32 for research-grade logs; CRC-32 costs 4 bytes per frame, which is cheap at this rate [D].
- **Python:** `cobs` (PyPI package, COBS/COBS-R encoder) [V https://pythonhosted.org/cobs/intro.html]. `crcmod` is old and unmaintained; prefer `crc` or `binascii.crc32` for CRC-32 [M].
- **C++ side:** a small hand-written COBS encoder/decoder (about 60 lines) and a CRC-32 table is simpler than pulling in a dependency [D].

### 5.2 Message types

| Type | Direction | Contents |
|---|---|---|
| `SETPOINT` | host -> ESP | seq, host time (us), 6 joint targets (position, velocity feedforward, optional), enable flags, mode |
| `FEEDBACK` | ESP -> host | seq, ESP time (us), state, 3 motor encoders, 3 joint encoders (AS5600), 3 servo positions, loads, status bits, error counters |
| `CONFIG` | host -> ESP | joint limits, gains, direction, zero offsets (versioned) |
| `ACK` | ESP -> host | acknowledges CONFIG and commands with seq |
| `HEARTBEAT` | both | seq, time, state; host sends at 20-50 Hz even when not moving |
| `FAULT` | ESP -> host | fault code, timestamp, joint id, detail |
| `LOG` | ESP -> host | optional event text, low rate, never in the 100 Hz path |

- Every frame: version (u8), type (u8), seq (u16 or u32), timestamp (u32 us wrap, or u64), payload, CRC. Use packed structs with `static_assert` on size in C++ and matching `struct.Struct` formats in Python [D].
- Protobuf/nanopb is possible but adds a dependency and per-message overhead; a versioned packed struct is enough at this rate [D].

### 5.3 Bandwidth

- 8N1 at 10 bits per byte [D]. One-way at 100 Hz with a 100-byte frame: 100 x 100 x 10 = 100 kbit/s [D]. Including COBS + CRC overhead (about 105 bytes): 105 kbit/s [D].
- **115200 baud:** usable about 11.5 kB/s = 115 kbit/s. A 105-byte frame at 100 Hz is 91 % of the link one way. Too tight; any retry or host hiccup will queue [D].
- **921600 baud:** about 92 kB/s = 920 kbit/s. Frame at 100 Hz uses about 11 %. Good margin [D].
- **2 Mbaud:** about 200 kB/s. Plenty. Check that CP2102 and CH340 on the DevKit are rated for it (CP2102 documents up to 2 Mbaud; verify the specific chip revision and the CH340 datasheet) [gap].
- **Recommendation [D]:** 921600 baud, 100 Hz setpoints and feedback, separate heartbeat. Keep 115200 as the bring-up fallback.
- Note: the ESP32 UART0 runs at the rate set by the host, and the DevKit's USB bridge (CP2102 or CH340) passes it through. This is not native USB; see 5.4.

### 5.4 USB-CDC latency

- FTDI chips have a configurable latency timer; the default is 16 ms, and it counts from the last time data was sent back to the PC. Valid range is 1-255 ms [V] https://www.ftdichip.com/Support/Knowledgebase/settingacustomdefaultlaten.htm (URL from search result; page not fetched in full).
- Setting 1 ms on Linux makes the host poll constantly even on an idle port. The kernel reverted the default for this reason [V] (search summary of Linux ftdi_sio patch notes).
- CP2102 and CH340 are not FTDI. Their latency behaviour is driver-specific. Measure, do not assume [gap].
- For the DevKit, measure round-trip latency: send a 100-byte frame, time the echo. Expect a few ms; if the figure approaches 16 ms, that is the FTDI-style latency-timer effect or a USB frame batching issue [D, to be measured].
- Native USB (ESP32-S3 with USB-CDC) avoids the bridge chip. The arduino-esp32 issue report describes USB CDC being faster than UART for a benchmark on ESP32-S2, but also reports failures on ESP32-S3/C3 at arduino-esp32 2.0.3 [V] https://github.com/espressif/arduino-esp32/issues/6765 . This is old; do not rely on it.
- **Gap:** I found no measured round-trip figures comparing CP2102 vs ESP32-S3 native CDC. Measure them on the hardware you will use.
- **Buffer flush:** On the host, use `serial.Serial(..., write_timeout=0)` and avoid `flush()` in the hot path; flush only at shutdown [M].

### 5.5 Python libraries

- `pyserial` for the port. Use a **dedicated reader thread** that does blocking reads with `timeout=` and pushes frames into a thread-safe queue, and a writer thread that takes setpoints from a queue. Asyncio can consume the queue via `loop.call_soon_threadsafe` [M]. Plain `pyserial-asyncio` is an option but adds a layer; a thread is simpler to reason about for timing [D].
- Timestamp frames on receipt (`time.monotonic_ns()`) and carry the ESP timestamp too, so clock offset can be estimated [D].

---

## 6. Safety and state machine

### 6.1 States

| State | Entry | Motion allowed | Actuator power | Notes |
|---|---|---|---|---|
| BOOT | power-on / reset | none | off (default) | Self-test: TWAI up, UART up, I2C scan, encoder presence, E-stop read, supply voltage ok |
| IDLE (DISABLED) | after BOOT or host disconnect | none | on or off per config | Accepts CONFIG and status queries; setpoints ignored |
| READY | self-test passed, host sends ENABLE | none yet | on | Joints hold current position; setpoints only tracked, not applied, until ACTIVE |
| ACTIVE | host ENABLE + setpoints fresh | within clamps | on | Setpoint clamps applied on ESP32 |
| FAULT | any fault (heartbeat timeout, bus error, encoder stale, TWDT trip, joint limit hard hit) | none | off or hold, per fault class | Requires explicit clear from host and a re-check before READY |
| ESTOP | E-stop line active, or power rail drop detected | none | cut by hardware | Latched in firmware until physical reset and operator clear |

### 6.2 Transitions and triggers [D]

- BOOT -> IDLE: self-test passes. BOOT -> FAULT on any failed self-test item.
- IDLE -> READY: host sends `ENABLE` after valid CONFIG (versioned, checksum verified).
- READY -> ACTIVE: host sends `ENABLE_MOTION` with fresh setpoints (age under 50 ms). Start from the current measured position, not from the last commanded value.
- ACTIVE -> READY: host sends `DISABLE_MOTION` (controlled stop, decelerate to zero velocity, hold).
- Any -> FAULT: heartbeat missing for 100-200 ms; setpoint older than limit; CAN/servo node timeout beyond N; encoder stale; joint limit hard limit exceeded; TWDT trip.
- Any -> ESTOP: E-stop input asserted or supply-rail-dropped detector fires. ESTOP takes precedence over all other states.
- ESTOP -> IDLE: only after the E-stop input is released AND the operator issues a clear from the host AND the self-test passes again. Never auto-enable on power return.
- FAULT -> IDLE: host clear command after the cause is recorded and reviewed.

### 6.3 Host disappears

- Preferred [D]: on heartbeat timeout, go to FAULT and **hold position** (keep torque on, close the position loop on the last safe setpoint, decelerate to zero velocity at the configured decel limit). This avoids a sudden drop for a heavy arm.
- Torque-off is the fallback for conditions where holding is unsafe (encoder stale, drive fault, over-temperature). The arm then falls under gravity; this is only acceptable for light or counterbalanced arms or with a mechanical brake [D].
- Make the choice per fault class in config, and log it.

### 6.4 Clamps on the ESP32

- Enforce on the ESP32 regardless of host: position (soft limits inside hard stops), velocity, acceleration and jerk. Units: rad, rad/s, rad/s^2 internally [D].
- Soft limits at a margin inside the hard stops (for example 5 % of range or 5 degrees, whichever is smaller). Crossing the soft limit goes to a slow stop, not to FAULT, and only the hard limit causes FAULT [D].
- Velocity clamp applied to the setpoint slope, not just to the output, so a bad setpoint produces a bounded ramp [D].

### 6.5 E-stop detection

- Read the switched rail or the E-stop contact through a resistor divider into a GPIO, or through an optocoupler, with a debounce and a plausibility check (the line must be in its expected state for N ms) [D].
- Two independent signals are preferable (E-stop contact plus rail voltage through a divider) so that one stuck signal does not hide the state [D]. Note this is for observation; the power cut itself is done by hardware.
- Do not use the GPIO as the only safety function. The power cut in hardware is the safety function; the ESP32 reading is for observation, logging and state.

### 6.6 Brown-out and power

- ESP32 has a brown-out detector (BOD). Configure it, log brown-out resets in NVS or RTC memory on the next boot, and treat a brown-out as FAULT on boot [M].
- The ESP32 stays powered during E-stop, but the MKS drivers and servo bus may lose power. Expect bus errors and no ACKs; the state machine should treat these as ESTOP or FAULT, not as a silent glitch [D].

### 6.7 Fault logging

- Keep a ring buffer of events in RAM with `esp_timer` timestamps (us since boot). Flush to host via LOG frames at low rate. Optionally persist to NVS or SD for post-mortem [D].
- Log every state transition with source and reason, every fault with code, and counters for CAN/UART/I2C errors [D].

### 6.8 Standards context (not compliance)

- ISO 10218 (industrial robot safety) and ISO 13849-1 (performance levels for safety-related control parts) define how safety functions are specified. They are context here, not a compliance target [M]. Check the current editions and revisions; the editions cited from memory may have been superseded.
- IEC 60204-1 defines stop categories 0 (immediate power removal), 1 (controlled stop, then power removal) and 2 (controlled stop, power kept). An E-stop that cuts power is stop category 0; a hold-position fault is closer to category 2 [M].
- Do not claim a safety rating for this bridge. The firmware state machine is an engineering aid.

---

## 7. Host-side architecture (Python 3.11+)

- **Layers [D]:**
  1. `driver/`: serial framing (COBS, CRC-32), packet encode/decode, sequencing, retries, heartbeat. No robot semantics.
  2. `bridge/`: the ESP32 protocol client. Exposes `send_setpoint()`, `read_feedback()`, `configure()`, `enable()`. Owns the reader and writer threads.
  3. `model/`: joint-state model, units (radians, metres, seconds internally), calibration (zero offsets, direction, gear ratio), frame names.
  4. `kinematics/`: forward and inverse kinematics; use a library or a documented DH/URDF model. Frames: base, link, flange, tool.
  5. `trajectory/`: time-parameterised trajectories, jerk-limited profiles, coordinated multi-joint interpolation. Output setpoints at the control rate.
  6. `api/`: synchronous API for scripts; async API for teleop and logging. Single entry point.
  7. `teleop/`: input device layer (gamepad, leader arm, keyboard), deadman switch.
  8. `logging/`: MCAP writer (`mcap` PyPI package, Python reader/writer) [V https://foxglove.dev/blog/introducing-the-mcap-file-format]; Rerun for live plots (`rerun-sdk` on PyPI, imported as `rerun`) [V https://pypi.org/project/rerun-sdk/0.8.0/]. Parquet/HDF5 for datasets [M].
  9. `sim/`: simulation backend (PyBullet or MuJoCo) behind the same `Arm` interface [M].
- **Config:** TOML or YAML, validated with pydantic v2 models at load time [M].
- **Packaging and tooling:** `uv` with `pyproject.toml`; `ruff` for lint and format; `mypy --strict` for typing [M].
- **Test strategy [D]:**
  - Unit tests for COBS/CRC, packet codec, unit conversion, clamps, trajectory, with no hardware.
  - Mock bridge: a fake serial port that replays recorded feedback, to test the API and teleop.
  - Hardware-in-the-loop: short, slow, bench tests with the arm loaded, enable-gated, with a physical E-stop in reach.
  - Simulation-first for trajectories.
- **Logging (research grade) [D]:** Each feedback frame stored with host monotonic time, ESP timestamp, sequence, and the setpoint that produced it. MCAP with a schema per message type; keep a separate run-metadata record with firmware version, config hash and calibration version.

---

## 8. General good practice for robot-arm code

- **SI units internally (rad, m, s), convert at the edges.** Encoder counts and servo raw units convert in the driver layer only [D].
- **Explicit frames and names.** base, link_i, flange, tool. Write them into the config and the logs [D].
- **Never block in the control loop.** Timeouts on every bus transaction [D].
- **Log everything with timestamps.** Host monotonic time and ESP time together [D].
- **Calibration as versioned files, not constants.** Include a schema version and a hash; refuse to run on mismatch [D].
- **Simulation-first testing.** Run every trajectory in sim before hardware [D].
- **Soft start and slow mode on first power-up.** Low velocity and acceleration limits, short moves, a physical E-stop in reach [D].
- **Joint zero and direction conventions.** Write them down per joint: zero position, sign, gear ratio, encoder counts per revolution, and whether the joint encoder is on the output or the motor side [D].
- **Pitfalls:** sign conventions; angle wrap (AS5600 wraps at 360 degrees, so handle unwrap in software); gear-ratio errors (motor vs output units); acceleration units (rad/s^2 vs deg/s^2 vs counts/s^2); MKS and Feetech units differ (MKS in pulses or degrees depending on setting; Feetech in 0-4095 per revolution for ST3215) [M, verify per device manual].

---

## 9. Reference projects

| Project | What it does for the bridge | Loop rate / link | Use it for |
|---|---|---|---|
| PAROL6 (Petar Crnjak) | 6-axis stepper arm, STM32F446 controller, PC over USB, Python commander | README claims up to 100 Hz real-time control; an older log describes commands every 10 ms [V] https://hackaday.io/project/191860-parol6-desktop-robotic-arm and https://github.com/PCrnjak/PAROL-commander-software | Closest analogue: a microcontroller bridge with a Python commander at 100 Hz. Read the commander repository for the upstream serial command set (not documented in the sources I reached) |
| LeRobot (Hugging Face) | Python drives Feetech and Dynamixel buses directly, no MCU bridge | Host-driven bus reads | Reference for the Feetech bus logic in `src/lerobot/motors/feetech/` and `motors_bus.py` [V folder listing] https://github.com/huggingface/lerobot/tree/main/src/lerobot/motors |
| Koch / SO-100 | Feetech-based low-cost arms, LeRobot ecosystem | Host-driven | Calibration conventions and Feetech usage [M] |
| AR4 (Annin Robotics) | Teensy microcontroller with a Python/PC side | Not checked | Bridge pattern [M, not verified] |
| Dummy robot arm (Peng Zhihui) | CAN-driven steppers | Not checked | CAN node pattern with stepper drivers [M, not verified] |
| OpenArm, Thor, BCN3D Moveo | Not checked | Not checked | Listed for completeness; check their serial protocols [gap] |
| micro-ROS | Future option for an ESP32 bridge into ROS 2 | Not applicable | Not needed while avoiding ROS [M] |

**Gap:** I did not reach the PAROL6 serial protocol definition, the loop-rate timing details, or the Feetech sync-read packet format. Each is a first next step.

---

## Uncertainties and gaps

1. **Arduino TWAI API:** The Arduino-ESP32 page fetched did not name a CAN/TWAI API. Confirm the header and class in Arduino 3.3.x before choosing Arduino. Recommendation is IDF regardless.
2. **TWAI bit-timing arithmetic:** The example in the fetched doc (`brp=8`, `prop_seg=10`, `tseg_1=4`, `tseg_2=5`, `sjw=3` at 80 MHz) gives 500 kbit/s only if the sum of segments is 20 TQ. I did not confirm the table; re-derive before use.
3. **TWAI API version:** The docs describe `twai_node_*` (newer) while older releases use `twai_driver_install()`. Pin the IDF version.
4. **Core affinity defaults:** Core 0/1 assignment for Wi-Fi and `loop()` under Arduino 3.x and IDF 5.5 is stated from background knowledge, not from the fetched page.
5. **vTaskDelayUntil jitter:** No sourced microsecond jitter figure found. Measure on the hardware.
6. **MKS SERVO42D/57D CAN protocol:** The search returned only retail listings; no frame layout, command table or baud setting was confirmed. Obtain the official MKS CAN protocol manual. Do not rely on the 500 kbit/s figure from listings.
7. **MKS reply time:** Not measured or sourced. Measure per node.
8. **Feetech SYNC_READ/SYNC_WRITE:** Not confirmed. The search returned only an unrelated Elixir library. Check `lerobot/motors/feetech/` and the Feetech protocol manual.
9. **Waveshare adapter direction control:** Unknown whether the adapter needs RTS or switches automatically. Check the schematic before enabling RS485 mode in the driver.
10. **PAROL6 serial protocol and timing:** Not confirmed. Only the commander's 100 Hz claim and a 10 ms log entry were found.
11. **USB latency:** No measured figures for CP2102 or CH340 round-trip vs ESP32-S3 native CDC. FTDI latency-timer facts are for FTDI chips, not the DevKit's bridge. Measure.
12. **I2C bus recovery:** The fetched doc did not document 9-clock recovery. Use the NXP I2C specification when implementing.
13. **Rerun and MCAP integration:** No direct source found showing Rerun reading or writing MCAP. Treat the two as separate tools.
14. **Standards revisions:** ISO 10218 and ISO 13849-1 editions cited from memory; check current revisions.
15. **Derived numbers:** All bandwidth, bit-time, and per-transaction figures are calculations in this note (marked [D]), not measured. Re-run them with the actual frame sizes in code.

---

## Sources

Fetched or seen in search results during this research (marked [V] above):

- ESP-IDF TWAI (latest): https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/twai.html
- ESP-IDF TWAI (readthedocs, search result): https://esp-idf.readthedocs.io/en/latest/api-reference/peripherals/twai.html
- ESP-IDF UART (latest): https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/uart.html
- ESP-IDF I2C master (latest): https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/i2c.html
- ESP-IDF watchdogs (v4.4.3): https://docs.espressif.com/projects/esp-idf/en/v4.4.3/esp32/api-reference/system/wdts.html
- Arduino-ESP32 docs (3.3.12 / IDF 5.5): https://docs.espressif.com/projects/arduino-esp32/en/latest/
- Espressif Techpedia, FreeRTOS task control: https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/get-started/code-development/common-freertos-api/task-control.html
- FreeRTOS vTaskDelayUntil (cited from search, not fetched): https://FreeRTOS.org/vtaskdelayuntil.html
- COBS, Cheshire and Baker: https://www.stuartcheshire.org/papers/COBSforSIGCOMM/ and https://stuartcheshire.org/papers/COBSforToN/
- Python `cobs` package: https://pythonhosted.org/cobs/intro.html
- FTDI latency timer (search result): https://www.ftdichip.com/Support/Knowledgebase/settingacustomdefaultlaten.htm
- arduino-esp32 USB CDC issue: https://github.com/espressif/arduino-esp32/issues/6765
- LeRobot motors folder: https://github.com/huggingface/lerobot/tree/main/src/lerobot/motors
- Feetech Elixir library README (default baud and STS3215 control table only): https://hexdocs.pm/feetech/0.2.2/readme.md
- PAROL6 Hackaday project: https://hackaday.io/project/191860-parol6-desktop-robotic-arm
- PAROL commander software: https://github.com/PCrnjak/PAROL-commander-software
- Foxglove MCAP introduction: https://foxglove.dev/blog/introducing-the-mcap-file-format
- Rerun Python SDK on PyPI: https://pypi.org/project/rerun-sdk/0.8.0/

Background knowledge, not fetched in this session (verify before use):

- PlatformIO ESP-IDF framework: https://docs.platformio.org/en/latest/frameworks/espidf.html
- PlatformIO unit testing: https://docs.platformio.org/en/latest/plus/unit-testing.html
- NXP I2C-bus specification UM10204: https://www.nxp.com/docs/en/user-guide/UM10204.pdf
- ISO 10218, ISO 13849-1, IEC 60204-1: standards bodies (ISO.org, IEC.ch), paid documents; cite editions from the bodies directly.
</content>
