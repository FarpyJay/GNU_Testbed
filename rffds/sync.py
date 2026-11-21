"""Find bursts in received IQ and line them up with the known waveform (first piece of QC).

Each burst is found in two steps:

1. Coarse (Schmidl-Cox). The preamble repeats every L = zc_length * sps samples, so across it
   x[n+L] * conj(x[n]) is nearly constant. Its normalized moving sum, the metric M (0..1), rises
   towards 1 on a preamble whatever the CFO is. Its phase is 2*pi*CFO*L, which gives the CFO.
2. Fine. Remove that CFO, then cross-correlate with the known pulse-shaped preamble. The peak
   gives the burst position to the sample.

Only WaveformParams is needed, not the payload, so random-payload bursts are found the same way.
Unambiguous CFO range: |CFO| < 1 / (2 L) cycles/sample, i.e. +/-49.6 kHz at 25 MS/s for
sps=4, zc_length=63. B210 clocks (~2 ppm each) give at most ~10 kHz at 2.45 GHz.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .waveform import WaveformParams, preamble_symbols, pulse_shape, rrc_taps


@dataclass
class Detection:
    start: int        # index in x of the burst's sample 0 (same indexing as Burst.samples)
    cfo: float        # cycles/sample (multiply by the sample rate for Hz)
    metric: float     # Schmidl-Cox metric at the coarse peak, 0..1 (about (SNR / (1 + SNR))**2)


def _moving_sum(v: np.ndarray, w: int) -> np.ndarray:
    """out[d] = v[d] + ... + v[d + w - 1]"""
    c = np.concatenate([[0], np.cumsum(v)])
    return c[w:] - c[:-w]


def repetition_metric(x: np.ndarray, p: WaveformParams):
    """Schmidl-Cox metric M[d] and correlation P[d] over a window of (reps - 1) * L samples."""
    L = p.repeat_samples
    w = (p.preamble_reps - 1) * L
    P = _moving_sum(x[L:] * np.conj(x[:-L]), w)
    e_early = _moving_sum(np.abs(x[:-L]) ** 2, w)
    e_late = _moving_sum(np.abs(x[L:]) ** 2, w)
    M = np.abs(P) ** 2 / np.maximum(e_early * e_late, 1e-30)     # <= 1 by Cauchy-Schwarz
    return M, P


def find_bursts(x: np.ndarray, p: WaveformParams, threshold: float = 0.5) -> list[Detection]:
    x = np.asarray(x, dtype=complex)
    L = p.repeat_samples
    template = pulse_shape(preamble_symbols(p), p)    # template[0] lines up with burst sample guard
    M, P = repetition_metric(x, p)
    above = np.flatnonzero(M > threshold)
    found, i = [], 0
    while i < len(above):
        d = above[i] + int(np.argmax(M[above[i]: above[i] + 2 * L]))     # coarse peak
        cfo = float(np.angle(P[d]) / (2 * np.pi * L))
        lo, hi = max(d - L, 0), min(d + L + len(template), len(x))
        if hi - lo < len(template):
            break                                                       # preamble cut off at the end
        seg = x[lo:hi] * np.exp(-2j * np.pi * cfo * np.arange(lo, hi))  # undo CFO
        k = lo + int(np.argmax(np.abs(np.correlate(seg, template, "valid"))))
        found.append(Detection(start=int(k - p.guard_samples), cfo=cfo, metric=float(M[d])))
        i = int(np.searchsorted(above, k + len(template)))              # skip past this preamble
    return found


def extract_symbols(x: np.ndarray, det: Detection, p: WaveformParams) -> np.ndarray:
    """Matched-filter one detected burst and sample it at the symbol centres.

    Returns all preamble + payload symbols, divided by the complex gain estimated on the known
    preamble, so they sit on the transmitted constellation (QC compares them to the reference).
    """
    taps = rrc_taps(p.sps, p.rolloff, p.filter_span)
    delay = p.filter_span * p.sps // 2                                   # per filter
    n_sym = p.n_preamble_symbols + p.n_payload_symbols
    lo = det.start + p.guard_samples
    hi = lo + n_sym * p.sps + 2 * delay
    seg = np.asarray(x[lo:hi], dtype=complex) * np.exp(-2j * np.pi * det.cfo * np.arange(lo, hi))
    r = np.convolve(seg, taps)[2 * delay:: p.sps][:n_sym]               # Tx + Rx filter delay
    pre = preamble_symbols(p)
    gain = np.vdot(pre, r[: len(pre)]) / np.vdot(pre, pre)              # least-squares fit
    return r / gain
