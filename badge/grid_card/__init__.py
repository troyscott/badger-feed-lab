"""Fictional paper-run monitor. No account credentials or order controls."""
import os
import sys
from time import ticks_add, ticks_diff, ticks_ms
from random import getrandbits

APP_DIR = "/system/apps/grid_card"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

from transport import Discovery, Probe
import wifi

badge.mode(HIRES | VSYNC)
screen.font = font.nope
BG = color.rgb(10, 22, 17)
FG = color.rgb(232, 241, 210)
MUTED = color.rgb(155, 181, 158)
GREEN = color.rgb(200, 244, 126)
AMBER = color.rgb(255, 201, 117)

RED = color.rgb(255, 114, 104)
SWEEP = color.rgb(255, 228, 211)
DIM = color.rgb(93, 140, 93)
SEARCH = color.rgb(145, 115, 65)
beats = 0
response_ms = None
sent_at = None
failed_at = None

probe = None
endpoint = None
last_good = None
discovery = None
deadline = ticks_ms()
next_poll = ticks_ms()
wifi_at = ticks_ms()
link = False
note = "Connecting to Wi-Fi"
last = None
last_at = ticks_ms()
wifi.connect(timeout=6, retries=100000)


show_help = False
EXPLANATIONS = {
    "CURRENT": "Job is on schedule",
    "STARTING": "Job is starting up",
    "OVERDUE": "Job missed a check-in",
    "STOPPED": "Job has stopped",
    "UNKNOWN": "No update received yet",
    "STALE": "Job status may be outdated",
}


def line(y, text, ink=MUTED):
    screen.pen = ink
    screen.text(text, 14, y)


# Pixel offsets from the baseline form a diagonal ECG trace.
TRACE = (0, -1, -2, -3, -2, -1, 0, 1, 2, 1, -2, -5, -8, -11,
         -8, -5, -2, 1, 4, 7, 10, 8, 6, 4, 2, 0, 0, 0,
         -1, -2, -3, -4, -3, -2, -1, 0)


def pulse(now, tag):
    if tag == "STALE":
        screen.pen = RED
        screen.rectangle(254, 48, 50, 3)
        # The sweep tracks elapsed time, never a successful poll.
        phase = (ticks_diff(now, last_at) - 8000) % 2000
        x = 254 + phase * 44 // 2000
        screen.pen = SWEEP
        screen.rectangle(x, 47, 7, 5)
        screen.rectangle(x + 1, 46, 5, 7)
        return
    if failed_at is not None and ticks_diff(now, failed_at) < 420:
        screen.pen = AMBER
    elif probe is not None:
        screen.pen = FG
    elif tag == "UNKNOWN":
        screen.pen = AMBER if now % 1600 < 800 else SEARCH
    else:
        elapsed = ticks_diff(now, last_at)
        screen.pen = GREEN if elapsed < 145 or 230 <= elapsed < 400 else DIM
    screen.rectangle(254, 48, 8, 3)
    for x, offset in enumerate(TRACE):
        screen.rectangle(261 + x, 48 + offset, 2, 3)
    screen.rectangle(297, 48, 7, 3)


def stop_sign():
    # Two concentric octagons with a small white stop square.
    for inset, ink in ((0, FG), (2, RED)):
        screen.pen = ink
        edge = 24 - 2 * inset
        cut = 7 - inset // 2
        for i in range(cut):
            margin = cut - i
            x = 108 + inset + margin
            screen.rectangle(x, 37 + inset + i, edge - 2 * margin, 1)
            screen.rectangle(x, 60 - inset - i, edge - 2 * margin, 1)
        screen.rectangle(108 + inset, 37 + inset + cut, edge, edge - 2 * cut)
    screen.pen = FG
    screen.rectangle(116, 45, 8, 8)


def starting_bar(now):
    # An indeterminate bar indicates activity without implying a percentage.
    screen.pen = SEARCH
    screen.rectangle(120, 45, 86, 8)
    screen.pen = AMBER
    offset = abs(now % 2000 - 1000) * 60 // 1000
    screen.rectangle(122 + offset, 46, 22, 6)


def overdue_clock():
    screen.pen = AMBER
    for x, y, w, h in ((5, 0, 10, 2), (5, 18, 10, 2),
                       (0, 5, 2, 10), (18, 5, 2, 10),
                       (9, 4, 2, 7), (11, 10, 2, 2), (13, 11, 2, 2)):
        screen.rectangle(110 + x, 39 + y, w, h)
    for i in range(4):
        for x in (111 + i, 127 - i):
            screen.rectangle(x, 43 - i, 2, 2)
            screen.rectangle(x, 53 + i, 2, 2)


def envelope():
    screen.pen = GREEN
    screen.rectangle(14, 174, 22, 16)
    screen.pen = BG
    screen.rectangle(16, 176, 18, 12)
    screen.pen = GREEN
    for i in range(5):
        screen.rectangle(15 + i * 2, 176 + i, 3, 2)
        screen.rectangle(32 - i * 2, 176 + i, 3, 2)


def draw(now):
    age = ticks_diff(now, last_at) // 1000 if last is not None else None
    tag = "UNKNOWN" if last is None else ("STALE" if age >= 8 else last["state"].upper())
    screen.pen = BG
    screen.clear()
    if show_help:
        line(10, "GRID CARD  /  QUICK GUIDE", GREEN)
        line(42, "Heartbeats   %d" % beats, FG)
        line(66, "Last reply   " + ("%d ms" % response_ms if beats else "--"), FG)
        line(98, "Green pulse = fresh reply")
        line(122, "HALCYON changes every 4s.")
        line(146, "Age counts from last reply.")
        line(173, "8s without one = STALE", AMBER)
        line(210, "UP Back            HOME Exit")
        return

    line(10, "GRID CARD  /  JOB DEMO")
    line(40, tag, GREEN if tag == "CURRENT" else RED if tag in ("STOPPED", "STALE") else AMBER)
    if tag == "OVERDUE":
        overdue_clock()
    elif tag == "STOPPED":
        stop_sign()
    elif tag == "STARTING":
        starting_bar(now)
    pulse(now, tag)
    line(65, EXPLANATIONS[tag], FG)
    if last is None:
        line(102, note, FG)
        line(130, "Use the same Wi-Fi as")
        line(154, "the computer running")
        line(178, "bench_feed.py")
    else:
        line(98, "Last update  %ds ago" % age, FG)
        if tag == "STALE":
            line(130, note)
            line(154, "Check Wi-Fi and the feed")
            line(178, "Retrying automatically")
        else:
            line(124, "Job     " + last["run_id"])
            line(146, "Signal  " + last["marker"])
            message = last.get("message")
            if message:
                envelope()
                screen.text(message, 44, 171)
            else:
                line(178, "Checking every 2.3s" if endpoint else "Retrying automatically")
    line(210, "UP Help SELECT Check HOME Exit")


def end_probe():
    global probe
    if probe is not None:
        probe.close()
        probe = None


def stop_discovery():
    global discovery
    if discovery is not None:
        discovery.close()
        discovery = None


def update():
    global discovery, endpoint, last_good, show_help
    global beats, response_ms, sent_at, failed_at
    global probe, deadline, next_poll, wifi_at, link, note, last, last_at
    now = ticks_ms()
    if ticks_diff(now, wifi_at) >= 0:
        wifi_at = ticks_add(now, 350)
        try:
            link = wifi.connect()
        except (OSError, ValueError):
            link = False
        if not link:
            end_probe()
            stop_discovery()
            endpoint = last_good = None
            note = "Connecting to Wi-Fi"
    if badge.pressed(BUTTON_UP):
        show_help = not show_help
    if badge.pressed(BUTTON_SELECT):
        next_poll = now
    if link and endpoint is None and ticks_diff(now, next_poll) >= 0:
        note = "Finding demo feed"
        try:
            if discovery is None:
                discovery = Discovery()
            # Prefer the newest announcement when Wi-Fi delivers a burst.
            for _ in range(6):
                candidate = discovery.update()
                if candidate is None:
                    break
                endpoint = candidate
        except (OSError, ValueError):
            stop_discovery()
            if last_good is None:
                next_poll = ticks_add(now, 2300)
            note = "Discovery unavailable"
        # A restarted feed can answer HTTP before its broadcast arrives.
        # Keep listening during retries so a moved feed can take over.
        if endpoint is None:
            endpoint = last_good
    if probe is not None:
        try:
            if ticks_diff(now, deadline) >= 0:
                raise OSError("timeout")
            row = probe.update()
            if row is not None:
                last, last_at = row, now
                beats += 1
                response_ms = ticks_diff(now, sent_at)
                failed_at = None
                last_good = endpoint
                stop_discovery()
                end_probe()
                note = "Demo feed received"
        except (OSError, ValueError, TypeError, IndexError):
            end_probe()
            endpoint = None
            failed_at = now
            note = "Feed unavailable"
    elif link and endpoint is not None and ticks_diff(now, next_poll) >= 0:
        next_poll = ticks_add(now, 2300)
        try:
            nonce = "%08x%08x" % (getrandbits(32), getrandbits(32))
            probe = Probe(endpoint[0], endpoint[1], nonce)
            sent_at = now
            deadline = ticks_add(now, 1450)
            note = "Checking demo feed"
        except OSError:
            end_probe()
            endpoint = None
            failed_at = now
            note = "Feed unavailable"
    # The badge runtime keeps HOME and refresh active.
    draw(now)


run(update)
