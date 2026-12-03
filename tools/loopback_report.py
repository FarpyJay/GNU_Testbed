"""Break a saved loopback capture's EVM into its causes (follow-up to `c4_lab loopback --save`).

    python -m tools.loopback_report data/c4/loopback_*.npz

For each burst, starting from the EVM the lab tool reports:
  1. timing: re-sample at the best sub-sample delay (the lab tool only picks whole samples);
  2. fit what a radio adds by itself, by least squares on the known symbols:
         received = g*s + h*conj(s) + c
     g = gain/phase, h = IQ image (gain/phase imbalance), c = DC (LO leakage);
  3. what remains is noise, phase noise and nonlinearity.
Image and DC are reported relative to the signal. In a loopback they mix the unit's TX and RX;
captures across units (C5 rotation) separate the two.
"""
import json
import sys

import numpy as np

from rffds import sync, waveform as wf


def db(v):
    return 10 * np.log10(v)


def delay(v, frac):
    """Delay v by frac samples (FFT phase ramp; fine for a segment with quiet edges)."""
    f = np.fft.fftfreq(len(v))
    return np.fft.ifft(np.fft.fft(v) * np.exp(2j * np.pi * f * frac))


def evm_pct(err, ref):
    return 100 * np.sqrt(np.mean(np.abs(err) ** 2) / np.mean(np.abs(ref) ** 2))


def analyse_burst(x, det, burst, p, pad=500):
    const = wf.CONSTELLATIONS[p.modulation]
    ref = np.concatenate([wf.preamble_symbols(p), const[burst.payload_indices]])
    seg = x[det.start - pad: det.start + len(burst.samples) + pad]
    at_pad = sync.Detection(pad, det.cfo, det.metric)
    pay = slice(p.n_preamble_symbols, None)

    def symbols(frac):
        return sync.extract_symbols(delay(seg, frac), at_pad, p)

    evm_tool = evm_pct(symbols(0.0)[pay] - ref[pay], ref[pay])
    fracs = np.arange(-1.0, 1.0001, 0.05)
    evms = [evm_pct(symbols(f)[pay] - ref[pay], ref[pay]) for f in fracs]
    frac = float(fracs[int(np.argmin(evms))])
    s = symbols(frac)

    cols = np.column_stack([ref, np.conj(ref), np.ones_like(ref)])

    def fit(use):
        c, *_ = np.linalg.lstsq(cols[:, use], s, rcond=None)
        model = cols[:, use] @ c
        return evm_pct((s - model)[pay], model[pay]), c

    e_gain, _ = fit([0])
    e_dc, _ = fit([0, 2])
    e_img, _ = fit([0, 1])
    e_both, (g, h, c) = fit([0, 1, 2])
    return dict(evm_tool=evm_tool, frac=frac, evm_timed=e_gain, evm_dc=e_dc, evm_image=e_img, evm_both=e_both,
                image_db=db(abs(h / g) ** 2), dc_db=db(abs(c / g) ** 2))


def report(path):
    d = np.load(path)
    snap = json.loads(str(d["snapshot"]))
    rate = float(d["rate"])
    x = d["iq"].astype(np.float32).view(np.complex64)[0].astype(complex) / 32768
    p = wf.WaveformParams()
    bursts = [wf.make_burst(p, int(s)) for s in d["seeds"]]
    found = sync.find_bursts(x, p)
    noise = x[1000: int(d["offset"]) - 1000]
    pn = np.mean(np.abs(noise) ** 2)
    print(f"{path}\n  unit {snap['unit_id']}  TX {float(d['tx_gain']):g} dB  RX {float(d['rx_gain']):g} dB  "
          f"atten {float(d['atten']):g} dB  noise {db(pn):.1f} dBFS, DC with TX idle {db(abs(noise.mean()) ** 2):.1f} dBFS")
    print(f"  latency (found - scheduled): {[f.start - int(d['offset']) - int(s) for f, s in zip(found, d['starts'])]} samples")
    print("  seed  CFO_Hz  SNR_dB  EVM%: tool  timed(+frac)  +DC  +image  +both   image_dB  DC_dB")
    rows = []
    for det, b in zip(found, bursts):
        r = analyse_burst(x, det, b, p)
        snr = db((np.mean(np.abs(x[det.start + 256: det.start + 3104]) ** 2) - pn) / pn)
        rows.append(r)
        print(f"  {b.payload_seed:4d}  {det.cfo * rate:+6.1f}  {snr:6.1f}  {r['evm_tool']:9.1f}  "
              f"{r['evm_timed']:5.1f} ({r['frac']:+.2f})  {r['evm_dc']:4.1f}  {r['evm_image']:6.1f}  "
              f"{r['evm_both']:5.1f}   {r['image_db']:8.1f}  {r['dc_db']:5.1f}")
    return rows


if __name__ == "__main__":
    for f in sys.argv[1:]:
        report(f)
