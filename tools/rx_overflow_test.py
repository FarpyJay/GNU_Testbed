"""Receive-only throughput check: stream from one USRP and report when overflows happen.

Transmits nothing, so it is safe with RF ports open. Samples are discarded (no disk I/O).

Usage:
    python -I tools/rx_overflow_test.py DEVICE_ARGS RATE CHANNELS SECONDS {timed|now}

    DEVICE_ARGS  a serial ("31E9D76") or full UHD args
                 ("serial=31E9D76,num_recv_frames=1024,recv_frame_size=16360")
    RATE         samples/s per channel, e.g. 25e6
    CHANNELS     "0" or "0,1"
    SECONDS      stream duration
    timed|now    timed = start 0.5 s after setting device time to 0; now = start immediately

Output: number of overflow events and the stream-time (s) at which the first 12 occurred.
"""
import sys

import numpy as np
import uhd

dev_args, rate, chans, dur, start_mode = (
    sys.argv[1], float(sys.argv[2]), [int(c) for c in sys.argv[3].split(",")],
    float(sys.argv[4]), sys.argv[5],
)
usrp = uhd.usrp.MultiUSRP(dev_args if "=" in dev_args else f"serial={dev_args}")
for c in chans:
    usrp.set_rx_rate(rate, c)
    usrp.set_rx_freq(uhd.types.TuneRequest(2.45e9), c)
    usrp.set_rx_gain(30, c)

stream_args = uhd.usrp.StreamArgs("fc32", "sc16")
stream_args.channels = chans
rx = usrp.get_rx_stream(stream_args)
md = uhd.types.RXMetadata()
buf = np.zeros((len(chans), rx.get_max_num_samps() * 50), dtype=np.complex64)

cmd = uhd.types.StreamCMD(uhd.types.StreamMode.start_cont)
if start_mode == "timed":
    usrp.set_time_now(uhd.types.TimeSpec(0.0))
    cmd.stream_now = False
    cmd.time_spec = uhd.types.TimeSpec(0.5)
else:
    cmd.stream_now = True
rx.issue_stream_cmd(cmd)

got, events, target = 0, [], int(rate * dur)
while got < target:
    n = rx.recv(buf, md, 1.0)
    if md.error_code == uhd.types.RXMetadataErrorCode.overflow:
        events.append(round(got / rate, 4))
        continue
    if md.error_code != uhd.types.RXMetadataErrorCode.none:
        events.append((str(md.error_code), round(got / rate, 4)))
        if md.error_code == uhd.types.RXMetadataErrorCode.timeout:
            break
    got += n
rx.issue_stream_cmd(uhd.types.StreamCMD(uhd.types.StreamMode.stop_cont))

print(f"rate={rate / 1e6:g}MS/s ch={chans} start={start_mode}: "
      f"{len(events)} overflow events at stream-seconds {events[:12]}")
