"""Constants for the IR Remote integration."""

from __future__ import annotations

DOMAIN = "ir_remote"

# Config entry data keys.
CONF_FINGERPRINT = "fingerprint"
CONF_TIMINGS = "timings"
CONF_RECEIVER = "receiver"
CONF_TRANSMITTER = "transmitter"

# Options keys (all timing windows in seconds).
OPT_DEBOUNCE_WINDOW = "debounce_window"
OPT_DOUBLE_CLICK_WINDOW = "double_click_window"
OPT_IMMEDIATE_SINGLE = "immediate_single"
OPT_LEARN_TIMEOUT = "learn_timeout"
OPT_NEW_PRESS_WINDOW = "new_press_window"

# Defaults — tuned for typical consumer IR remotes.
DEFAULT_DEBOUNCE_WINDOW = 0.25
DEFAULT_DOUBLE_CLICK_WINDOW = 2.0
DEFAULT_IMMEDIATE_SINGLE = False
DEFAULT_LEARN_TIMEOUT = 60.0
DEFAULT_NEW_PRESS_WINDOW = 0.5

# IR carrier frequency used when reconstructing commands for transmission (Hz).
IR_CARRIER_FREQUENCY = 38000

# How many times to transmit a frame per button press, and the gap between
# repeats (seconds).  Repeats help marginal reception but devices that count
# discrete presses (e.g. fan speed steps) will act once per repeat.
TRANSMIT_REPEATS = 1
TRANSMIT_REPEAT_GAP = 0.03

# Event type values.
EVENT_TYPE_UNKNOWN = "unknown"
