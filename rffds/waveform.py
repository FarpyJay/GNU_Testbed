r"""Burst waveform generator (Track C, milestone C3). Pure numpy, runs offline, touches no radio.

One burst, left to right in samples:

    | guard zeros | preamble: R repeats of a Zadoff-Chu sequence | payload symbols | guard zeros |
                  \____________ pulse-shaped together with one RRC filter ____________/

* The preamble is identical in every burst. Receivers use it to find the burst, estimate CFO and
  align to the sample (rffds.sync). It is also the fixed-content region for the ML side.
* The payload is drawn from a seeded RNG. "Fixed" payload mode = reuse one seed for every burst;
  "random" mode = a new seed per burst. Either way the seed is the payload_id, and the payload
  symbols are also stored in the reference file.
* Average power is fixed by rms_dbfs, identical for every modulation. PAPR then follows from the
  modulation and the RRC roll-off (the knobs for the Tx-power / PA question, brief §4.5).

Lengths are in samples or symbols, never seconds: the sample rate is chosen at transmit time,
so one reference file works at any rate. Occupied bandwidth = rate / sps * (1 + rolloff).

Command line (writes OUT.sigmf-meta and OUT.sigmf-data):
    python -m rffds.waveform OUT [--seed N] [--sps 4] [--modulation 16qam] ...
"""
from __future__ import annotations

import argparse
import dataclasses
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def _qam(m: int) -> np.ndarray:
    """Square m-QAM grid scaled to unit average power."""
    k = int(round(np.sqrt(m)))
    levels = np.arange(-(k - 1), k, 2)                       # 16-QAM: -3 -1 1 3
    points = (levels[:, None] + 1j * levels[None, :]).ravel()
    return points / np.sqrt(np.mean(np.abs(points) ** 2))


# Every constellation has unit average power, so rms_dbfs means the same thing for all of them.
# A payload is a list of indices into one of these arrays (no bits, no coding: not needed for RFF).
CONSTELLATIONS = {
    "bpsk": np.array([1, -1], dtype=complex),
    "qpsk": np.exp(1j * (np.pi / 4 + np.pi / 2 * np.arange(4))),
    "8psk": np.exp(1j * 2 * np.pi / 8 * np.arange(8)),
    "16qam": _qam(16),
    "64qam": _qam(64),
}


@dataclass(frozen=True)
class WaveformParams:
    """Everything that defines a burst except the payload seed."""
    sps: int = 4                  # samples per symbol
    rolloff: float = 0.35         # RRC excess bandwidth, 0 < rolloff <= 1; lower = higher PAPR
    filter_span: int = 12         # RRC filter length in symbols (even)
    zc_length: int = 63           # Zadoff-Chu length (odd)
    zc_root: int = 1              # must share no factor with zc_length
    preamble_reps: int = 4        # >= 2; the repetition is what makes CFO-tolerant detection work
    modulation: str = "qpsk"      # key of CONSTELLATIONS
    n_payload_symbols: int = 512
    rms_dbfs: float = -12.0       # average power of the active part; full scale |x| = 1.0
    guard_samples: int = 256      # zeros before and after the burst

    def __post_init__(self):
        if self.modulation not in CONSTELLATIONS:
            raise ValueError(f"modulation must be one of {sorted(CONSTELLATIONS)}")
        if not 0 < self.rolloff <= 1:
            raise ValueError("rolloff must be in (0, 1]")
        if self.filter_span % 2:
            raise ValueError("filter_span must be even")
        if self.zc_length % 2 == 0 or np.gcd(self.zc_root, self.zc_length) != 1:
            raise ValueError("zc_length must be odd and coprime with zc_root")
        if self.preamble_reps < 2:
            raise ValueError("preamble_reps must be >= 2")

    @property
    def n_preamble_symbols(self) -> int:
        return self.zc_length * self.preamble_reps

    @property
    def repeat_samples(self) -> int:
        """L: the preamble repeats every L samples."""
        return self.zc_length * self.sps


def zadoff_chu(length: int, root: int) -> np.ndarray:
    """Constant-amplitude sequence whose circular autocorrelation is zero at every nonzero lag."""
    n = np.arange(length)
    return np.exp(-1j * np.pi * root * n * (n + 1) / length)


def rrc_taps(sps: int, rolloff: float, span: int) -> np.ndarray:
    """Root-raised-cosine filter, unit energy, span * sps + 1 taps.

    Used twice: at Tx (pulse shaping) and at Rx (matched filter). Tx * Rx together form a raised
    cosine, which has zero inter-symbol interference at the symbol instants.
    """
    t = np.arange(-span * sps // 2, span * sps // 2 + 1) / sps      # time in symbol periods
    a = rolloff
    with np.errstate(divide="ignore", invalid="ignore"):
        h = (np.sin(np.pi * t * (1 - a)) + 4 * a * t * np.cos(np.pi * t * (1 + a))) / (
            np.pi * t * (1 - (4 * a * t) ** 2))
    h[t == 0] = 1 - a + 4 * a / np.pi                                 # the formula's 0/0 points
    edge = np.isclose(np.abs(t), 1 / (4 * a))
    h[edge] = a / np.sqrt(2) * ((1 + 2 / np.pi) * np.sin(np.pi / (4 * a))
                                + (1 - 2 / np.pi) * np.cos(np.pi / (4 * a)))
    return h / np.sqrt(np.sum(h ** 2))


def preamble_symbols(p: WaveformParams) -> np.ndarray:
    return np.tile(zadoff_chu(p.zc_length, p.zc_root), p.preamble_reps)


def payload_indices(p: WaveformParams, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(0, len(CONSTELLATIONS[p.modulation]), p.n_payload_symbols)


def pulse_shape(symbols: np.ndarray, p: WaveformParams) -> np.ndarray:
    """Insert sps-1 zeros between symbols, then filter. Output has filter_span*sps extra samples."""
    up = np.zeros(len(symbols) * p.sps, dtype=complex)
    up[:: p.sps] = symbols
    return np.convolve(up, rrc_taps(p.sps, p.rolloff, p.filter_span))


@dataclass
class Burst:
    params: WaveformParams
    payload_seed: int
    payload_indices: np.ndarray       # constellation index of each payload symbol
    samples: np.ndarray               # complex64, what gets transmitted (guards included)

    @property
    def first_symbol(self) -> int:
        """Sample index of the centre of symbol 0 (Tx filter delay = filter_span*sps/2)."""
        p = self.params
        return p.guard_samples + p.filter_span * p.sps // 2

    def regions(self) -> dict[str, tuple[int, int]]:
        """(start, count) in samples. These become SigMF annotations and burst boundaries."""
        p = self.params
        n_pre, n_pay = p.n_preamble_symbols * p.sps, p.n_payload_symbols * p.sps
        return {
            "burst": (p.guard_samples, len(self.samples) - 2 * p.guard_samples),
            "preamble": (self.first_symbol, n_pre),
            "payload": (self.first_symbol + n_pre, n_pay),
        }

    def stats(self) -> dict[str, float]:
        """Measured over preamble + payload (the RRC tails are left out)."""
        start = self.first_symbol
        stop = start + (self.params.n_preamble_symbols + self.params.n_payload_symbols) * self.params.sps
        power = np.abs(self.samples[start:stop].astype(complex)) ** 2
        return {
            "rms_dbfs": float(10 * np.log10(power.mean())),
            "peak_dbfs": float(10 * np.log10(power.max())),
            "papr_db": float(10 * np.log10(power.max() / power.mean())),
        }


def make_burst(p: WaveformParams, payload_seed: int = 0) -> Burst:
    idx = payload_indices(p, payload_seed)
    symbols = np.concatenate([preamble_symbols(p), CONSTELLATIONS[p.modulation][idx]])
    shaped = pulse_shape(symbols, p)
    # Unit-power symbols through a unit-energy filter at sps samples/symbol give mean power 1/sps.
    # Scale from that, NOT from this burst's measured peak, so every payload gets the same level.
    shaped *= 10 ** (p.rms_dbfs / 20) * np.sqrt(p.sps)
    peak = np.abs(shaped).max()
    if peak >= 1.0:
        raise ValueError(f"peak would be {20 * np.log10(peak):+.1f} dBFS and clip; lower rms_dbfs")
    guard = np.zeros(p.guard_samples)
    samples = np.concatenate([guard, shaped, guard]).astype(np.complex64)
    return Burst(p, payload_seed, idx, samples)


def make_train(p: WaveformParams, seeds, gap_samples: int):
    """Several bursts back to back with gap_samples extra zeros after each.

    Returns (samples, starts, bursts). starts[i] is the index of bursts[i].samples[0].
    """
    bursts = [make_burst(p, s) for s in seeds]
    gap = np.zeros(gap_samples, dtype=np.complex64)
    lengths = [len(b.samples) + gap_samples for b in bursts]
    starts = np.concatenate([[0], np.cumsum(lengths)[:-1]]).astype(int)
    samples = np.concatenate([part for b in bursts for part in (b.samples, gap)])
    return samples, starts, bursts


# ---- reference file (SigMF: a JSON .sigmf-meta beside a raw .sigmf-data) ----

SIGMF_VERSION = "1.2.0"


def save_reference(burst: Burst, base) -> None:
    """Write base.sigmf-data (cf32_le samples) and base.sigmf-meta (params + payload + regions)."""
    base = Path(base)
    base.parent.mkdir(parents=True, exist_ok=True)
    burst.samples.astype("<c8").tofile(f"{base}.sigmf-data")
    meta = {
        "global": {
            "core:datatype": "cf32_le",
            "core:version": SIGMF_VERSION,
            "core:recorder": "rffds.waveform",
            "core:description": "Known transmit reference burst for the RFF dataset (rate-agnostic).",
            "core:extensions": [{"name": "rff", "version": "0.1.0", "optional": True}],
            "rff:waveform_params": dataclasses.asdict(burst.params),
            "rff:payload_seed": burst.payload_seed,
            "rff:payload_indices": burst.payload_indices.tolist(),
            "rff:first_symbol": burst.first_symbol,
            "rff:stats": burst.stats(),
        },
        "captures": [{"core:sample_start": 0}],
        "annotations": [
            {"core:sample_start": start, "core:sample_count": count, "core:label": name}
            for name, (start, count) in burst.regions().items()
        ],
    }
    Path(f"{base}.sigmf-meta").write_text(json.dumps(meta, indent=2) + "\n")


def load_reference(base) -> Burst:
    """Read a reference back exactly as stored (it is not regenerated)."""
    g = json.loads(Path(f"{base}.sigmf-meta").read_text())["global"]
    samples = np.fromfile(f"{base}.sigmf-data", dtype="<c8")
    return Burst(WaveformParams(**g["rff:waveform_params"]), g["rff:payload_seed"],
                 np.array(g["rff:payload_indices"]), samples)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate one reference burst and save it as SigMF.")
    ap.add_argument("out", help="output path without extension, e.g. waveforms/qpsk_sps4")
    ap.add_argument("--seed", type=int, default=0, help="payload seed (default 0)")
    for f in dataclasses.fields(WaveformParams):          # one --option per parameter
        ap.add_argument("--" + f.name.replace("_", "-"), type=type(f.default), default=f.default)
    args = ap.parse_args(argv)
    p = WaveformParams(**{f.name: getattr(args, f.name) for f in dataclasses.fields(WaveformParams)})
    burst = make_burst(p, args.seed)
    save_reference(burst, args.out)
    s = burst.stats()
    print(f"{args.out}: {len(burst.samples)} samples, rms {s['rms_dbfs']:.1f} dBFS, "
          f"peak {s['peak_dbfs']:.1f} dBFS, PAPR {s['papr_db']:.1f} dB")


if __name__ == "__main__":
    main()
