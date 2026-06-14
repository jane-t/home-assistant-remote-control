# IR Remote Buttons

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Home Assistant custom integration (HACS-compatible) for ESPHome-based IR transceivers, plus a ready-made template-fan package for controlling an IR ceiling fan.

Two-way IR in one integration:

- **Detect** — incoming button presses fire Home Assistant events for use in automations
- **Send** — each learned button also creates a pressable `button` entity that transmits the exact captured IR frame

Built on [dhruvb14/hacs](https://github.com/dhruvb14/hacs), extended with transmit support and verbatim frame replay.

Tested with an **Athom RF IR Remote** (ESP-based, exposes `infrared` receiver and transmitter entities) controlling a 6-speed IR ceiling fan.

---

## Requirements

- Home Assistant 2026.6.0 or later (needs the core `infrared` platform)
- A device exposing `infrared` entities — e.g. the Athom RF IR Remote, or an ESP32/ESP8266 flashed with the provided ESPHome configs
- The `infrared-protocols` library (installed automatically by the core `infrared` integration — this integration deliberately declares no requirements of its own)

---

## Installation

### Via HACS

1. HACS → ⋮ (top right) → **Custom repositories** → add
   `https://github.com/jane-t/home-assistant-remote-control` as category **Integration**.
2. Search for **IR Remote Buttons**, install it, and restart Home Assistant.

### Manual

1. Copy `custom_components/ir_remote/` into `config/custom_components/`.
2. Restart Home Assistant (a full restart — reload is not enough for code changes).

### ESPHome firmware (if you need a transceiver)

Flash `esphome/ir-transceiver-esp32.yaml` (recommended, RMT-based) or `esphome/ir-transceiver-esp8266.yaml`. Copy `esphome/secrets.yaml.example` to `secrets.yaml` first. Wiring is documented in the YAML comments. If long fan-remote frames get truncated, raise `memory_blocks`.

---

## Setup

1. **Settings → Devices & Services → Add Integration → IR Remote Buttons**
2. Pick the **infrared receiver** entity (required) and optionally the **infrared transmitter** entity — the transmitter enables virtual send buttons.
3. Learn buttons via the entry's **Add button** flow:
   - **Learn from remote** — a progress dialog says "Press the button on your remote now…"; press it, then confirm with a second press. The exact raw timings are captured and stored alongside the protocol fingerprint.
   - **Enter code manually** — paste a raw bit string (`010101…`) or NEC code (`nec:fe01:11`).

### Options (Configure)

| Option | Default | Notes |
|---|---|---|
| Transmitter entity | — | Add/change after setup |
| Debounce window | 0.25 s | Repeat frames inside this window are ignored |
| New-press gap | 0.5 s | Gap required to count as a new press |
| Double-click window | 2.0 s | Window for `_2x` detection |
| Learn timeout | 60 s | Wait during learning |
| **Fire single press immediately** | off | **Turn this ON if you build feedback loops** (see fan package). Off = single presses are held for the double-click window, adding up to 2 s latency |

### Entities created

| Entity | Purpose |
|---|---|
| `event.<name>_buttons` | Fires on every detected press. `event_type` = the learned button name (e.g. `Living Room Fan Speed Plus`); double-clicks fire `<name>_2x`; unrecognised signals fire `unknown`. Attribute `fingerprint` carries the decoded code. |
| `button.<…>` (one per learned button) | Press to transmit. Replays the exact captured timings, so it works for any protocol — not just NEC. |

### Event semantics — read this if you automate on events

- **Delayed mode (default):** a single press fires after the 2 s double-click window. Two quick presses fire **one** `_2x` event (counts as two presses).
- **Immediate mode:** every press fires instantly; a quick second press fires an **additional** `_2x` event (so `_2x` = one *extra* press). Use this mode for closed-loop control.

---

## The fan package

`homeassistant/fan_package.yaml` turns four learned buttons (Power Toggle, Speed Plus, Speed Minus, Swing Toggle) into a proper `fan` entity with 6 speeds, for a fan whose speed cycles 1→6 and wraps in both directions.

### Design

IR is one-way, so the package tracks *assumed* state in helpers — but with a twist that keeps it honest: **the IR receiver hears every frame, including the ones HA itself transmits.** A single automation books all observed presses into the helpers, so state stays correct whether the physical remote or HA pressed the button. The fan's own action blocks only transmit; they never touch the helpers.

Speed changes go through `script.living_room_fan_set_speed`, which runs a **closed feedback loop**: press → wait for the receiver-confirmed helper update → re-evaluate → press again if needed (capped at 12 iterations, `mode: restart` so a new slider move cancels an in-flight run). This self-corrects for lost frames. It steps directly up or down without crossing the 1↔6 rollover, which proved unreliable when stepping quickly.

### Installation

1. Copy `homeassistant/fan_package.yaml` to `/config/packages/`, and enable packages:

   ```yaml
   # configuration.yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

2. Replace the entity IDs near the top of the file with yours (four buttons + the event entity).
3. **The automation's matching relies on the learned button names containing** `power toggle`, `swing toggle`, `speed plus`, `speed minus` (case-insensitive substring match — tolerant of word-order differences).
4. **Turn ON "Fire single press immediately"** in the integration options — the package's event counting assumes immediate mode.
5. Check Configuration, then restart (first time). Later edits to the package only need the relevant YAML reloads (Scripts / Automations / Template entities) — no restart.
6. Sync the starting state: set the three helpers to match the fan's actual state.

### Debugging the speed script

Settings → Automations & Scenes → Scripts → *Living Room Fan - set speed* → ⋮ → **Traces** shows every run: each loop iteration, what the wait saw, and timing. You can also invoke it from Developer Tools → Actions with any `target` (0 = off, 1–6 = speed). YAML-defined scripts are read-only in the visual editor, but traces and reload-without-restart work fully.

---

## Dashboard card

An entities card showing everything, including the helpers for quick manual re-sync if the fan ever gets out of step (edit the helpers directly — don't press the buttons, every press is heard and booked):

```yaml
type: entities
title: Living Room Fan — IR Sync
entities:
  - entity: fan.living_room_fan
    name: Fan
  - type: divider
  - entity: input_boolean.living_room_fan_power
    name: Assumed power
  - entity: input_number.living_room_fan_speed
    name: Assumed speed
  - entity: input_boolean.living_room_fan_swing
    name: Assumed swing
  - type: divider
  - entity: button.ir_living_room_living_room_fan_power_toggle
    name: Send Power Toggle
  - entity: button.ir_living_room_living_room_fan_speed_plus
    name: Send Speed Plus
  - entity: button.ir_living_room_fan_living_room_speed_minus
    name: Send Speed Minus
  - entity: button.ir_living_room_living_room_fan_swing_toggle
    name: Send Swing Toggle
  - type: divider
  - entity: event.ir_living_room_buttons
    name: Last IR event
```

### Automation example (responding to the physical remote)

```yaml
automation:
  - alias: Dim lights when fan power pressed
    triggers:
      - trigger: state
        entity_id: event.ir_living_room_buttons
        not_to: [unavailable, unknown]
    conditions:
      - condition: template
        value_template: >-
          {{ 'power toggle' in trigger.to_state.attributes.event_type | lower }}
    actions:
      - action: light.turn_on
        target:
          entity_id: light.living_room
        data:
          brightness_pct: 30
```

---

## Troubleshooting

**Learning wizard stuck at "Please wait, starting configuration wizard"**
HA is trying to install requirements and can't reach `wheels.home-assistant.io`. This integration declares no requirements precisely to avoid this; if you see it, check the HA host's network/DNS.

**Button transmits (ESP log shows activity) but the device doesn't respond**
Check the stored code type and timings: enable debug logging (below) and press the button — the log line shows `captured timings: yes/no`. Buttons learned by capture replay the exact frame; `no` means a manually entered code using lossy NEC-style reconstruction. Also verify the device is actually IR (many "RF IR" fan remotes are 433 MHz RF — an IR LED cannot control those), and try carrier 36/40 kHz if needed (`IR_CARRIER_FREQUENCY` in `const.py`).

**Device acts multiple times per single press**
`TRANSMIT_REPEATS` in `const.py` is 1 by default. Don't raise it for devices that count discrete presses (fan speed steps).

**Automation doesn't react to a button**
Check the *exact* `event_type` string: press the button and look at the event entity in Developer Tools → States, or open the tracking automation's trace and read the `etype` variable. The event type is the name typed at learn time — word order and case matter for exact matches.

**Assumed fan state drifts**
Use the dashboard card's helper rows to correct it manually. Drift usually means frames are being missed by the receiver — check range/aim, or the ESPHome log.

**Code changes don't take effect**
Python file changes always need a full HA restart. Package YAML changes only need the relevant reload (Scripts/Automations/Template entities/Helpers).

**Translation errors like `MISSING_VALUE ... "fingerprint"`**
Stale cached translations. Make sure `translations/en.json` was copied with the rest, restart HA, and hard-refresh the browser.

**Two learning presses don't match / rolling codes**
Remotes with rolling codes cannot be learned. For ordinary remotes, hold steady and press cleanly.

---

## Repository layout

```
custom_components/ir_remote/   The integration
  __init__.py                  Setup, ConfigEntryNotReady guard, platform forwarding
  config_flow.py               Setup, options, and the Add-button learning flow
  engine.py                    Fingerprinting (NEC decode + raw fallback) and click engine
  event.py                     Event entity (detection)
  button.py                    Virtual buttons (transmission, verbatim timings replay)
  const.py                     All constants
  strings.json / translations/ UI text
esphome/                       Ready-to-flash transceiver configs (ESP32 / ESP8266)
homeassistant/fan_package.yaml Template fan + helpers + tracking automation + speed script
hacs.json                      HACS metadata (name, minimum HA version)
```

## Debug logging

```yaml
logger:
  logs:
    custom_components.ir_remote: debug
```

## Credits

Detection engine, learning flow, and ESPHome configs based on [dhruvb14/hacs](https://github.com/dhruvb14/hacs).

## License

Released under the [MIT License](LICENSE).
