"""Exercise the real badge update loop with a fake display, clock and Wi-Fi."""
import os
from pathlib import Path
import runpy
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from bench_feed import announce
from test_badge_bench import transport


class DiscoveryTests(unittest.TestCase):
    def test_announcement_round_trip(self):
        sock = Mock()
        announce(sock, 9001)
        packet, target = sock.sendto.call_args.args
        self.assertEqual(target, ("255.255.255.255", 8769))
        discover = transport.Discovery.__new__(transport.Discovery)
        discover.sock = Mock()
        discover.sock.recvfrom.return_value = packet, ("172.17.1.2", 41234)
        self.assertEqual(discover.update(), ("172.17.1.2", 9001))
        for host in ["127.0.0.1", "172.32.1.2", "8.8.8.8"]:
            self.assertIsNone(transport.advertised_feed(packet, host))
        for raw in [b"LIVE 8768", packet + b" extra", b"GRID-CARD/1 PAPER 0",
                    b"GRID-CARD/1 PAPER 65536", b"GRID-CARD/1 PAPER -1"]:
            self.assertIsNone(transport.advertised_feed(raw, "10.0.0.1"))

    def test_badge_finds_new_host_after_outage(self):
        screen, badge, run, wifi = Mock(), Mock(), Mock(), Mock()
        badge.pressed.return_value = False
        wifi.connect.return_value = True
        clock = Mock(return_value=0)
        env = dict(screen=screen, badge=badge, run=run, font=Mock(), color=Mock(),
                   HIRES=1, VSYNC=2, BUTTON_SELECT=3, BUTTON_UP=4)
        client = SimpleNamespace(Discovery=Mock(), Probe=Mock())
        client.Discovery.return_value.update.side_effect = [
            None, ("192.168.1.5", 8768), None, None, None,
            ("192.168.1.5", 8768), ("10.0.0.9", 9100), None]
        row = dict(state="current", marker="DEMO 01", run_id="DEMO-017")
        client.Probe.return_value.update.side_effect = [
            row, OSError("offline"), None, row, OSError("offline"), OSError("offline"),
            dict(row, marker="DEMO 02", message="Hello Badger!")]
        with patch.dict(sys.modules, wifi=wifi, transport=client, local_config=None), \
             patch.object(os, "chdir"), patch.object(sys, "path", sys.path.copy()), \
             patch.multiple(time, create=True, ticks_ms=clock, ticks_add=int.__add__,
                            ticks_diff=int.__sub__):
            runpy.run_path(str(Path("badge/grid_card/__init__.py")), init_globals=env)
            update = run.call_args.args[0]

            def frame(ms, tag):
                screen.text.reset_mock()
                clock.return_value = ms
                update()
                screen.text.assert_any_call(tag, 14, 40)

            frame(0, "UNKNOWN")
            screen.text.assert_any_call("bench_feed.py", 14, 178)
            frame(10, "UNKNOWN")
            frame(20, "CURRENT")
            screen.text.assert_any_call("Job is on schedule", 14, 65)
            badge.pressed.side_effect = lambda button: button == 4
            update()
            screen.text.assert_any_call("8s without one = STALE", 14, 173)
            update()
            badge.pressed.side_effect = None
            frame(2310, "CURRENT")
            frame(2320, "CURRENT")
            # Same address, no new UDP announcement, long outage.
            frame(8019, "CURRENT")
            frame(8020, "STALE")
            screen.text.assert_any_call("Retrying automatically", 14, 178)
            frame(8030, "CURRENT")
            frame(10319, "CURRENT")
            frame(10320, "CURRENT")
            # A later failure spans a simulated session timeout and a port change.
            frame(1800000, "STALE")
            frame(1800010, "STALE")
            frame(1802300, "STALE")
            frame(1802310, "CURRENT")
            screen.text.assert_any_call("Signal  DEMO 02", 14, 146)
            screen.text.assert_any_call("Hello Badger!", 44, 171)
            self.assertEqual([call.args[:2] for call in client.Probe.call_args_list],
                             [("192.168.1.5", 8768)] * 5 + [("10.0.0.9", 9100)])
