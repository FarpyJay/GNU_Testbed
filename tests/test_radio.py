"""Tests for rffds.radio, run against the fake UHD (no hardware). From the repo root:

    python -m unittest discover -s tests -v
"""
import json
import unittest

import numpy as np

from rffds import fake_uhd, radio, sync, waveform as wf
from rffds.radio import Radio, RadioConfig

U1 = "31E9D76"


def loopback_config(**changes):
    """Lab step 12 setup: TX on channel 0 -> 30 dB attenuator -> RX2 on channel 1 of the same unit."""
    base = dict(serial=U1, rate=1e6, rx_channels=(1,), tx_channels=(0,), tx_gain=40.0,
                link_type="conducted", attenuation_db=30.0)
    return RadioConfig(**{**base, **changes})


class TestSafety(unittest.TestCase):
    def test_cap_from_attenuation(self):
        self.assertEqual(radio.tx_gain_cap(loopback_config(attenuation_db=30.0)), 54.75)
        self.assertEqual(radio.tx_gain_cap(loopback_config(attenuation_db=40.0)), 64.75)

    def test_refusals(self):
        with self.assertRaises(ValueError):                 # conducted, no attenuation logged
            radio.tx_gain_cap(loopback_config(attenuation_db=None))
        with self.assertRaises(ValueError):                 # over the air, no approved band
            radio.tx_gain_cap(loopback_config(link_type="over_the_air"))
        with self.assertRaises(ValueError):                 # above the cap: refused before opening
            Radio(loopback_config(tx_gain=60.0), fake_uhd.backend())

    def test_update_rechecks_the_cap(self):
        with Radio(loopback_config(), fake_uhd.backend()) as r:
            r.update(tx_gain=54.75)
            with self.assertRaises(ValueError):
                r.update(tx_gain=55.0)
            self.assertEqual(r.config.tx_gain, 54.75)        # the refused change did not stick

    def test_receive_only_needs_no_attenuation(self):
        Radio(RadioConfig(serial=U1), fake_uhd.backend())

    def test_bad_settings_rejected(self):
        for bad in ({"rx_channels": (2,)}, {"rx_gain": 80}, {"rx_antenna": "RX1"}, {"link_type": "wired"},
                    {"rate": 40e6, "rx_channels": (0, 1)}):
            with self.assertRaises(ValueError, msg=bad):
                RadioConfig(serial=U1, **bad)


class TestSettings(unittest.TestCase):
    def test_open_applies_buffer_fix_and_settings(self):
        b = fake_uhd.backend()
        with Radio(RadioConfig(serial=U1, rx_gain=42.0, rx_dc_offset_tracking=True), b) as r:
            dev = b.last_device
            self.assertEqual(dev.args["serial"], U1)
            self.assertEqual(dev.args["num_recv_frames"], "1024")
            self.assertIn(("rx_gain", 42.0, 0), dev.calls)
            self.assertIn(("rx_dc_offset", True, 0), dev.calls)
            self.assertEqual(r.unit_id, "U1")

    def test_agc_on_skips_manual_gain(self):
        b = fake_uhd.backend()
        with Radio(RadioConfig(serial=U1), b) as r:
            r.update(rx_agc=True)
            self.assertEqual(b.last_device.calls[-1], ("rx_agc", True, 0))

    def test_retunes_are_logged(self):
        with Radio(loopback_config(lo_offset=1e6), fake_uhd.backend()) as r:
            r.update(tx_freq=2.46e9)
            last = r.tune_events[-1]
            self.assertEqual((last["direction"], last["target_hz"]), ("tx", 2.46e9))
            self.assertEqual(last["rf_hz"], 2.46e9 + 1e6)    # LO sits off centre...
            self.assertEqual(last["dsp_hz"], -1e6)           # ...and the FPGA shifts back

    def test_channels_are_fixed(self):
        with Radio(RadioConfig(serial=U1), fake_uhd.backend()) as r, self.assertRaises(ValueError):
            r.update(rx_channels=(0, 1))

    def test_snapshot_is_json_ready(self):
        with Radio(loopback_config(), fake_uhd.backend()) as r:
            snap = json.loads(json.dumps(r.snapshot()))
        self.assertEqual(snap["unit_id"], "U1")
        self.assertEqual(snap["tx_gain_cap_db"], 54.75)
        self.assertEqual(snap["rx"]["1"]["temp_c"], 45.0)
        self.assertTrue(snap["rx"]["1"]["lo_locked"])


class TestCapture(unittest.TestCase):
    def test_clean_capture(self):
        with Radio(RadioConfig(serial=U1, rate=1e6), fake_uhd.backend()) as r:
            cap = r.capture(10_000, start_in=0.25)
        self.assertTrue(cap.ok)
        self.assertEqual(cap.iq.dtype, np.int16)
        self.assertEqual(cap.iq.shape, (1, 20_000))          # I and Q interleaved
        self.assertEqual(cap.n_samples, 10_000)
        self.assertAlmostEqual(cap.start_time_s, 0.25)       # started exactly when scheduled

    def test_overflow_is_counted(self):
        with Radio(RadioConfig(serial=U1, rate=1e6), fake_uhd.backend(overflow_at=[3000])) as r:
            cap = r.capture(10_000)
        self.assertFalse(cap.ok)
        self.assertEqual((cap.overflows, cap.gaps), (1, [3000]))

    def test_sink_receives_every_sample(self):
        chunks = []
        with Radio(RadioConfig(serial=U1, rate=1e6), fake_uhd.backend()) as r:
            cap = r.capture(10_000, sink=chunks.append)
        self.assertTrue(cap.ok)
        self.assertEqual(cap.iq.shape, (1, 0))                # nothing kept in memory
        self.assertEqual(sum(c.shape[1] for c in chunks), 20_000)
        self.assertTrue(all(c.dtype == np.int16 for c in chunks))

    def test_two_captures_in_a_row(self):
        with Radio(RadioConfig(serial=U1, rate=1e6), fake_uhd.backend()) as r:
            a, b = r.capture(5000), r.capture(5000)
        self.assertTrue(a.ok and b.ok)
        self.assertGreater(b.start_time_s, a.start_time_s + 5000 / 1e6)


class TestLoopback(unittest.TestCase):
    """Lab step 12 in simulation: timed TX bursts arrive exactly where they were scheduled."""

    def check_bursts_land_at_their_scheduled_time(self, **fake_options):
        p = wf.WaveformParams()
        train, starts, _ = wf.make_train(p, seeds=[1, 2, 3], gap_samples=2000)
        with Radio(loopback_config(), fake_uhd.backend(**fake_options)) as r:
            cap, report, offset = r.transmit_and_capture(train)
        self.assertTrue(report.ok, report.events)
        self.assertTrue(cap.ok, cap.errors)
        self.assertEqual(offset, 10_000)                     # burst_delay 0.01 s * 1 MS/s
        found = sync.find_bursts(cap.complex(0), p)
        self.assertEqual([d.start for d in found], list(starts + offset))

    def test_bursts_land_at_their_scheduled_time(self):
        self.check_bursts_land_at_their_scheduled_time()

    def test_slow_streamer_setup_does_not_lose_the_burst(self):
        """Lab 2026-12-02: streamers made on first use (~0.15 s) started RX after the burst had gone.
        0.4 s per streamer outlasts the 0.5 s lead, so this fails unless streamers are made at open."""
        self.check_bursts_land_at_their_scheduled_time(stream_setup_s=0.4)

    def test_too_short_lead_is_reported(self):
        with Radio(loopback_config(), fake_uhd.backend()) as r:
            r.capture(1000)                                   # radio clock now 0.1 s past...
            cap, report, _ = r.transmit_and_capture(wf.make_burst(wf.WaveformParams()).samples, lead=-0.05)
        self.assertFalse(cap.ok)
        self.assertEqual(report.events, {"time_error": 1})

    def test_late_burst_is_reported(self):
        with Radio(loopback_config(), fake_uhd.backend()) as r:
            r.capture(1000)                                   # move the radio clock forward
            report = r.transmit(wf.make_burst(wf.WaveformParams()).samples, at=0.0).wait()
        self.assertFalse(report.ok)
        self.assertEqual(report.events, {"time_error": 1})

    def test_clipping_samples_refused(self):
        with Radio(loopback_config(), fake_uhd.backend()) as r, self.assertRaises(ValueError):
            r.transmit(np.full(100, 1.5 + 0j))


if __name__ == "__main__":
    unittest.main()
