"""Tests for rffds.waveform and rffds.sync. Run from the repo root:

    python -m unittest discover -s tests -v
"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from rffds import sync, waveform as wf


class TestBuildingBlocks(unittest.TestCase):
    def test_rrc_matched_pair_has_no_isi(self):
        h = wf.rrc_taps(sps=4, rolloff=0.35, span=12)
        rc = np.convolve(h, h)[len(h) - 1:: 4]           # Tx*Rx response at symbol instants
        self.assertAlmostEqual(rc[0], 1.0, places=6)
        self.assertLess(np.max(np.abs(rc[1:])), 2e-3)    # only truncation leaves residual ISI

    def test_zadoff_chu(self):
        z = wf.zadoff_chu(63, 1)
        np.testing.assert_allclose(np.abs(z), 1.0)
        circ = np.fft.ifft(np.abs(np.fft.fft(z)) ** 2)    # circular autocorrelation
        self.assertLess(np.max(np.abs(circ[1:])), 1e-9)

    def test_bad_params_rejected(self):
        for bad in ({"modulation": "ook"}, {"rolloff": 0}, {"zc_length": 64}, {"preamble_reps": 1}):
            with self.assertRaises(ValueError):
                wf.WaveformParams(**bad)


class TestBurst(unittest.TestCase):
    def test_same_seed_same_burst_and_shared_preamble(self):
        p = wf.WaveformParams()
        a, b, c = wf.make_burst(p, 1), wf.make_burst(p, 1), wf.make_burst(p, 2)
        np.testing.assert_array_equal(a.samples, b.samples)
        start, count = a.regions()["preamble"]
        np.testing.assert_array_equal(a.samples[:start + count // 2], c.samples[:start + count // 2])
        self.assertFalse(np.array_equal(a.payload_indices, c.payload_indices))

    def test_level_is_rms_dbfs_for_every_modulation(self):
        for mod in wf.CONSTELLATIONS:
            s = wf.make_burst(wf.WaveformParams(modulation=mod, n_payload_symbols=4096), 0).stats()
            self.assertAlmostEqual(s["rms_dbfs"], -12.0, delta=0.3, msg=mod)
            self.assertLess(s["peak_dbfs"], 0.0, msg=mod)

    def test_clipping_is_refused(self):
        with self.assertRaises(ValueError):
            wf.make_burst(wf.WaveformParams(modulation="64qam", rms_dbfs=-1.0))

    def test_reference_roundtrip(self):
        burst = wf.make_burst(wf.WaveformParams(modulation="16qam"), 7)
        with tempfile.TemporaryDirectory() as d:
            wf.save_reference(burst, Path(d) / "ref")
            back = wf.load_reference(Path(d) / "ref")
        self.assertEqual(back.params, burst.params)
        np.testing.assert_array_equal(back.samples, burst.samples)
        np.testing.assert_array_equal(back.payload_indices, burst.payload_indices)
        # The stored file must equal what the generator makes today from the stored params + seed.
        np.testing.assert_array_equal(wf.make_burst(back.params, back.payload_seed).samples,
                                      back.samples)


class TestSync(unittest.TestCase):
    """Simulated channel: unknown delay, CFO, phase and noise. Sync must undo all of it."""

    def channel(self, tx, delay, cfo, snr_db, rng):
        x = np.concatenate([np.zeros(delay), tx, np.zeros(500)]).astype(complex)
        x *= 0.01 * np.exp(1j * (rng.uniform(0, 2 * np.pi) + 2 * np.pi * cfo * np.arange(len(x))))
        signal_power = np.mean(np.abs(x[np.abs(x) > 0]) ** 2)
        noise_power = signal_power / 10 ** (snr_db / 10)
        noise = rng.normal(size=(len(x), 2)) @ [1, 1j] * np.sqrt(noise_power / 2)
        return x + noise

    def test_finds_every_burst_with_cfo_and_noise(self):
        rng = np.random.default_rng(1234)
        p = wf.WaveformParams()
        tx, starts, bursts = wf.make_train(p, seeds=[10, 11, 12], gap_samples=3000)
        cfo = 4e-4                                     # = 10 kHz at 25 MS/s, the B210 worst case
        x = self.channel(tx, delay=777, cfo=cfo, snr_db=10, rng=rng)

        found = sync.find_bursts(x, p)
        self.assertEqual([d.start for d in found], list(starts + 777))
        for det, burst in zip(found, bursts):
            # Theoretical best (Cramer-Rao) from a 1008-sample preamble at 10 dB is ~3.9e-6 std;
            # this estimator measures ~4.5e-6. Allow ~4 sigma (2e-5 = 500 Hz at 25 MS/s).
            self.assertAlmostEqual(det.cfo, cfo, delta=2e-5)
            r = sync.extract_symbols(x, det, p)[p.n_preamble_symbols:]
            const = wf.CONSTELLATIONS[p.modulation]
            decided = np.argmin(np.abs(r[:, None] - const[None, :]), axis=1)
            np.testing.assert_array_equal(decided, burst.payload_indices)

    def test_noise_alone_finds_nothing(self):
        rng = np.random.default_rng(5)
        x = rng.normal(size=(200_000, 2)) @ [1, 1j]
        self.assertEqual(sync.find_bursts(x, wf.WaveformParams()), [])


if __name__ == "__main__":
    unittest.main()
