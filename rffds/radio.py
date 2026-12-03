"""Device control layer (Track C, milestone C4): one USRP B210 / NI USRP-2901.

A `Radio` opens one unit by serial, applies a `RadioConfig`, reads back what the hardware actually
set, captures raw IQ, transmits timed bursts, and reports its full state for the metadata (C6).

GNU Radio mapping: a Radio is one USRP Source plus one USRP Sink on the same device. RadioConfig's
fields are those blocks' parameter boxes; `capture` and `transmit` do by hand what the flowgraph
scheduler does for you there, which is how we get exact start times and a count of every problem.

Every UHD call goes through `self.uhd` (the "backend"). Normally that is the real UHD library;
the tests pass `rffds.fake_uhd.backend()` instead, so this whole module runs without a radio.

Safety (brief section 8): TX gain is capped in software from the logged attenuation (`tx_gain_cap`).
Transmitting conducted without logged attenuation, or over the air on a band nobody approved, is
refused before the radio is touched.
"""
from __future__ import annotations

import dataclasses
import datetime
import math
import socket
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import numpy as np

# ---- Limits (front-panel ratings, hardware/units.yaml) and safety policy ----
TX_OUTPUT_MAX_DBM = 20.0       # TX output at maximum gain
RX_INPUT_MAX_DBM = -15.0       # never exceed at an RX port
TX_GAIN_MAX_DB = 89.75
RX_GAIN_MAX_DB = 76.0
SAFETY_MARGIN_DB = 30.0        # the RX must see at most RX_INPUT_MAX_DBM - this
# Over-the-air TX bands Patrick has confirmed, as (low_hz, high_hz). Empty = no OTA transmission.
APPROVED_OTA_BANDS_HZ: tuple[tuple[float, float], ...] = ()
OTA_TX_GAIN_CAP_DB = 0.0       # set when an OTA power level is decided

# C1 fix for random overflows: deep host receive buffers (brief section 8).
BUFFER_ARGS = "num_recv_frames=1024,recv_frame_size=16360"
UNITS_FILE = Path(__file__).resolve().parent.parent / "hardware" / "units.yaml"


def real_backend() -> SimpleNamespace:
    """The real UHD library, packaged the way Radio expects (same shape as rffds.fake_uhd)."""
    import uhd
    return SimpleNamespace(MultiUSRP=uhd.usrp.MultiUSRP, StreamArgs=uhd.usrp.StreamArgs,
                           types=uhd.types, version=uhd.get_version_string())


@dataclass(frozen=True)
class RadioConfig:
    """Every setting of one unit. Frozen: change settings with Radio.update(), which re-checks safety."""
    serial: str
    rate: float = 25e6                     # samples/s, shared by every RX and TX channel
    rx_channels: tuple[int, ...] = (0,)    # () = no receiving
    tx_channels: tuple[int, ...] = ()      # () = no transmitting
    rx_freq: float = 2.45e9
    tx_freq: float = 2.45e9
    lo_offset: float = 0.0                 # Hz the LO sits off centre; the FPGA shifts back (DC spike, section 8)
    rx_gain: float = 30.0                  # dB, 0-76; not used while rx_agc is on
    rx_agc: bool = False
    tx_gain: float = 0.0                   # dB, 0-89.75; must be <= tx_gain_cap(config)
    rx_antenna: str = "RX2"                # "RX2" or "TX/RX"
    tx_antenna: str = "TX/RX"              # the only TX port
    rx_dc_offset_tracking: bool = True     # on-chip corrections stay on (brief section 5.1)
    rx_iq_balance_tracking: bool = True
    clock_source: str = "internal"         # "internal" or "external" (10 MHz on REF IN)
    master_clock_rate: float | None = None  # None = let UHD choose
    link_type: str = "conducted"           # "conducted" or "over_the_air"
    attenuation_db: float | None = None    # total inline attenuation, conducted links

    def __post_init__(self):
        for chans in (self.rx_channels, self.tx_channels):
            if not set(chans) <= {0, 1} or len(set(chans)) != len(chans):
                raise ValueError("channels must be distinct values from {0, 1}")
        if not 0 < self.rate <= (61.44e6 if max(len(self.rx_channels), len(self.tx_channels)) < 2 else 30.72e6):
            raise ValueError("rate must be > 0 and <= 61.44 MS/s (one channel) or 30.72 MS/s (two)")
        if not 0 <= self.rx_gain <= RX_GAIN_MAX_DB or not 0 <= self.tx_gain <= TX_GAIN_MAX_DB:
            raise ValueError("rx_gain must be in 0-76 dB and tx_gain in 0-89.75 dB")
        if self.rx_antenna not in ("RX2", "TX/RX") or self.tx_antenna != "TX/RX":
            raise ValueError("rx_antenna is 'RX2' or 'TX/RX'; tx_antenna is 'TX/RX'")
        if self.clock_source not in ("internal", "external"):
            raise ValueError("clock_source is 'internal' or 'external'")
        if self.link_type not in ("conducted", "over_the_air"):
            raise ValueError("link_type is 'conducted' or 'over_the_air'")


def tx_gain_cap(cfg: RadioConfig) -> float:
    """Highest TX gain this config may use. Raises ValueError if it may not transmit at all.

    Conducted model, until lab step 13 measures the real curve: output falls 1 dB per dB of gain
    below the maximum (TX_OUTPUT_MAX_DBM at TX_GAIN_MAX_DB). The cap keeps the RX input at least
    SAFETY_MARGIN_DB under its rating. With 30 dB of attenuation that is 54.75 dB.
    """
    if cfg.link_type == "conducted":
        if not cfg.attenuation_db or cfg.attenuation_db <= 0:
            raise ValueError("conducted TX needs attenuation_db logged (brief section 8)")
        allowed_tx_dbm = RX_INPUT_MAX_DBM - SAFETY_MARGIN_DB + cfg.attenuation_db
        cap = TX_GAIN_MAX_DB - (TX_OUTPUT_MAX_DBM - allowed_tx_dbm)
    else:
        half_bw = cfg.rate / 2
        if not any(lo <= cfg.tx_freq - half_bw and cfg.tx_freq + half_bw <= hi
                   for lo, hi in APPROVED_OTA_BANDS_HZ):
            raise ValueError(f"over-the-air TX at {cfg.tx_freq / 1e6:.3f} MHz is not in an approved band")
        cap = OTA_TX_GAIN_CAP_DB
    cap = math.floor(min(cap, TX_GAIN_MAX_DB) * 4) / 4      # TX gain moves in 0.25 dB steps
    if cap < 0:
        raise ValueError("no TX gain is safe with this attenuation")
    return cap


def check_tx_safety(cfg: RadioConfig) -> None:
    if cfg.tx_channels and cfg.tx_gain > tx_gain_cap(cfg):
        raise ValueError(f"tx_gain {cfg.tx_gain} dB exceeds the cap of {tx_gain_cap(cfg)} dB")


def unit_id(serial: str) -> str | None:
    """Stable unit id (U1-U4) for a serial, from hardware/units.yaml."""
    try:
        import yaml
        units = yaml.safe_load(UNITS_FILE.read_text())["units"]
    except (ImportError, OSError, KeyError, TypeError):
        return None
    return next((u["unit_id"] for u in units if str(u["serial"]) == serial), None)


@dataclass
class Capture:
    """Raw samples exactly as the radio sent them, plus what happened while receiving."""
    iq: np.ndarray                 # int16, shape (n_channels, 2 * n_samples): I, Q, I, Q... (SigMF ci16_le)
    channels: tuple[int, ...]
    rate: float
    start_time_s: float | None     # radio time of the first sample
    overflows: int                 # each one lost samples: the capture has a gap
    gaps: list[int]                # sample index where each overflow happened
    errors: list[str]              # anything else (late start, timeout...)
    snapshot: dict                 # Radio.snapshot() taken right after the capture

    @property
    def n_samples(self) -> int:
        return self.iq.shape[1] // 2

    @property
    def ok(self) -> bool:
        return self.overflows == 0 and not self.errors

    def complex(self, index: int = 0) -> np.ndarray:
        """One channel as complex64 for analysis (full scale = 1.0). The int16 iq is what gets stored."""
        ch = self.iq[index].astype(np.float32) / 32768.0
        return (ch[0::2] + 1j * ch[1::2]).astype(np.complex64)


@dataclass
class TxReport:
    n_samples: int                 # samples per channel in the burst
    n_sent: int                    # samples per channel handed to UHD
    start_time_s: float            # radio time the burst was scheduled for
    events: dict[str, int]         # async event name -> count, e.g. {"burst_ack": 1}

    BAD_EVENTS = ("underflow", "underflow_in_packet", "seq_error", "seq_error_in_packet", "time_error")

    @property
    def ok(self) -> bool:
        return (self.n_sent == self.n_samples and self.events.get("burst_ack", 0) >= 1
                and not any(self.events.get(e) for e in self.BAD_EVENTS))


class TxJob:
    """A burst being sent on a background thread, so the main thread can capture at the same time."""

    def __init__(self):
        self.queued = threading.Event()   # set once every sample is handed to UHD
        self.report: TxReport | None = None
        self.error: BaseException | None = None
        self.thread: threading.Thread | None = None

    def wait_queued(self, timeout: float = 5.0) -> None:
        if not self.queued.wait(timeout):
            raise TimeoutError("TX samples were not queued in time")

    def wait(self, timeout: float = 10.0) -> TxReport:
        self.thread.join(timeout)
        if self.error:
            raise self.error
        if self.report is None:
            raise TimeoutError("TX did not finish in time")
        return self.report


class Radio:
    """One unit. Use as `with Radio(config) as r:` so it is always closed."""

    def __init__(self, config: RadioConfig, backend: SimpleNamespace | None = None):
        check_tx_safety(config)                      # refuse before touching hardware
        self.uhd = backend or real_backend()
        self.config = config
        self.unit_id = unit_id(config.serial)
        self.tune_events: list[dict] = []            # every retune; TX retunes re-run TX quad cal
        self.usrp = self.uhd.MultiUSRP(f"serial={config.serial},{BUFFER_ARGS}")
        self.usrp.set_time_now(self.uhd.types.TimeSpec(0.0))     # radio time = seconds since open
        self._rx = self._tx = None
        self._apply(config, changed=None)
        # Creating a streamer takes ~0.1 s on a B210. Do it once, here, so it never lands between
        # choosing a start time and streaming (lab 2026-12-02: RX started 138 ms after its burst).
        if config.rx_channels:
            self._rx_streamer()
        if config.tx_channels:
            self._tx_streamer()

    # ---- settings ----

    def update(self, **changes) -> None:
        """Change settings in place, e.g. r.update(tx_gain=20) or r.update(rx_agc=True)."""
        if {"serial", "rx_channels", "tx_channels"} & changes.keys():
            raise ValueError("serial and channels are fixed for a Radio; open a new one")
        new = dataclasses.replace(self.config, **changes)
        check_tx_safety(new)
        self._apply(new, changed=set(changes))
        self.config = new

    def _apply(self, cfg: RadioConfig, changed: set | None) -> None:
        u, t = self.usrp, self.uhd.types

        def touched(*names):                        # changed=None means "apply everything"
            return changed is None or bool(changed & set(names))

        if touched("master_clock_rate") and cfg.master_clock_rate:
            u.set_master_clock_rate(cfg.master_clock_rate)
        if touched("clock_source"):
            u.set_clock_source(cfg.clock_source)
        for ch in cfg.rx_channels:
            if touched("rate"):
                u.set_rx_rate(cfg.rate, ch)
            if touched("rx_freq", "lo_offset"):
                self._log_tune("rx", ch, cfg.rx_freq, u.set_rx_freq(t.TuneRequest(cfg.rx_freq, cfg.lo_offset), ch))
            if touched("rx_agc", "rx_gain"):
                u.set_rx_agc(cfg.rx_agc, ch)
                if not cfg.rx_agc:
                    u.set_rx_gain(cfg.rx_gain, ch)
            if touched("rx_antenna"):
                u.set_rx_antenna(cfg.rx_antenna, ch)
            if touched("rx_dc_offset_tracking"):
                u.set_rx_dc_offset(cfg.rx_dc_offset_tracking, ch)
            if touched("rx_iq_balance_tracking"):
                u.set_rx_iq_balance(cfg.rx_iq_balance_tracking, ch)
        for ch in cfg.tx_channels:
            if touched("rate"):
                u.set_tx_rate(cfg.rate, ch)
            if touched("tx_freq", "lo_offset"):
                self._log_tune("tx", ch, cfg.tx_freq, u.set_tx_freq(t.TuneRequest(cfg.tx_freq, cfg.lo_offset), ch))
            if touched("tx_gain"):
                u.set_tx_gain(cfg.tx_gain, ch)
            if touched("tx_antenna"):
                u.set_tx_antenna(cfg.tx_antenna, ch)

    def _log_tune(self, direction: str, ch: int, target: float, result) -> None:
        self.tune_events.append({
            "direction": direction, "channel": ch, "target_hz": target,
            "rf_hz": result.actual_rf_freq, "dsp_hz": result.actual_dsp_freq,
            "radio_time_s": self.time_now(), "utc": _utc_now(),
        })

    # ---- state ----

    def time_now(self) -> float:
        return self.usrp.get_time_now().get_real_secs()

    def snapshot(self) -> dict:
        """Everything the metadata needs, as read back from the radio (not as requested). JSON-safe."""
        u, cfg = self.usrp, self.config
        snap = {
            "serial": cfg.serial, "unit_id": self.unit_id, "host_id": socket.gethostname(),
            "uhd_version": self.uhd.version, "timestamp_utc": _utc_now(), "radio_time_s": self.time_now(),
            "config": dataclasses.asdict(cfg),
            "tx_gain_cap_db": tx_gain_cap(cfg) if cfg.tx_channels else None,
            "master_clock_rate_hz": u.get_master_clock_rate(),
            "clock_source": u.get_clock_source(0),
            "ref_locked": _sensor(u.get_mboard_sensor, u.get_mboard_sensor_names(0), "ref_locked", 0),
            "rx": {}, "tx": {}, "tune_events": list(self.tune_events),
        }
        for ch in cfg.rx_channels:
            names = u.get_rx_sensor_names(ch)
            snap["rx"][str(ch)] = {
                "rate_hz": u.get_rx_rate(ch), "freq_hz": u.get_rx_freq(ch),
                "gain_readback_db": u.get_rx_gain(ch),   # with AGC on, may be the last COMMANDED gain (section 5.2)
                "agc": cfg.rx_agc, "antenna": u.get_rx_antenna(ch), "bandwidth_hz": u.get_rx_bandwidth(ch),
                "dc_offset_tracking_commanded": cfg.rx_dc_offset_tracking,
                "iq_balance_tracking_commanded": cfg.rx_iq_balance_tracking,
                "temp_c": _sensor(u.get_rx_sensor, names, "temp", ch),
                "rssi_db": _sensor(u.get_rx_sensor, names, "rssi", ch),
                "lo_locked": _sensor(u.get_rx_sensor, names, "lo_locked", ch),
            }
        for ch in cfg.tx_channels:
            names = u.get_tx_sensor_names(ch)
            snap["tx"][str(ch)] = {
                "rate_hz": u.get_tx_rate(ch), "freq_hz": u.get_tx_freq(ch), "gain_db": u.get_tx_gain(ch),
                "antenna": u.get_tx_antenna(ch), "bandwidth_hz": u.get_tx_bandwidth(ch),
                "temp_c": _sensor(u.get_tx_sensor, names, "temp", ch),
                "lo_locked": _sensor(u.get_tx_sensor, names, "lo_locked", ch),
            }
        return snap

    # ---- receive ----

    def capture(self, n_samples: int, start_in: float = 0.1, sink=None, at: float | None = None) -> Capture:
        """Receive n_samples per channel, starting at radio time `at` (default: start_in s from now).

        sink: optional function called with each chunk as int16 (n_channels, 2 * n) instead of
        keeping the samples in memory (long captures straight to disk). Capture.iq is then empty.
        """
        start = self._start_rx(self.time_now() + start_in if at is None else at)
        return self._receive(n_samples, start, sink)

    def transmit_and_capture(self, samples: np.ndarray, n_samples: int | None = None,
                             lead: float = 0.5, burst_delay: float = 0.01):
        """Loopback on one unit: send one burst burst_delay seconds into a capture.

        Both are timed from one start time, `lead` seconds ahead on the radio's clock. The RX start
        is queued in the radio before the TX thread begins, so neither waits on the other; samples
        that arrive before recv() runs wait in the host buffer. If setup ever takes longer than
        lead, the capture reports a `late` error and the burst a time_error, rather than missing.
        Returns (Capture, TxReport, sample index in the capture where the burst starts).
        """
        if n_samples is None:
            n_samples = np.shape(samples)[-1] + int(2 * burst_delay * self.config.rate)
        rx_start = self._start_rx(self.time_now() + lead)
        at = rx_start + burst_delay
        job = self.transmit(samples, at=at)
        job.wait_queued()                            # every TX sample handed to UHD
        cap = self._receive(n_samples, rx_start, None)
        report = job.wait()
        offset = None if cap.start_time_s is None else int(round((at - cap.start_time_s) * cap.rate))
        return cap, report, offset

    def _start_rx(self, start: float) -> float:
        """Tell the radio to start streaming at radio time `start`. Returns start."""
        if not self.config.rx_channels:
            raise ValueError("this Radio has no rx_channels")
        t = self.uhd.types
        cmd = t.StreamCMD(t.StreamMode.start_cont)
        cmd.stream_now = False
        cmd.time_spec = t.TimeSpec(start)
        self._rx_streamer().issue_stream_cmd(cmd)
        return start

    def _receive(self, n_samples: int, start: float, sink) -> Capture:
        """Read a stream started by _start_rx until n_samples per channel, then stop it."""
        t = self.uhd.types
        rx = self._rx_streamer()
        n_ch = len(self.config.rx_channels)
        # "sc16" on the host: one 32-bit word per sample (16-bit I, 16-bit Q), the radio's raw format.
        out = np.zeros((n_ch, 0 if sink else n_samples), dtype=np.uint32)
        chunk = np.zeros((n_ch, rx.get_max_num_samps()), dtype=np.uint32)
        md = t.RXMetadata()

        got, start_time, overflows, gaps, errors = 0, None, 0, [], []
        timeout = max(start - self.time_now(), 0.0) + 1.0     # the first packet waits for the start time
        while got < n_samples:
            n = rx.recv(chunk, md, timeout)
            timeout = 0.5
            if md.error_code == t.RXMetadataErrorCode.overflow:
                overflows += 1                       # samples were lost here
                gaps.append(got)
                continue
            if md.error_code != t.RXMetadataErrorCode.none:
                errors.append(f"{md.error_code.name} at sample {got}")
                break
            if start_time is None and md.has_time_spec:
                start_time = md.time_spec.get_real_secs()
            take = min(n, n_samples - got)
            if sink:
                sink(np.ascontiguousarray(chunk[:, :take]).view(np.int16))
            else:
                out[:, got:got + take] = chunk[:, :take]
            got += take
        rx.issue_stream_cmd(t.StreamCMD(t.StreamMode.stop_cont))
        self._drain(rx, chunk, md)

        iq = np.ascontiguousarray(out[:, :got]).view(np.int16)    # each word -> I, Q
        return Capture(iq, self.config.rx_channels, self.config.rate, start_time,
                       overflows, gaps, errors, self.snapshot())

    def _rx_streamer(self):
        if self._rx is None:
            args = self.uhd.StreamArgs("sc16", "sc16")
            args.channels = list(self.config.rx_channels)
            self._rx = self.usrp.get_rx_stream(args)
        return self._rx

    def _drain(self, rx, chunk, md) -> None:
        """Read and discard what is still in flight after stop, so the next capture starts clean."""
        for _ in range(10_000):
            rx.recv(chunk, md, 0.1)
            if md.error_code == self.uhd.types.RXMetadataErrorCode.timeout:
                return

    # ---- transmit ----

    def transmit(self, samples: np.ndarray, at: float | None = None, start_in: float = 0.1) -> TxJob:
        """Send one burst at radio time `at` (default: start_in seconds from now). Returns at once.

        samples: complex, full scale 1.0, 1-D (same burst on every TX channel) or (n_channels, n).
        Call job.wait_queued() before capturing the burst, and job.wait() for the TxReport.
        """
        cfg = self.config
        if not cfg.tx_channels:
            raise ValueError("this Radio has no tx_channels")
        check_tx_safety(cfg)
        x = np.asarray(samples, dtype=np.complex64)
        if x.ndim == 1:
            x = np.tile(x, (len(cfg.tx_channels), 1))
        if np.abs(x).max() > 1.0:
            raise ValueError("samples exceed full scale (|x| > 1) and would clip")
        start = self.time_now() + start_in if at is None else at
        job = TxJob()
        job.thread = threading.Thread(target=self._send, args=(np.ascontiguousarray(x), start, job), daemon=True)
        job.thread.start()
        return job

    def _tx_streamer(self):
        if self._tx is None:
            args = self.uhd.StreamArgs("fc32", "sc16")
            args.channels = list(self.config.tx_channels)
            self._tx = self.usrp.get_tx_stream(args)
        return self._tx

    def _send(self, x: np.ndarray, start: float, job: TxJob) -> None:
        try:
            t = self.uhd.types
            tx = self._tx_streamer()
            md = t.TXMetadata()
            md.start_of_burst, md.end_of_burst = True, False
            md.has_time_spec, md.time_spec = True, t.TimeSpec(start)   # first packet carries the start time
            step, sent, n = tx.get_max_num_samps(), 0, x.shape[1]
            while sent < n:
                sent += tx.send(np.ascontiguousarray(x[:, sent:sent + step]), md, 1.0)
                md.start_of_burst = md.has_time_spec = False
            md.end_of_burst = True                                      # close the burst
            tx.send(np.zeros((x.shape[0], 1), dtype=np.complex64), md, 1.0)
            job.queued.set()

            events: dict[str, int] = {}
            deadline = time.monotonic() + max(start - self.time_now(), 0) + n / self.config.rate + 1.0
            while time.monotonic() < deadline:
                msg = tx.recv_async_msg(0.1)                            # None when nothing arrived
                if msg is None:
                    continue
                name = msg.event_code.name
                events[name] = events.get(name, 0) + 1
                if name in ("burst_ack", "time_error"):                 # the burst is over either way
                    break
            job.report = TxReport(n, sent, start, events)
        except BaseException as e:      # noqa: BLE001 - re-raised in the caller's thread by TxJob.wait
            job.error = e
            job.queued.set()

    # ---- lifetime ----

    def close(self) -> None:
        self._rx = self._tx = self.usrp = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _sensor(getter, names, name: str, ch: int):
    """A sensor as bool / float / str, or None if this unit doesn't have it."""
    if name not in names:
        return None
    value = getter(name, ch).value
    if value in ("true", "false"):
        return value == "true"
    try:
        return float(value)
    except ValueError:
        return value


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds")
