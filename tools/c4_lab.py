"""C4 lab checks, one subcommand per lab step. Every command also runs with --fake (no hardware).

    python -m tools.c4_lab probe       SERIAL               # step 6: settings read back, both channels stream
    python -m tools.c4_lab gains       SERIAL               # step 7: RX gain sweep, noise floor
    python -m tools.c4_lab corrections SERIAL               # step 9: DC/IQ tracking on/off; settings tree
    python -m tools.c4_lab disk        SERIAL --seconds 30  # step 10: stream to disk, count overflows
    python -m tools.c4_lab loopback    SERIAL --atten 30    # step 12: timed TX bursts found where scheduled
    python -m tools.c4_lab txpower     SERIAL --atten 30    # step 13: received level vs TX gain
    python -m tools.c4_lab agc         SERIAL --atten 30    # step 14: does anything report the AGC's gain?
    python -m tools.c4_lab multi SERIAL SERIAL ... --two    # step 16: several units streaming to disk at once

TX commands (loopback, txpower, agc) need this cabling, and nothing else connected:
    RF0 "TX1 RX1" (channel 0, TX/RX) -> attenuator (--atten dB) -> RF1 "RX2" (channel 1, RX2)
TX gain is capped by rffds.radio.tx_gain_cap from --atten; the cap is printed before anything is sent.
Step 8 (sensors) is printed by probe.
"""
import argparse
import json
import multiprocessing as mp
import os
import queue
import re
import shutil
import tempfile
import time

import numpy as np

from rffds import fake_uhd, radio, sync, waveform as wf
from rffds.radio import Radio, RadioConfig


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-20))


def level_dbfs(x):
    return db(np.mean(np.abs(x) ** 2))


def open_radio(args, **cfg):
    backend = fake_uhd.backend() if args.fake else None
    return Radio(RadioConfig(serial=args.serial, rate=args.rate, **cfg), backend)


def loopback_cfg(args, **extra):
    # RX gain only scales the digital level; the power reaching the RX port is set by TX gain alone.
    return dict(rx_channels=(1,), tx_channels=(0,), link_type="conducted", attenuation_db=args.atten,
                rx_gain=args.rx_gain, **extra)


NETWORK_FS = ("nfs", "nfs4", "cifs", "smb3", "smbfs", "afs", "9p", "ceph", "glusterfs", "lustre", "gpfs", "beegfs")
RAM_FS = ("tmpfs", "ramfs")


def where(path, mounts="/proc/mounts"):
    """(filesystem type, warning or None) for the folder captures will be written to. Linux only."""
    path = os.path.realpath(path or tempfile.gettempdir())
    try:
        with open(mounts) as f:
            entries = [line.split()[1:3] for line in f]
    except OSError:
        return "unknown", None                       # not Linux (the Mac has no /proc/mounts)
    unescape = lambda m: re.sub(r"\\([0-7]{3})", lambda o: chr(int(o.group(1), 8)), m)
    best, fstype = "", "unknown"
    for mnt, typ in entries:
        mnt = unescape(mnt)
        if (path == mnt or path.startswith(mnt.rstrip("/") + "/")) and len(mnt) > len(best):
            best, fstype = mnt, typ
    if fstype in NETWORK_FS or fstype.startswith("fuse"):
        return fstype, f"{path} is on a NETWORK share ({fstype}), not this machine's drive"
    if fstype in RAM_FS:
        return fstype, f"{path} is in RAM ({fstype}); large captures will fill the memory"
    return fstype, None


def report_where(path):
    fstype, warning = where(path)
    free = shutil.disk_usage(path or tempfile.gettempdir()).free / 1e9
    print(f"writing to {path or tempfile.gettempdir()} ({fstype}, {free:.0f} GB free)")
    if warning:
        print(f"  WARNING: {warning}. Use --dir on a local drive for disk speed results.")


def tree_values(usrp, pattern):
    """Search UHD's settings tree for paths matching pattern; return {path: value}."""
    if not hasattr(usrp, "get_tree"):
        return {"(fake radio)": "no settings tree"}
    tree, found = usrp.get_tree(), {}

    def walk(path, depth):
        for name in tree.list(path or "/"):
            p = f"{path}/{name}"
            if re.search(pattern, p):
                for getter in ("access_bool", "access_double", "access_int", "access_str"):
                    try:
                        found[p] = getattr(tree, getter)(p).get()
                        break
                    except Exception:            # wrong type for this path, try the next
                        pass
            if depth < 10:
                walk(p, depth + 1)

    walk("", 0)
    return found


# ---- receive-only steps ----

def probe(args):
    with open_radio(args, rx_channels=(0, 1)) as r:
        snap = r.snapshot()
        print(f"unit {snap['unit_id']}  serial {snap['serial']}  UHD {snap['uhd_version']}  "
              f"master clock {snap['master_clock_rate_hz'] / 1e6:g} MHz  clock {snap['clock_source']}  "
              f"ref_locked {snap['ref_locked']}")
        for ch, s in snap["rx"].items():
            print(f"  rx{ch}: rate {s['rate_hz']:.6f} (asked {args.rate:.6f})  freq {s['freq_hz']:.1f}  "
                  f"gain {s['gain_readback_db']}  ant {s['antenna']}  bw {s['bandwidth_hz'] / 1e6:.2f} MHz  "
                  f"temp {s['temp_c']} C  rssi {s['rssi_db']}  lo_locked {s['lo_locked']}")
        cap = r.capture(int(args.rate * 0.2))
        print(f"  0.2 s capture: ok={cap.ok} overflows={cap.overflows} errors={cap.errors} "
              f"start {cap.start_time_s}")
        for i, ch in enumerate(cap.channels):
            x = cap.complex(i)
            print(f"    ch{ch}: level {level_dbfs(x):.1f} dBFS, peak |int16| {np.abs(cap.iq[i]).max()}, "
                  f"DC {db(abs(x.mean()) ** 2):.1f} dBFS")


def gains(args):
    with open_radio(args) as r:
        print("gain_set  gain_readback  noise_dBFS")
        for g in range(0, 77, 4):
            r.update(rx_gain=float(g))
            cap = r.capture(int(args.rate * 0.05))
            print(f"{g:8d}  {cap.snapshot['rx']['0']['gain_readback_db']:13}  {level_dbfs(cap.complex()):10.1f}"
                  f"{'' if cap.ok else '  NOT OK ' + str(cap.errors)}")


def corrections(args):
    with open_radio(args) as r:
        print("dc_track  iq_track  level_dBFS  DC_dBFS")
        for dc in (True, False):
            for iq in (True, False):
                r.update(rx_dc_offset_tracking=dc, rx_iq_balance_tracking=iq)
                x = r.capture(int(args.rate * 0.1)).complex()
                print(f"{dc!s:8}  {iq!s:8}  {level_dbfs(x):10.1f}  {db(abs(x.mean()) ** 2):7.1f}")
        r.update(rx_dc_offset_tracking=True, rx_iq_balance_tracking=True)
        print("settings tree entries mentioning dc_offset / iq_balance / agc:")
        for path, value in tree_values(r.usrp, r"dc_offset|iq_balance|agc").items():
            print(f"  {path} = {value}")


def disk(args):
    n = int(args.rate * args.seconds)
    report_where(args.dir)
    fd, path = tempfile.mkstemp(suffix=".ci16", dir=args.dir)
    with open_radio(args, rx_channels=(0, 1) if args.two else (0,)) as r, os.fdopen(fd, "wb") as f:
        t0 = time.monotonic()
        cap = r.capture(n, sink=lambda chunk: f.write(chunk.tobytes()))
        dt = time.monotonic() - t0
    size = os.path.getsize(path)
    print(f"{args.seconds} s, {len(cap.channels)} ch @ {args.rate / 1e6:g} MS/s -> {size / 1e6:.0f} MB "
          f"in {dt:.1f} s ({size / 1e6 / dt:.0f} MB/s). ok={cap.ok} overflows={cap.overflows} gaps={cap.gaps[:10]}")
    os.remove(path)


# ---- transmit steps (loopback cabling, see top of file) ----

def send_and_capture(r, samples):
    """One burst inside one capture; return (capture, report, sample offset of the burst)."""
    cap, report, offset = r.transmit_and_capture(samples)
    if offset is None or not 0 <= offset < cap.n_samples:
        print(f"  TIMING: burst at sample {offset} is outside the {cap.n_samples}-sample capture "
              f"(RX errors {cap.errors}, TX events {report.events})")
    return cap, report, offset


def loopback(args):
    p = wf.WaveformParams()
    train, starts, bursts = wf.make_train(p, seeds=[11, 12, 13], gap_samples=2000)
    with open_radio(args, **loopback_cfg(args, tx_gain=args.tx_gain)) as r:
        print(f"TX gain {args.tx_gain} dB (cap {radio.tx_gain_cap(r.config)} dB with {args.atten} dB attenuation)")
        cap, rep, offset = send_and_capture(r, train)
    print(f"TX report: ok={rep.ok} events={rep.events}   RX: ok={cap.ok} overflows={cap.overflows} errors={cap.errors}")
    if args.save:
        os.makedirs("data/c4", exist_ok=True)
        path = f"data/c4/loopback_{args.serial}_{time.strftime('%Y%m%d_%H%M%S')}.npz"
        np.savez(path, iq=cap.iq, rate=cap.rate, offset=offset, starts=starts, seeds=[11, 12, 13],
                 tx_gain=args.tx_gain, rx_gain=args.rx_gain, atten=args.atten, snapshot=json.dumps(cap.snapshot))
        print(f"saved {path}")
    x = cap.complex(0)
    print(f"received peak {db(np.abs(x).max() ** 2):.1f} dBFS (keep below about -6)")
    found = sync.find_bursts(x, p)
    print(f"expected starts {(starts + offset).tolist()}\nfound starts    {[d.start for d in found]}")
    const = wf.CONSTELLATIONS[p.modulation]
    for det, b in zip(found, bursts):
        rx = sync.extract_symbols(x, det, p)[p.n_preamble_symbols:]
        evm = np.sqrt(np.mean(np.abs(rx - const[b.payload_indices]) ** 2))
        errors = int(np.sum(np.argmin(np.abs(rx[:, None] - const[None, :]), axis=1) != b.payload_indices))
        print(f"  seed {b.payload_seed}: CFO {det.cfo * cap.rate:+.1f} Hz, EVM {100 * evm:.1f}%, "
              f"symbol errors {errors}/{len(rx)}")


def burst_level(cap, p, burst, offset):
    """(signal_dBFS, noise_dBFS, detected) over the burst's payload, noise power removed.

    The payload is located by detection when it works, otherwise by its scheduled position, so
    weak bursts are still measured. Noise comes from the quiet stretch before the burst.
    """
    if offset is None or offset < 2000:
        return None, None, False
    x = cap.complex(0)
    found = sync.find_bursts(x, p, threshold=0.3)
    k = found[0].start if found else offset
    start, count = burst.regions()["payload"]
    noise = np.mean(np.abs(x[:offset - 1000]) ** 2)
    total = np.mean(np.abs(x[k + start:k + start + count]) ** 2)
    return (db(total - noise) if total > noise else None), db(noise), bool(found)


def txpower(args):
    p = wf.WaveformParams()
    burst = wf.make_burst(p, 0)
    with open_radio(args, **loopback_cfg(args)) as r:
        cap_db = radio.tx_gain_cap(r.config)
        print(f"cap {cap_db} dB, RX gain {args.rx_gain} dB.\n"
              f"tx_gain  signal_dBFS  noise_dBFS  snr_dB  detected")
        rows = []
        for g in np.arange(0, cap_db + 0.01, 5.0):
            r.update(tx_gain=float(g))
            cap, rep, offset = send_and_capture(r, burst.samples)
            sig, noise, detected = burst_level(cap, p, burst, offset)
            snr = None if sig is None else sig - noise
            print(f"{g:7.2f}  {'-' if sig is None else f'{sig:11.1f}'}  {noise:10.1f}  "
                  f"{'-' if snr is None else f'{snr:6.1f}'}  {detected!s:8}{'' if rep.ok else '  TX ' + str(rep.events)}")
            if snr is not None and snr >= 10:            # below this, noise error dominates
                rows.append((g, sig))
    if len(rows) >= 3:
        slope = np.polyfit(*np.array(rows).T, 1)[0]
        print(f"slope {slope:.2f} dB per dB of TX gain over {len(rows)} points with SNR >= 10 dB "
              f"(the safety cap assumes 1.0)")


def agc(args):
    p = wf.WaveformParams()
    burst = wf.make_burst(p, 0)
    long_burst = np.tile(burst.samples, 20)                  # ~70k samples so the AGC can settle
    with open_radio(args, **loopback_cfg(args, rx_agc=True)) as r:
        cap_db = radio.tx_gain_cap(r.config)
        print("tx_gain  gain_readback  rssi  rx_level_dBFS  tree(agc|gain)")
        for g in np.arange(0, cap_db + 0.01, 10.0):
            r.update(tx_gain=float(g))
            cap, _, _ = send_and_capture(r, long_burst)
            s = cap.snapshot["rx"]["1"]
            tree = tree_values(r.usrp, r"rx_frontends/B/gain|agc")
            print(f"{g:7.2f}  {s['gain_readback_db']:13}  {s['rssi_db']}  {level_dbfs(cap.complex(0)):13.1f}  {tree}")
    print("If gain_readback never moves while rx_level stays roughly flat, the readback is the commanded value "
          "and the AGC state must be estimated (brief section 5.2).")


# ---- several units at once ----

def _stream_one(args, serial, open_lock, barrier, results):
    """Runs in its own process: open one unit, wait for the others, stream to disk, report."""
    args.serial = serial
    n = int(args.rate * args.seconds)
    fd, path = tempfile.mkstemp(suffix=f"_{serial}.ci16", dir=args.dir)
    try:
        # One open at a time: UHD's B200 device search briefly claims EVERY B2xx on the bus, so two
        # processes opening at once can grab each other's unit (libusb_claim_interface fails).
        with open_lock:
            r = open_radio(args, rx_channels=(0, 1) if args.two else (0,))
        with r, os.fdopen(fd, "wb") as f:
            barrier.wait(timeout=120)                # every unit is open; start together
            t0 = time.monotonic()
            write = (lambda chunk: None) if args.discard else (lambda chunk: f.write(chunk.tobytes()))
            cap = r.capture(n, start_in=0.5, sink=write)
            dt = time.monotonic() - t0
        results.put(dict(serial=serial, ok=cap.ok, overflows=cap.overflows, errors=cap.errors,
                         gaps_s=[round(g / args.rate, 1) for g in cap.gaps[:8]],
                         mb=n * len(cap.channels) * 4 / 1e6, seconds=dt))
    except BaseException as e:                       # noqa: BLE001 - reported by the parent
        results.put(dict(serial=serial, error=repr(e)))
        barrier.abort()
    finally:
        if os.path.exists(path):
            os.remove(path)


def multi(args):
    """One process per unit, so the units never share a Python interpreter (or its GIL)."""
    if not args.discard:
        report_where(args.dir)
    ctx = mp.get_context("spawn")
    open_lock, barrier, results = ctx.Lock(), ctx.Barrier(len(args.serials)), ctx.Queue()
    procs = [ctx.Process(target=_stream_one, args=(args, s, open_lock, barrier, results)) for s in args.serials]
    for proc in procs:
        proc.start()
    # No fixed timeout: a slow disk can take far longer than --seconds. Wait while any unit is running.
    rows = {}
    while len(rows) < len(procs):
        try:
            r = results.get(timeout=5)
            rows[r["serial"]] = r
        except queue.Empty:
            if not any(proc.is_alive() for proc in procs) and results.empty():
                break                                    # a unit died without reporting
    for proc in procs:
        proc.join()
    ch = 2 if args.two else 1
    print(f"{len(procs)} units x {ch} ch @ {args.rate / 1e6:g} MS/s for {args.seconds:g} s, "
          f"{'discarding' if args.discard else 'writing to disk'}")
    for s in sorted(args.serials):
        r = rows.get(s)
        if r is None:
            print(f"  {s}: FAILED, its process exited without a report")
        elif "error" in r:
            print(f"  {s}: FAILED {r['error']}")
        else:
            # A capture stops after n samples ARRIVE; samples lost in overflows don't count, so a run that
            # loses data takes longer than --seconds. The extra time is roughly how much was lost.
            print(f"  {s} ({radio.unit_id(s)}): ok={r['ok']} overflows={r['overflows']} errors={r['errors']}\n"
                  f"      {r['mb']:.0f} MB in {r['seconds']:.1f} s = {r['mb'] / r['seconds']:.0f} MB/s "
                  f"(needed {r['mb'] / args.seconds:.0f}), about {max(r['seconds'] - args.seconds - 0.6, 0):.0f} s "
                  f"of data lost; overflows at {r['gaps_s']} s into the data")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["probe", "gains", "corrections", "disk", "loopback", "txpower", "agc", "multi"])
    ap.add_argument("serials", nargs="+", metavar="serial", help="unit serial (several for multi)")
    ap.add_argument("--rate", type=float, default=5e6, help="samples/s (default 5e6, safe over the USB splitter)")
    ap.add_argument("--atten", type=float, help="inline attenuation in dB (required for TX steps)")
    ap.add_argument("--tx-gain", type=float, default=45.0, help="loopback TX gain (default 45)")
    ap.add_argument("--rx-gain", type=float, default=50.0, help="RX gain for loopback and txpower (default 50)")
    ap.add_argument("--seconds", type=float, default=30.0, help="disk, multi: capture length")
    ap.add_argument("--two", action="store_true", help="disk, multi: both channels")
    ap.add_argument("--dir", default=None, help="disk, multi: where to write the temporary files")
    ap.add_argument("--fake", action="store_true", help="use the fake radio (no hardware)")
    ap.add_argument("--save", action="store_true", help="loopback: keep the capture in data/c4/ (gitignored)")
    ap.add_argument("--discard", action="store_true", help="multi: drop samples instead of writing (USB only)")
    args = ap.parse_args()
    if args.step != "multi" and len(args.serials) != 1:
        ap.error(f"{args.step} takes one serial")
    args.serial = args.serials[0]
    if args.step in ("loopback", "txpower", "agc") and args.atten is None:
        ap.error("TX steps need --atten (the attenuation actually in the cable)")
    globals()[args.step](args)


if __name__ == "__main__":
    main()
