#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: Two Radio Test Simulation 2
# Author: griessdm
# Description: Can this work in simulation?
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from PyQt5 import QtCore
from gnuradio import analog
from gnuradio import blocks
from gnuradio import channels
from gnuradio.filter import firdes
from gnuradio import digital
from gnuradio import filter
from gnuradio import gr
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import gr, pdu
import TwoRadioTestSim2_epy_block_0 as epy_block_0  # embedded python block
import TwoRadioTestSim2_epy_block_0_0 as epy_block_0_0  # embedded python block
import TwoRadioTestSim2_epy_block_1 as epy_block_1  # embedded python block
import TwoRadioTestSim2_epy_block_2 as epy_block_2  # embedded python block
import sip
import threading



class TwoRadioTestSim2(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "Two Radio Test Simulation 2", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("Two Radio Test Simulation 2")
        qtgui.util.check_set_qss()
        try:
            self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
        except BaseException as exc:
            print(f"Qt GUI: Could not set Icon: {str(exc)}", file=sys.stderr)
        self.top_scroll_layout = Qt.QVBoxLayout()
        self.setLayout(self.top_scroll_layout)
        self.top_scroll = Qt.QScrollArea()
        self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
        self.top_scroll_layout.addWidget(self.top_scroll)
        self.top_scroll.setWidgetResizable(True)
        self.top_widget = Qt.QWidget()
        self.top_scroll.setWidget(self.top_widget)
        self.top_layout = Qt.QVBoxLayout(self.top_widget)
        self.top_grid_layout = Qt.QGridLayout()
        self.top_layout.addLayout(self.top_grid_layout)

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "TwoRadioTestSim2")

        try:
            geometry = self.settings.value("geometry")
            if geometry:
                self.restoreGeometry(geometry)
        except BaseException as exc:
            print(f"Qt GUI: Could not restore geometry: {str(exc)}", file=sys.stderr)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.xFIR_Dec = xFIR_Dec = 2
        self.v = v = 0
        self.thresh = thresh = 4
        self.sps = sps = 8
        self.samp_rate = samp_rate = 3.2*10**6
        self.radioFreqError = radioFreqError = 2.5e-6
        self.mapping = mapping = [0, 1, 3, 2]
        self.freq2 = freq2 = 2.4*10**9+5*10**6
        self.freq1 = freq1 = 2.4*10**9
        self.filterGainXl = filterGainXl = 1
        self.filterGainRRC = filterGainRRC = 1
        self.excess_BW = excess_BW = 0.35
        self.c = c = 3e8
        self.windowTaps = windowTaps = window.blackman_harris(128)
        self.varRRCtaps = varRRCtaps = firdes.root_raised_cosine(filterGainRRC, samp_rate,samp_rate/(sps), excess_BW, (11*(sps)))
        self.squelch = squelch = -100
        self.sendGain = sendGain = 0.5
        self.qpsk = qpsk = digital.constellation_rect([-1-1j, -1+1j, 1+1j, 1-1j], mapping,
        4, 2, 2, 1, 1).base()
        self.lowChannelFilter = lowChannelFilter = firdes.low_pass(filterGainXl, samp_rate, 1.2*(samp_rate/(sps*xFIR_Dec))*(1 + excess_BW)/2, samp_rate/(10*sps), window.WIN_HAMMING, 6.76)
        self.hdrFormat2 = hdrFormat2 = digital.header_format_default('11000001110010110000100100100011',thresh, 1)
        self.hdrFormat1 = hdrFormat1 = digital.header_format_default('11000111110010110000100100100011',thresh, 1)
        self.fDiffMax2 = fDiffMax2 = (2*radioFreqError+v/c)*freq2
        self.fDiffMax1 = fDiffMax1 = (2*radioFreqError+v/c)*freq1
        self.accessKey2 = accessKey2 = "11000001110010110000100100100011"
        self.accessKey1 = accessKey1 = "11000111110010110000100100100011"

        ##################################################
        # Blocks
        ##################################################

        self._squelch_range = qtgui.Range(-100, 0, 1, -100, 200)
        self._squelch_win = qtgui.RangeWidget(self._squelch_range, self.set_squelch, "'squelch'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._squelch_win)
        self._sendGain_range = qtgui.Range(0, 1, 0.01, 0.5, 200)
        self._sendGain_win = qtgui.RangeWidget(self._sendGain_range, self.set_sendGain, "'sendGain'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._sendGain_win)
        self.qtgui_time_sink_x_1 = qtgui.time_sink_f(
            1024, #size
            samp_rate, #samp_rate
            "", #name
            1, #number of inputs
            None # parent
        )
        self.qtgui_time_sink_x_1.set_update_time(0.10)
        self.qtgui_time_sink_x_1.set_y_axis(-1, 1)

        self.qtgui_time_sink_x_1.set_y_label('Amplitude', "")

        self.qtgui_time_sink_x_1.enable_tags(True)
        self.qtgui_time_sink_x_1.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.qtgui_time_sink_x_1.enable_autoscale(False)
        self.qtgui_time_sink_x_1.enable_grid(False)
        self.qtgui_time_sink_x_1.enable_axis_labels(True)
        self.qtgui_time_sink_x_1.enable_control_panel(False)
        self.qtgui_time_sink_x_1.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_time_sink_x_1.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_time_sink_x_1.set_line_label(i, labels[i])
            self.qtgui_time_sink_x_1.set_line_width(i, widths[i])
            self.qtgui_time_sink_x_1.set_line_color(i, colors[i])
            self.qtgui_time_sink_x_1.set_line_style(i, styles[i])
            self.qtgui_time_sink_x_1.set_line_marker(i, markers[i])
            self.qtgui_time_sink_x_1.set_line_alpha(i, alphas[i])

        self._qtgui_time_sink_x_1_win = sip.wrapinstance(self.qtgui_time_sink_x_1.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_time_sink_x_1_win)
        self.qtgui_time_sink_x_0 = qtgui.time_sink_f(
            1024, #size
            samp_rate/xFIR_Dec, #samp_rate
            "", #name
            1, #number of inputs
            None # parent
        )
        self.qtgui_time_sink_x_0.set_update_time(0.10)
        self.qtgui_time_sink_x_0.set_y_axis(-1, 1)

        self.qtgui_time_sink_x_0.set_y_label('Amplitude', "")

        self.qtgui_time_sink_x_0.enable_tags(True)
        self.qtgui_time_sink_x_0.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.qtgui_time_sink_x_0.enable_autoscale(True)
        self.qtgui_time_sink_x_0.enable_grid(False)
        self.qtgui_time_sink_x_0.enable_axis_labels(True)
        self.qtgui_time_sink_x_0.enable_control_panel(False)
        self.qtgui_time_sink_x_0.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_time_sink_x_0.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_time_sink_x_0.set_line_label(i, labels[i])
            self.qtgui_time_sink_x_0.set_line_width(i, widths[i])
            self.qtgui_time_sink_x_0.set_line_color(i, colors[i])
            self.qtgui_time_sink_x_0.set_line_style(i, styles[i])
            self.qtgui_time_sink_x_0.set_line_marker(i, markers[i])
            self.qtgui_time_sink_x_0.set_line_alpha(i, alphas[i])

        self._qtgui_time_sink_x_0_win = sip.wrapinstance(self.qtgui_time_sink_x_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_time_sink_x_0_win)
        self.qtgui_freq_sink_x_0 = qtgui.freq_sink_f(
            1024, #size
            window.WIN_BLACKMAN_hARRIS, #wintype
            0, #fc
            samp_rate, #bw
            "", #name
            1,
            None # parent
        )
        self.qtgui_freq_sink_x_0.set_update_time(0.10)
        self.qtgui_freq_sink_x_0.set_y_axis((-140), 10)
        self.qtgui_freq_sink_x_0.set_y_label('Relative Gain', 'dB')
        self.qtgui_freq_sink_x_0.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
        self.qtgui_freq_sink_x_0.enable_autoscale(False)
        self.qtgui_freq_sink_x_0.enable_grid(False)
        self.qtgui_freq_sink_x_0.set_fft_average(1.0)
        self.qtgui_freq_sink_x_0.enable_axis_labels(True)
        self.qtgui_freq_sink_x_0.enable_control_panel(False)
        self.qtgui_freq_sink_x_0.set_fft_window_normalized(False)


        self.qtgui_freq_sink_x_0.set_plot_pos_half(not True)

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_freq_sink_x_0.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_freq_sink_x_0.set_line_label(i, labels[i])
            self.qtgui_freq_sink_x_0.set_line_width(i, widths[i])
            self.qtgui_freq_sink_x_0.set_line_color(i, colors[i])
            self.qtgui_freq_sink_x_0.set_line_alpha(i, alphas[i])

        self._qtgui_freq_sink_x_0_win = sip.wrapinstance(self.qtgui_freq_sink_x_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_freq_sink_x_0_win)
        self.qtgui_edit_box_msg_0 = qtgui.edit_box_msg(qtgui.STRING, "Hi", 'Input Message Radio 2', False, False, '', None)
        self._qtgui_edit_box_msg_0_win = sip.wrapinstance(self.qtgui_edit_box_msg_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_edit_box_msg_0_win)
        self.qtgui_const_sink_x_0 = qtgui.const_sink_c(
            1024, #size
            "", #name
            1, #number of inputs
            None # parent
        )
        self.qtgui_const_sink_x_0.set_update_time(0.10)
        self.qtgui_const_sink_x_0.set_y_axis((-2), 2)
        self.qtgui_const_sink_x_0.set_x_axis((-2), 2)
        self.qtgui_const_sink_x_0.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.qtgui_const_sink_x_0.enable_autoscale(True)
        self.qtgui_const_sink_x_0.enable_grid(False)
        self.qtgui_const_sink_x_0.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_const_sink_x_0.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_const_sink_x_0.set_line_label(i, labels[i])
            self.qtgui_const_sink_x_0.set_line_width(i, widths[i])
            self.qtgui_const_sink_x_0.set_line_color(i, colors[i])
            self.qtgui_const_sink_x_0.set_line_style(i, styles[i])
            self.qtgui_const_sink_x_0.set_line_marker(i, markers[i])
            self.qtgui_const_sink_x_0.set_line_alpha(i, alphas[i])

        self._qtgui_const_sink_x_0_win = sip.wrapinstance(self.qtgui_const_sink_x_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_const_sink_x_0_win)
        self.pdu_tagged_stream_to_pdu_0_0 = pdu.tagged_stream_to_pdu(gr.types.byte_t, "payload symbols")
        self.pdu_tagged_stream_to_pdu_0_0.set_max_output_buffer((10**6))
        self.pdu_pdu_to_tagged_stream_0_1 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self.pdu_pdu_to_tagged_stream_0 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self.freq_xlating_fir_filter_xxx_0 = filter.freq_xlating_fir_filter_ccc(xFIR_Dec, varRRCtaps, 0, samp_rate)
        self._freq2_range = qtgui.Range(2.4*10**9,  2.4835*10**9, 5*10**3, 2.4*10**9+5*10**6, 200)
        self._freq2_win = qtgui.RangeWidget(self._freq2_range, self.set_freq2, "'freq2'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._freq2_win)
        self._freq1_range = qtgui.Range(2.4*10**9,  2.4835*10**9, 5*10**3, 2.4*10**9, 200)
        self._freq1_win = qtgui.RangeWidget(self._freq1_range, self.set_freq1, "'freq1'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._freq1_win)
        self._filterGainXl_range = qtgui.Range(0, 50, 0.1, 1, 200)
        self._filterGainXl_win = qtgui.RangeWidget(self._filterGainXl_range, self.set_filterGainXl, "'filterGainXl'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._filterGainXl_win)
        self._filterGainRRC_range = qtgui.Range(0, 50, 0.1, 1, 200)
        self._filterGainRRC_win = qtgui.RangeWidget(self._filterGainRRC_range, self.set_filterGainRRC, "'filterGainRRC'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._filterGainRRC_win)
        self.epy_block_2 = epy_block_2.blk()
        self.epy_block_1 = epy_block_1.blk()
        self.epy_block_0_0 = epy_block_0_0.blk()
        self.epy_block_0 = epy_block_0.blk()
        self.digital_protocol_parser_b_0 = digital.protocol_parser_b(hdrFormat2)
        self.digital_protocol_formatter_async_0 = digital.protocol_formatter_async(hdrFormat2)
        self.digital_map_bb_0_0 = digital.map_bb(mapping)
        self.digital_header_payload_demux_0 = digital.header_payload_demux(
            64,
            1,
            0,
            "payload symbols",
            "packet_len",
            True,
            gr.sizeof_char,
            "",
            (xFIR_Dec*samp_rate/sps),
            ["packet_len"],
            0)
        self.digital_crc_check_0 = digital.crc_check(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, True, 0)
        self.digital_crc_append_0 = digital.crc_append(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, 0)
        self.digital_constellation_receiver_cb_0 = digital.constellation_receiver_cb(qpsk, 0.0682, (-0.1), 0.1)
        self.digital_constellation_modulator_0 = digital.generic_mod(
            constellation=qpsk,
            differential=False,
            samples_per_symbol=sps,
            pre_diff_code=True,
            excess_bw=excess_BW,
            verbose=False,
            log=False,
            truncate=False)
        self.digital_burst_shaper_xx_0 = digital.burst_shaper_cc(windowTaps, 0, 0, True, "packet_len")
        self.channels_channel_model_0 = channels.channel_model(
            noise_voltage=0,
            frequency_offset=0,
            epsilon=1.000,
            taps=[1.0],
            noise_seed=0,
            block_tags=True)
        self.blocks_unpack_k_bits_bb_0 = blocks.unpack_k_bits_bb(2)
        self.blocks_throttle2_0 = blocks.throttle( gr.sizeof_gr_complex*1, samp_rate, True, 0 if "auto" == "auto" else max( int(float(0.1) * samp_rate) if "auto" == "time" else int(0.1), 1) )
        self.blocks_tagged_stream_mux_0 = blocks.tagged_stream_mux(gr.sizeof_char*1, 'packet_len', 0)
        self.blocks_tagged_stream_multiply_length_0 = blocks.tagged_stream_multiply_length(gr.sizeof_gr_complex*1, 'packet_len', (8*sps/2))
        self.blocks_repack_bits_bb_1 = blocks.repack_bits_bb(1, 8, "payload symbols", False, gr.GR_MSB_FIRST)
        self.analog_pwr_squelch_xx_0 = analog.pwr_squelch_cc(squelch, (1e-4), 0, False)
        self.analog_agc_xx_0 = analog.agc_cc((1e-8), 1.0, 1.0, 65536)


        ##################################################
        # Connections
        ##################################################
        self.msg_connect((self.digital_crc_append_0, 'out'), (self.digital_protocol_formatter_async_0, 'in'))
        self.msg_connect((self.digital_crc_check_0, 'ok'), (self.epy_block_0, 'byteIn'))
        self.msg_connect((self.digital_crc_check_0, 'fail'), (self.epy_block_2, 'byteIn'))
        self.msg_connect((self.digital_protocol_formatter_async_0, 'payload'), (self.pdu_pdu_to_tagged_stream_0, 'pdus'))
        self.msg_connect((self.digital_protocol_formatter_async_0, 'header'), (self.pdu_pdu_to_tagged_stream_0_1, 'pdus'))
        self.msg_connect((self.digital_protocol_parser_b_0, 'info'), (self.digital_header_payload_demux_0, 'header_data'))
        self.msg_connect((self.epy_block_1, 'byteOut'), (self.digital_crc_append_0, 'in'))
        self.msg_connect((self.epy_block_1, 'byteOut'), (self.epy_block_0_0, 'byteIn'))
        self.msg_connect((self.pdu_tagged_stream_to_pdu_0_0, 'pdus'), (self.digital_crc_check_0, 'in'))
        self.msg_connect((self.qtgui_edit_box_msg_0, 'msg'), (self.epy_block_1, 'strIn'))
        self.connect((self.analog_agc_xx_0, 0), (self.digital_constellation_receiver_cb_0, 0))
        self.connect((self.analog_pwr_squelch_xx_0, 0), (self.freq_xlating_fir_filter_xxx_0, 0))
        self.connect((self.blocks_repack_bits_bb_1, 0), (self.pdu_tagged_stream_to_pdu_0_0, 0))
        self.connect((self.blocks_tagged_stream_multiply_length_0, 0), (self.digital_burst_shaper_xx_0, 0))
        self.connect((self.blocks_tagged_stream_mux_0, 0), (self.digital_constellation_modulator_0, 0))
        self.connect((self.blocks_throttle2_0, 0), (self.channels_channel_model_0, 0))
        self.connect((self.blocks_unpack_k_bits_bb_0, 0), (self.digital_header_payload_demux_0, 0))
        self.connect((self.channels_channel_model_0, 0), (self.analog_pwr_squelch_xx_0, 0))
        self.connect((self.digital_burst_shaper_xx_0, 0), (self.blocks_throttle2_0, 0))
        self.connect((self.digital_constellation_modulator_0, 0), (self.blocks_tagged_stream_multiply_length_0, 0))
        self.connect((self.digital_constellation_receiver_cb_0, 0), (self.digital_map_bb_0_0, 0))
        self.connect((self.digital_constellation_receiver_cb_0, 4), (self.qtgui_const_sink_x_0, 0))
        self.connect((self.digital_constellation_receiver_cb_0, 3), (self.qtgui_freq_sink_x_0, 0))
        self.connect((self.digital_constellation_receiver_cb_0, 1), (self.qtgui_time_sink_x_0, 0))
        self.connect((self.digital_constellation_receiver_cb_0, 2), (self.qtgui_time_sink_x_1, 0))
        self.connect((self.digital_header_payload_demux_0, 1), (self.blocks_repack_bits_bb_1, 0))
        self.connect((self.digital_header_payload_demux_0, 0), (self.digital_protocol_parser_b_0, 0))
        self.connect((self.digital_map_bb_0_0, 0), (self.blocks_unpack_k_bits_bb_0, 0))
        self.connect((self.freq_xlating_fir_filter_xxx_0, 0), (self.analog_agc_xx_0, 0))
        self.connect((self.pdu_pdu_to_tagged_stream_0, 0), (self.blocks_tagged_stream_mux_0, 1))
        self.connect((self.pdu_pdu_to_tagged_stream_0_1, 0), (self.blocks_tagged_stream_mux_0, 0))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "TwoRadioTestSim2")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

    def get_xFIR_Dec(self):
        return self.xFIR_Dec

    def set_xFIR_Dec(self, xFIR_Dec):
        self.xFIR_Dec = xFIR_Dec
        self.set_lowChannelFilter(firdes.low_pass(self.filterGainXl, self.samp_rate, 1.2*(self.samp_rate/(self.sps*self.xFIR_Dec))*(1 + self.excess_BW)/2, self.samp_rate/(10*self.sps), window.WIN_HAMMING, 6.76))
        self.qtgui_time_sink_x_0.set_samp_rate(self.samp_rate/self.xFIR_Dec)

    def get_v(self):
        return self.v

    def set_v(self, v):
        self.v = v
        self.set_fDiffMax1((2*self.radioFreqError+self.v/self.c)*self.freq1)
        self.set_fDiffMax2((2*self.radioFreqError+self.v/self.c)*self.freq2)

    def get_thresh(self):
        return self.thresh

    def set_thresh(self, thresh):
        self.thresh = thresh

    def get_sps(self):
        return self.sps

    def set_sps(self, sps):
        self.sps = sps
        self.set_lowChannelFilter(firdes.low_pass(self.filterGainXl, self.samp_rate, 1.2*(self.samp_rate/(self.sps*self.xFIR_Dec))*(1 + self.excess_BW)/2, self.samp_rate/(10*self.sps), window.WIN_HAMMING, 6.76))
        self.set_varRRCtaps(firdes.root_raised_cosine(self.filterGainRRC, self.samp_rate, self.samp_rate/(self.sps), self.excess_BW, (11*(self.sps))))
        self.blocks_tagged_stream_multiply_length_0.set_scalar((8*self.sps/2))

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.set_lowChannelFilter(firdes.low_pass(self.filterGainXl, self.samp_rate, 1.2*(self.samp_rate/(self.sps*self.xFIR_Dec))*(1 + self.excess_BW)/2, self.samp_rate/(10*self.sps), window.WIN_HAMMING, 6.76))
        self.set_varRRCtaps(firdes.root_raised_cosine(self.filterGainRRC, self.samp_rate, self.samp_rate/(self.sps), self.excess_BW, (11*(self.sps))))
        self.blocks_throttle2_0.set_sample_rate(self.samp_rate)
        self.qtgui_freq_sink_x_0.set_frequency_range(0, self.samp_rate)
        self.qtgui_time_sink_x_0.set_samp_rate(self.samp_rate/self.xFIR_Dec)
        self.qtgui_time_sink_x_1.set_samp_rate(self.samp_rate)

    def get_radioFreqError(self):
        return self.radioFreqError

    def set_radioFreqError(self, radioFreqError):
        self.radioFreqError = radioFreqError
        self.set_fDiffMax1((2*self.radioFreqError+self.v/self.c)*self.freq1)
        self.set_fDiffMax2((2*self.radioFreqError+self.v/self.c)*self.freq2)

    def get_mapping(self):
        return self.mapping

    def set_mapping(self, mapping):
        self.mapping = mapping

    def get_freq2(self):
        return self.freq2

    def set_freq2(self, freq2):
        self.freq2 = freq2
        self.set_fDiffMax2((2*self.radioFreqError+self.v/self.c)*self.freq2)

    def get_freq1(self):
        return self.freq1

    def set_freq1(self, freq1):
        self.freq1 = freq1
        self.set_fDiffMax1((2*self.radioFreqError+self.v/self.c)*self.freq1)

    def get_filterGainXl(self):
        return self.filterGainXl

    def set_filterGainXl(self, filterGainXl):
        self.filterGainXl = filterGainXl
        self.set_lowChannelFilter(firdes.low_pass(self.filterGainXl, self.samp_rate, 1.2*(self.samp_rate/(self.sps*self.xFIR_Dec))*(1 + self.excess_BW)/2, self.samp_rate/(10*self.sps), window.WIN_HAMMING, 6.76))

    def get_filterGainRRC(self):
        return self.filterGainRRC

    def set_filterGainRRC(self, filterGainRRC):
        self.filterGainRRC = filterGainRRC
        self.set_varRRCtaps(firdes.root_raised_cosine(self.filterGainRRC, self.samp_rate, self.samp_rate/(self.sps), self.excess_BW, (11*(self.sps))))

    def get_excess_BW(self):
        return self.excess_BW

    def set_excess_BW(self, excess_BW):
        self.excess_BW = excess_BW
        self.set_lowChannelFilter(firdes.low_pass(self.filterGainXl, self.samp_rate, 1.2*(self.samp_rate/(self.sps*self.xFIR_Dec))*(1 + self.excess_BW)/2, self.samp_rate/(10*self.sps), window.WIN_HAMMING, 6.76))
        self.set_varRRCtaps(firdes.root_raised_cosine(self.filterGainRRC, self.samp_rate, self.samp_rate/(self.sps), self.excess_BW, (11*(self.sps))))

    def get_c(self):
        return self.c

    def set_c(self, c):
        self.c = c
        self.set_fDiffMax1((2*self.radioFreqError+self.v/self.c)*self.freq1)
        self.set_fDiffMax2((2*self.radioFreqError+self.v/self.c)*self.freq2)

    def get_windowTaps(self):
        return self.windowTaps

    def set_windowTaps(self, windowTaps):
        self.windowTaps = windowTaps

    def get_varRRCtaps(self):
        return self.varRRCtaps

    def set_varRRCtaps(self, varRRCtaps):
        self.varRRCtaps = varRRCtaps
        self.freq_xlating_fir_filter_xxx_0.set_taps(self.varRRCtaps)

    def get_squelch(self):
        return self.squelch

    def set_squelch(self, squelch):
        self.squelch = squelch
        self.analog_pwr_squelch_xx_0.set_threshold(self.squelch)

    def get_sendGain(self):
        return self.sendGain

    def set_sendGain(self, sendGain):
        self.sendGain = sendGain

    def get_qpsk(self):
        return self.qpsk

    def set_qpsk(self, qpsk):
        self.qpsk = qpsk

    def get_lowChannelFilter(self):
        return self.lowChannelFilter

    def set_lowChannelFilter(self, lowChannelFilter):
        self.lowChannelFilter = lowChannelFilter

    def get_hdrFormat2(self):
        return self.hdrFormat2

    def set_hdrFormat2(self, hdrFormat2):
        self.hdrFormat2 = hdrFormat2

    def get_hdrFormat1(self):
        return self.hdrFormat1

    def set_hdrFormat1(self, hdrFormat1):
        self.hdrFormat1 = hdrFormat1

    def get_fDiffMax2(self):
        return self.fDiffMax2

    def set_fDiffMax2(self, fDiffMax2):
        self.fDiffMax2 = fDiffMax2

    def get_fDiffMax1(self):
        return self.fDiffMax1

    def set_fDiffMax1(self, fDiffMax1):
        self.fDiffMax1 = fDiffMax1

    def get_accessKey2(self):
        return self.accessKey2

    def set_accessKey2(self, accessKey2):
        self.accessKey2 = accessKey2

    def get_accessKey1(self):
        return self.accessKey1

    def set_accessKey1(self, accessKey1):
        self.accessKey1 = accessKey1




def main(top_block_cls=TwoRadioTestSim2, options=None):

    qapp = Qt.QApplication(sys.argv)

    tb = top_block_cls()

    tb.start()
    tb.flowgraph_started.set()

    tb.show()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        Qt.QApplication.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    qapp.exec_()

if __name__ == '__main__':
    main()
