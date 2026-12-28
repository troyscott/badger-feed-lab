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


def pulse(active):
    screen.pen = GREEN if active else AMBER
    if active:
        for x, y, w, h in ((0, 9, 9, 3), (8, 1, 3, 11), (11, 1, 3, 19),
                           (14, 9, 3, 11), (17, 9, 10, 3)):
            screen.rectangle(275 + x, 39 + y, w, h)
    else:
        screen.rectangle(275, 48, 27, 3)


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
        line(42, "Your computer simulates", FG)
        line(65, "a job that checks in.", FG)
        line(96, "HALCYON changes every 4s.")
        line(119, "Last update = time since")
        line(142, "the last valid reply.")
        line(173, "8s without one = STALE", AMBER)
        line(210, "UP Back            HOME Exit")
        return

    line(10, "GRID CARD  /  JOB DEMO")
    line(40, tag, GREEN if tag == "CURRENT" else AMBER)
    pulse(age is not None and age < 8)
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
                last_good = endpoint
                stop_discovery()
                end_probe()
                note = "Demo feed received"
        except (OSError, ValueError, TypeError, IndexError):
            end_probe()
            endpoint = None
            note = "Feed unavailable"
    elif link and endpoint is not None and ticks_diff(now, next_poll) >= 0:
        next_poll = ticks_add(now, 2300)
        try:
            nonce = "%08x%08x" % (getrandbits(32), getrandbits(32))
            probe = Probe(endpoint[0], endpoint[1], nonce)
            deadline = ticks_add(now, 1450)
            note = "Checking demo feed"
        except OSError:
            end_probe()
            endpoint = None
            note = "Feed unavailable"
    # The badge runtime keeps HOME and refresh active.
    draw(now)


run(update)
