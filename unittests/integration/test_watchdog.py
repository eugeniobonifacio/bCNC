"""Serial watchdog: a controller that stops answering is reported, and its
recovery too. A normal run reports nothing."""

import os
import signal
import unittest

from test_streaming import SimulatorTestCase  # noqa: E402  (sets sys.path)

import Sender  # noqa: E402


@unittest.skipUnless(hasattr(os, "openpty"), "pty not available")
class WatchdogTest(SimulatorTestCase):
    def watchdog(self):
        return [e for e in self.s.errors if e.startswith("WATCHDOG")]

    def test_no_rx_and_recovery(self):
        self.connect()
        os.killpg(self.sim.pid, signal.SIGSTOP)  # controller goes silent
        try:
            self.assertTrue(
                self.s.waitFor(lambda: any("no data from controller" in e
                                           for e in self.watchdog()),
                               Sender.WD_NO_RX + 3 * Sender.WD_PERIOD),
                f"no watchdog report: {self.watchdog()}")
        finally:
            os.killpg(self.sim.pid, signal.SIGCONT)
        self.assertTrue(
            self.s.waitFor(lambda: "WATCHDOG: recovered (no_rx)"
                           in self.s.errors, 3 * Sender.WD_PERIOD),
            f"no recovery report: {self.watchdog()}")

    def test_silent_during_homing(self):
        # GRBL answers nothing, not even "?", until homing ends
        self.connect()
        os.killpg(self.sim.pid, signal.SIGSTOP)
        try:
            self.s.sendGCode("$H")
            self.s.waitFor(lambda: False,
                           Sender.WD_IDLE_PENDING + 2 * Sender.WD_PERIOD)
            self.assertEqual(self.watchdog(), [])
        finally:
            os.killpg(self.sim.pid, signal.SIGCONT)
        self.assertTrue(self.s.waitFor(lambda: self.s.oks or self.s.received,
                                       5))
        self.assertEqual(self.watchdog(), [])

    def test_run_without_reports(self):
        self.connect()
        self.s.runLines([f"G1 X{i} Y{i} F3000" for i in range(1, 30)])
        self.assertTrue(self.s.waitFor(lambda: not self.s.running, 60))
        self.s.waitFor(lambda: False, 2 * Sender.WD_PERIOD)
        self.assertEqual(self.watchdog(), [])


if __name__ == "__main__":
    unittest.main()
