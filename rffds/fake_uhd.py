"""A pretend UHD, so rffds.radio can be developed and tested without a radio.

`backend()` returns an object with the same shape as rffds.radio.real_backend(): MultiUSRP,
StreamArgs, types, version. Only the parts Radio uses exist.

How it behaves:
* A virtual clock. Radio time only moves when samples are received (or set_time_now is called),
  so tests are exact and instant.
* Loopback. Bursts sent on TX come back on every RX channel at exactly their scheduled radio time,
  scaled by `loopback_gain`, plus complex Gaussian noise of `noise_rms` (full scale = 1.0).
* Fault injection. `overflow_at=[k, ...]` drops `overflow_len` samples when the stream reaches
  sample k and reports an overflow, as a real host stall would.
* Slow setup. `stream_setup_s` moves the radio clock forward each time a streamer is created
  (about 0.15 s for RX + TX on a real B210, lab 2026-12-02).

It does NOT model: the AD9361's gain stages, AGC, filters, CFO, or USB throughput.
"""
from __future__ import annotations

import enum
import queue
from dataclasses import dataclass, field
from types import SimpleNamespace

import numpy as np


# ---- look-alikes of uhd.types ----

class TimeSpec:
    def __init__(self, secs: float = 0.0):
        self.secs = float(secs)

    def get_real_secs(self) -> float:
        return self.secs


RXMetadataErrorCode = enum.Enum("RXMetadataErrorCode", "none timeout late broken_chain overflow alignment bad_packet")
StreamMode = enum.Enum("StreamMode", "start_cont stop_cont num_done num_more")
TXMetadataEventCode = enum.Enum("TXMetadataEventCode",
                                "burst_ack underflow seq_error time_error underflow_in_packet seq_error_in_packet user_payload")


@dataclass
class RXMetadata:
    error_code: RXMetadataErrorCode = RXMetadataErrorCode.none
    has_time_spec: bool = False
    time_spec: TimeSpec = field(default_factory=TimeSpec)
    start_of_burst: bool = False
    end_of_burst: bool = False


@dataclass
class TXMetadata:
    start_of_burst: bool = False
    end_of_burst: bool = False
    has_time_spec: bool = False
    time_spec: TimeSpec = field(default_factory=TimeSpec)


@dataclass
class TXAsyncMetadata:
    channel: int
    event_code: TXMetadataEventCode
    has_time_spec: bool = False
    time_spec: TimeSpec = field(default_factory=TimeSpec)


class StreamCMD:
    def __init__(self, mode: StreamMode):
        self.stream_mode, self.stream_now, self.time_spec, self.num_samps = mode, True, TimeSpec(), 0


class TuneRequest:
    def __init__(self, target_freq: float, lo_off: float = 0.0):
        self.target_freq, self.lo_off = target_freq, lo_off


@dataclass
class TuneResult:
    target_rf_freq: float
    actual_rf_freq: float
    target_dsp_freq: float
    actual_dsp_freq: float


@dataclass
class SensorValue:
    name: str
    value: str
    unit: str = ""


types = SimpleNamespace(TimeSpec=TimeSpec, RXMetadata=RXMetadata, RXMetadataErrorCode=RXMetadataErrorCode,
                        StreamMode=StreamMode, StreamCMD=StreamCMD, TXMetadata=TXMetadata,
                        TXAsyncMetadata=TXAsyncMetadata, TXMetadataEventCode=TXMetadataEventCode,
                        TuneRequest=TuneRequest, TuneResult=TuneResult, SensorValue=SensorValue)


class StreamArgs:
    def __init__(self, cpu_format: str, otw_format: str):
        self.cpu_format, self.otw_format, self.channels = cpu_format, otw_format, [0]


# ---- the device ----

class FakeMultiUSRP:
    MAX_SAMPS = 2000

    def __init__(self, args: str, loopback_gain=0.1, noise_rms=1e-3, overflow_at=(), overflow_len=1000, seed=0,
                 stream_setup_s=0.0):
        self.args = dict(kv.split("=", 1) for kv in args.split(",") if "=" in kv)
        self.stream_setup_s = stream_setup_s
        self.loopback_gain, self.noise_rms = loopback_gain, noise_rms
        self.overflow_at, self.overflow_len = sorted(overflow_at), overflow_len
        self.rng = np.random.default_rng(seed)
        self.now = 0.0
        self.settings: dict = {"clock_source": "internal", "master_clock_rate": 32e6}
        self.bursts: list[tuple[float, np.ndarray]] = []     # (radio start time, samples) sent on TX
        self.calls: list[tuple] = []                         # every setter call, for tests to inspect

    # time
    def set_time_now(self, ts): self.now = ts.get_real_secs()
    def get_time_now(self): return TimeSpec(self.now)

    # generic per-channel settings
    def _set(self, key, value, ch=0):
        self.calls.append((key, value, ch))
        self.settings[(key, ch)] = value

    def _get(self, key, ch=0, default=None): return self.settings.get((key, ch), default)

    def set_master_clock_rate(self, rate): self.settings["master_clock_rate"] = rate
    def get_master_clock_rate(self): return self.settings["master_clock_rate"]
    def set_clock_source(self, src, mb=0): self.settings["clock_source"] = src
    def get_clock_source(self, mb=0): return self.settings["clock_source"]

    def set_rx_rate(self, r, ch=0): self._set("rx_rate", r, ch)
    def get_rx_rate(self, ch=0): return self._get("rx_rate", ch)
    def set_tx_rate(self, r, ch=0): self._set("tx_rate", r, ch)
    def get_tx_rate(self, ch=0): return self._get("tx_rate", ch)

    def _tune(self, key, req, ch):
        rf = req.target_freq + req.lo_off
        self._set(key, req.target_freq, ch)
        return TuneResult(rf, rf, -req.lo_off, -req.lo_off)

    def set_rx_freq(self, req, ch=0): return self._tune("rx_freq", req, ch)
    def get_rx_freq(self, ch=0): return self._get("rx_freq", ch)
    def set_tx_freq(self, req, ch=0): return self._tune("tx_freq", req, ch)
    def get_tx_freq(self, ch=0): return self._get("tx_freq", ch)

    def set_rx_gain(self, g, ch=0): self._set("rx_gain", g, ch)
    def get_rx_gain(self, ch=0): return self._get("rx_gain", ch, 0.0)
    def set_tx_gain(self, g, ch=0): self._set("tx_gain", g, ch)
    def get_tx_gain(self, ch=0): return self._get("tx_gain", ch, 0.0)
    def set_rx_agc(self, on, ch=0): self._set("rx_agc", on, ch)
    def set_rx_dc_offset(self, on, ch=0): self._set("rx_dc_offset", on, ch)
    def set_rx_iq_balance(self, on, ch=0): self._set("rx_iq_balance", on, ch)
    def set_rx_antenna(self, a, ch=0): self._set("rx_antenna", a, ch)
    def get_rx_antenna(self, ch=0): return self._get("rx_antenna", ch)
    def set_tx_antenna(self, a, ch=0): self._set("tx_antenna", a, ch)
    def get_tx_antenna(self, ch=0): return self._get("tx_antenna", ch)
    def get_rx_bandwidth(self, ch=0): return self._get("rx_rate", ch)
    def get_tx_bandwidth(self, ch=0): return self._get("tx_rate", ch)

    # sensors
    def get_mboard_sensor_names(self, mb=0): return ["ref_locked"]
    def get_mboard_sensor(self, name, mb=0): return SensorValue(name, "true")
    def get_rx_sensor_names(self, ch=0): return ["temp", "rssi", "lo_locked"]
    def get_tx_sensor_names(self, ch=0): return ["temp", "lo_locked"]

    def get_rx_sensor(self, name, ch=0):
        return SensorValue(name, {"temp": "45.0", "rssi": "-60.0", "lo_locked": "true"}[name])

    def get_tx_sensor(self, name, ch=0):
        return SensorValue(name, {"temp": "46.0", "lo_locked": "true"}[name])

    # streams
    def get_rx_stream(self, args):
        self.now += self.stream_setup_s
        return FakeRxStreamer(self, args)

    def get_tx_stream(self, args):
        self.now += self.stream_setup_s
        return FakeTxStreamer(self, args)


class FakeRxStreamer:
    def __init__(self, dev: FakeMultiUSRP, args: StreamArgs):
        self.dev, self.channels, self.cpu = dev, list(args.channels), args.cpu_format
        self.running, self.t0, self.k = False, 0.0, 0     # stream start time, next sample index
        self.pending_error = None

    def get_max_num_samps(self): return FakeMultiUSRP.MAX_SAMPS

    def issue_stream_cmd(self, cmd: StreamCMD):
        if cmd.stream_mode == StreamMode.stop_cont:
            self.running = False
            return
        start = self.dev.now if cmd.stream_now else cmd.time_spec.get_real_secs()
        self.running, self.k = True, 0
        if start < self.dev.now:
            self.pending_error = RXMetadataErrorCode.late
        self.t0 = start

    def recv(self, buf, md: RXMetadata, timeout: float = 0.1) -> int:
        md.has_time_spec, md.error_code = False, RXMetadataErrorCode.none
        if self.pending_error:
            md.error_code, self.pending_error, self.running = self.pending_error, None, False
            return 0
        if not self.running:
            md.error_code = RXMetadataErrorCode.timeout
            return 0
        rate = self.dev.get_rx_rate(self.channels[0])
        if self.dev.overflow_at and self.k >= self.dev.overflow_at[0]:
            self.dev.overflow_at.pop(0)
            self.k += self.dev.overflow_len                  # these samples are lost
            md.error_code = RXMetadataErrorCode.overflow
            return 0
        n = min(buf.shape[1], FakeMultiUSRP.MAX_SAMPS)
        if self.dev.overflow_at:
            n = min(n, self.dev.overflow_at[0] - self.k)
        y = self._signal(self.k, n, rate)
        md.has_time_spec, md.time_spec = True, TimeSpec(self.t0 + self.k / rate)
        if self.cpu == "sc16":
            iq = np.empty((len(self.channels), n, 2), dtype=np.int16)
            iq[..., 0] = np.clip(np.round(y.real * 32767), -32768, 32767)
            iq[..., 1] = np.clip(np.round(y.imag * 32767), -32768, 32767)
            buf[:, :n] = iq.view(np.uint32)[..., 0]
        else:
            buf[:, :n] = y
        self.k += n
        self.dev.now = max(self.dev.now, self.t0 + self.k / rate)
        return n

    def _signal(self, k0: int, n: int, rate: float) -> np.ndarray:
        """Noise, plus every TX burst that overlaps samples k0..k0+n of this stream."""
        dev, nch = self.dev, len(self.channels)
        y = (dev.rng.normal(size=(nch, n)) + 1j * dev.rng.normal(size=(nch, n))) * dev.noise_rms / np.sqrt(2)
        for start, s in dev.bursts:
            j0 = k0 - int(round((start - self.t0) * rate))     # burst sample that lands on stream sample k0
            lo, hi = max(j0, 0), min(j0 + n, len(s))
            if lo < hi:
                y[:, lo - j0:hi - j0] += dev.loopback_gain * s[lo:hi]
        return y


class FakeTxStreamer:
    def __init__(self, dev: FakeMultiUSRP, args: StreamArgs):
        self.dev, self.channels = dev, list(args.channels)
        self.events: queue.Queue = queue.Queue()
        self.burst_start, self.parts, self.late = None, [], False

    def get_max_num_samps(self): return FakeMultiUSRP.MAX_SAMPS

    def send(self, buf, md: TXMetadata, timeout: float = 0.1) -> int:
        if md.start_of_burst:
            self.burst_start = md.time_spec.get_real_secs() if md.has_time_spec else self.dev.now
            self.parts, self.late = [], self.burst_start < self.dev.now
        n = buf.shape[1]
        if md.end_of_burst:
            n = 0                                           # the closing packet; its sample is not played
        self.parts.append(np.asarray(buf)[0, :n])
        if md.end_of_burst:
            if self.late:
                self.events.put(TXAsyncMetadata(self.channels[0], TXMetadataEventCode.time_error))
            else:
                self.dev.bursts.append((self.burst_start, np.concatenate(self.parts)))
                self.events.put(TXAsyncMetadata(self.channels[0], TXMetadataEventCode.burst_ack))
            return buf.shape[1]
        return n

    def recv_async_msg(self, timeout: float = 0.1):
        try:
            return self.events.get(timeout=timeout)
        except queue.Empty:
            return None


def backend(**device_options) -> SimpleNamespace:
    """Same shape as rffds.radio.real_backend(). device_options go to every FakeMultiUSRP it opens.

    The opened device is also kept as `.last_device`, so tests can inspect what Radio did to it.
    """
    ns = SimpleNamespace(StreamArgs=StreamArgs, types=types, version="fake-uhd", last_device=None)

    def open_device(args: str) -> FakeMultiUSRP:
        ns.last_device = FakeMultiUSRP(args, **device_options)
        return ns.last_device

    ns.MultiUSRP = open_device
    return ns
