#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: Two Radio Test
# Author: griessdm
# Description: We are going to try a basic test to see if we can get two b210 radios to talk to each other in the same workflow.
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from PyQt5 import QtCore
from gnuradio import blocks
from gnuradio import digital
from gnuradio import filter
from gnuradio.filter import firdes
from gnuradio import gr
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import gr, pdu
from gnuradio import uhd
import time
import TwoRadioTest_epy_block_0 as epy_block_0  # embedded python block
import TwoRadioTest_epy_block_0_0 as epy_block_0_0  # embedded python block
import TwoRadioTest_epy_block_1 as epy_block_1  # embedded python block
import TwoRadioTest_epy_block_1_0 as epy_block_1_0  # embedded python block
import TwoRadioTest_epy_block_2 as epy_block_2  # embedded python block
import TwoRadioTest_epy_block_2_0 as epy_block_2_0  # embedded python block
import sip
import threading



class TwoRadioTest(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "Two Radio Test", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("Two Radio Test")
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

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "TwoRadioTest")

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
        self.v = v = 0
        self.thresh = thresh = 10
        self.samp_rate = samp_rate = 3.2*10**6
        self.radioFreqError = radioFreqError = 2.5e-6
        self.freq2 = freq2 = 2.4*10**9+5*10**3
        self.freq1 = freq1 = 2.4*10**9
        self.c = c = 3e8
        self.accessKey2 = accessKey2 = "11000001110010110000100100100011"
        self.accessKey1 = accessKey1 = "11000111110010110000100100100011"
        self.sps = sps = 16
        self.sendGain = sendGain = 0.5
        self.qpsk = qpsk = digital.constellation_rect([-1-1j, -1+1j, 1+1j, 1-1j], [0, 1, 3, 2],
        4, 2, 2, 1, 1).base()
        self.hdrFormat2 = hdrFormat2 = digital.header_format_default(accessKey2, thresh)
        self.hdrFormat1 = hdrFormat1 = digital.header_format_default(accessKey1, thresh)
        self.fDiffMax2 = fDiffMax2 = (2*radioFreqError+v/c)*freq2
        self.fDiffMax1 = fDiffMax1 = (2*radioFreqError+v/c)*freq1
        self.excess_BW = excess_BW = 0.35
        self.channelFilter = channelFilter = firdes.complex_band_pass(1.0, samp_rate, -10e3, 10e3, 2e3, window.WIN_HAMMING, 6.76)
        self.RRC_Dec = RRC_Dec = 4

        ##################################################
        # Blocks
        ##################################################

        self._sendGain_range = qtgui.Range(0, 1, 0.5, 0.5, 200)
        self._sendGain_win = qtgui.RangeWidget(self._sendGain_range, self.set_sendGain, "Normalized Gain", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._sendGain_win)
        self._freq2_range = qtgui.Range(2.4*10**9,  2.4835*10**9, 5*10**3, 2.4*10**9+5*10**3, 200)
        self._freq2_win = qtgui.RangeWidget(self._freq2_range, self.set_freq2, "'freq2'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._freq2_win)
        self._freq1_range = qtgui.Range(2.4*10**9,  2.4835*10**9, 5*10**3, 2.4*10**9, 200)
        self._freq1_win = qtgui.RangeWidget(self._freq1_range, self.set_freq1, "'freq1'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._freq1_win)
        self.uhd_usrp_source_1 = uhd.usrp_source(
            ",".join(('serial=31E9D76', '')),
            uhd.stream_args(
                cpu_format="fc32",
                args='',
                channels=list(range(0,1)),
            ),
        )
        self.uhd_usrp_source_1.set_samp_rate(samp_rate)
        self.uhd_usrp_source_1.set_time_now(uhd.time_spec(time.time()), uhd.ALL_MBOARDS)

        self.uhd_usrp_source_1.set_center_freq(freq2, 0)
        self.uhd_usrp_source_1.set_antenna("RX2", 0)
        self.uhd_usrp_source_1.set_rx_agc(True, 0)
        self.uhd_usrp_source_0 = uhd.usrp_source(
            ",".join(('serial=3439374', '')),
            uhd.stream_args(
                cpu_format="fc32",
                args='',
                channels=list(range(0,1)),
            ),
        )
        self.uhd_usrp_source_0.set_samp_rate(samp_rate)
        self.uhd_usrp_source_0.set_time_now(uhd.time_spec(time.time()), uhd.ALL_MBOARDS)

        self.uhd_usrp_source_0.set_center_freq(freq1, 0)
        self.uhd_usrp_source_0.set_antenna("RX2", 0)
        self.uhd_usrp_source_0.set_rx_agc(True, 0)
        self.uhd_usrp_sink_1 = uhd.usrp_sink(
            ",".join(('serial=3439374', '')),
            uhd.stream_args(
                cpu_format="fc32",
                args='',
                channels=list(range(0,1)),
            ),
            "",
        )
        self.uhd_usrp_sink_1.set_samp_rate(samp_rate)
        self.uhd_usrp_sink_1.set_time_now(uhd.time_spec(time.time()), uhd.ALL_MBOARDS)

        self.uhd_usrp_sink_1.set_center_freq(freq2, 0)
        self.uhd_usrp_sink_1.set_antenna("TX/RX", 0)
        self.uhd_usrp_sink_1.set_normalized_gain(sendGain, 0)
        self.uhd_usrp_sink_0 = uhd.usrp_sink(
            ",".join(('serial=31E9D76', '')),
            uhd.stream_args(
                cpu_format="fc32",
                args='',
                channels=list(range(0,1)),
            ),
            "",
        )
        self.uhd_usrp_sink_0.set_samp_rate(samp_rate)
        self.uhd_usrp_sink_0.set_time_now(uhd.time_spec(time.time()), uhd.ALL_MBOARDS)

        self.uhd_usrp_sink_0.set_center_freq(freq1, 0)
        self.uhd_usrp_sink_0.set_antenna("TX/RX", 0)
        self.uhd_usrp_sink_0.set_normalized_gain(sendGain, 0)
        self.qtgui_edit_box_msg_0_0 = qtgui.edit_box_msg(qtgui.STRING, "Hi", 'Input Message Radio 2', False, False, '', None)
        self._qtgui_edit_box_msg_0_0_win = sip.wrapinstance(self.qtgui_edit_box_msg_0_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_edit_box_msg_0_0_win)
        self.qtgui_edit_box_msg_0 = qtgui.edit_box_msg(qtgui.STRING, "Hello", 'Input Message Radio 1', False, False, '', None)
        self._qtgui_edit_box_msg_0_win = sip.wrapinstance(self.qtgui_edit_box_msg_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_edit_box_msg_0_win)
        self.pdu_tagged_stream_to_pdu_0_0_0 = pdu.tagged_stream_to_pdu(gr.types.byte_t, 'packet_len')
        self.pdu_tagged_stream_to_pdu_0_0_0.set_max_output_buffer((10**6))
        self.pdu_tagged_stream_to_pdu_0_0 = pdu.tagged_stream_to_pdu(gr.types.byte_t, 'packet_len')
        self.pdu_tagged_stream_to_pdu_0_0.set_max_output_buffer((10**6))
        self.pdu_pdu_to_tagged_stream_0_2 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self.pdu_pdu_to_tagged_stream_0_1_0 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self.pdu_pdu_to_tagged_stream_0_1 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self.pdu_pdu_to_tagged_stream_0 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self.filter_fft_rrc_filter_0_0 = filter.fft_filter_ccc(RRC_Dec, firdes.root_raised_cosine(1, samp_rate, (samp_rate/sps), excess_BW, (11*sps)), 1)
        self.filter_fft_rrc_filter_0 = filter.fft_filter_ccc(RRC_Dec, firdes.root_raised_cosine(1, samp_rate, (samp_rate/sps), excess_BW, (11*sps)), 1)
        self.epy_block_2_0 = epy_block_2_0.blk()
        self.epy_block_2 = epy_block_2.blk()
        self.epy_block_1_0 = epy_block_1_0.blk()
        self.epy_block_1 = epy_block_1.blk()
        self.epy_block_0_0 = epy_block_0_0.blk()
        self.epy_block_0 = epy_block_0.blk()
        self.digital_symbol_sync_xx_0_0 = digital.symbol_sync_cc(
            digital.TED_SIGNAL_TIMES_SLOPE_ML,
            (sps/RRC_Dec),
            (0.045*RRC_Dec),
            1.0,
            1.0,
            1.5,
            1,
            digital.constellation_bpsk().base(),
            digital.IR_MMSE_8TAP,
            128,
            [])
        self.digital_symbol_sync_xx_0 = digital.symbol_sync_cc(
            digital.TED_SIGNAL_TIMES_SLOPE_ML,
            (sps/RRC_Dec),
            (0.045*RRC_Dec),
            1.0,
            1.0,
            1.5,
            1,
            digital.constellation_bpsk().base(),
            digital.IR_MMSE_8TAP,
            128,
            [])
        self.digital_protocol_formatter_async_0_0 = digital.protocol_formatter_async(hdrFormat2)
        self.digital_protocol_formatter_async_0 = digital.protocol_formatter_async(hdrFormat1)
        self.digital_map_bb_0_0 = digital.map_bb([0, 1, 3, 2])
        self.digital_map_bb_0 = digital.map_bb([0, 1, 3, 2])
        self.digital_diff_decoder_bb_0_0 = digital.diff_decoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.digital_diff_decoder_bb_0 = digital.diff_decoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.digital_crc_check_0_0 = digital.crc_check(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, False, 0)
        self.digital_crc_check_0 = digital.crc_check(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, False, 0)
        self.digital_crc_append_0_0 = digital.crc_append(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, 0)
        self.digital_crc_append_0 = digital.crc_append(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, 0)
        self.digital_costas_loop_cc_0_0 = digital.costas_loop_cc((5*fDiffMax1*RRC_Dec/samp_rate), 4, False)
        self.digital_costas_loop_cc_0 = digital.costas_loop_cc((5*fDiffMax2*RRC_Dec/samp_rate), 4, False)
        self.digital_correlate_access_code_xx_ts_0_0 = digital.correlate_access_code_bb_ts(accessKey2,
          thresh, 'packet_len')
        self.digital_correlate_access_code_xx_ts_0 = digital.correlate_access_code_bb_ts(accessKey1,
          thresh, 'packet_len')
        self.digital_constellation_modulator_0_0 = digital.generic_mod(
            constellation=qpsk,
            differential=True,
            samples_per_symbol=sps,
            pre_diff_code=True,
            excess_bw=excess_BW,
            verbose=False,
            log=False,
            truncate=False)
        self.digital_constellation_modulator_0 = digital.generic_mod(
            constellation=qpsk,
            differential=True,
            samples_per_symbol=sps,
            pre_diff_code=True,
            excess_bw=excess_BW,
            verbose=False,
            log=False,
            truncate=False)
        self.digital_constellation_decoder_cb_0_0 = digital.constellation_decoder_cb(qpsk)
        self.digital_constellation_decoder_cb_0 = digital.constellation_decoder_cb(qpsk)
        self.blocks_unpack_k_bits_bb_0_0 = blocks.unpack_k_bits_bb(2)
        self.blocks_unpack_k_bits_bb_0 = blocks.unpack_k_bits_bb(2)
        self.blocks_tagged_stream_mux_0_0 = blocks.tagged_stream_mux(gr.sizeof_char*1, 'packet_len', 0)
        self.blocks_tagged_stream_mux_0 = blocks.tagged_stream_mux(gr.sizeof_char*1, 'packet_len', 0)
        self.blocks_stream_to_tagged_stream_0_0 = blocks.stream_to_tagged_stream(gr.sizeof_char, 1, 8, "packet_len")
        self.blocks_stream_to_tagged_stream_0_0.set_max_output_buffer((1*10**6))
        self.blocks_stream_to_tagged_stream_0 = blocks.stream_to_tagged_stream(gr.sizeof_char, 1, 8, 'packet_len')
        self.blocks_stream_to_tagged_stream_0.set_max_output_buffer((1*10**6))
        self.blocks_repack_bits_bb_0_0 = blocks.repack_bits_bb(1, 8, "", False, gr.GR_LSB_FIRST)
        self.blocks_repack_bits_bb_0 = blocks.repack_bits_bb(1, 8, "", False, gr.GR_LSB_FIRST)


        ##################################################
        # Connections
        ##################################################
        self.msg_connect((self.digital_crc_append_0, 'out'), (self.digital_protocol_formatter_async_0, 'in'))
        self.msg_connect((self.digital_crc_append_0_0, 'out'), (self.digital_protocol_formatter_async_0_0, 'in'))
        self.msg_connect((self.digital_crc_check_0, 'ok'), (self.epy_block_0, 'byteIn'))
        self.msg_connect((self.digital_crc_check_0, 'fail'), (self.epy_block_2, 'byteIn'))
        self.msg_connect((self.digital_crc_check_0_0, 'ok'), (self.epy_block_0_0, 'byteIn'))
        self.msg_connect((self.digital_crc_check_0_0, 'fail'), (self.epy_block_2_0, 'byteIn'))
        self.msg_connect((self.digital_protocol_formatter_async_0, 'payload'), (self.pdu_pdu_to_tagged_stream_0, 'pdus'))
        self.msg_connect((self.digital_protocol_formatter_async_0, 'header'), (self.pdu_pdu_to_tagged_stream_0_1, 'pdus'))
        self.msg_connect((self.digital_protocol_formatter_async_0_0, 'header'), (self.pdu_pdu_to_tagged_stream_0_1_0, 'pdus'))
        self.msg_connect((self.digital_protocol_formatter_async_0_0, 'payload'), (self.pdu_pdu_to_tagged_stream_0_2, 'pdus'))
        self.msg_connect((self.epy_block_1, 'byteOut'), (self.digital_crc_append_0, 'in'))
        self.msg_connect((self.epy_block_1_0, 'byteOut'), (self.digital_crc_append_0_0, 'in'))
        self.msg_connect((self.pdu_tagged_stream_to_pdu_0_0, 'pdus'), (self.digital_crc_check_0, 'in'))
        self.msg_connect((self.pdu_tagged_stream_to_pdu_0_0_0, 'pdus'), (self.digital_crc_check_0_0, 'in'))
        self.msg_connect((self.qtgui_edit_box_msg_0, 'msg'), (self.epy_block_1, 'strIn'))
        self.msg_connect((self.qtgui_edit_box_msg_0_0, 'msg'), (self.epy_block_1_0, 'strIn'))
        self.connect((self.blocks_repack_bits_bb_0, 0), (self.blocks_stream_to_tagged_stream_0, 0))
        self.connect((self.blocks_repack_bits_bb_0_0, 0), (self.blocks_stream_to_tagged_stream_0_0, 0))
        self.connect((self.blocks_stream_to_tagged_stream_0, 0), (self.pdu_tagged_stream_to_pdu_0_0, 0))
        self.connect((self.blocks_stream_to_tagged_stream_0_0, 0), (self.pdu_tagged_stream_to_pdu_0_0_0, 0))
        self.connect((self.blocks_tagged_stream_mux_0, 0), (self.digital_constellation_modulator_0, 0))
        self.connect((self.blocks_tagged_stream_mux_0_0, 0), (self.digital_constellation_modulator_0_0, 0))
        self.connect((self.blocks_unpack_k_bits_bb_0, 0), (self.digital_correlate_access_code_xx_ts_0_0, 0))
        self.connect((self.blocks_unpack_k_bits_bb_0_0, 0), (self.digital_correlate_access_code_xx_ts_0, 0))
        self.connect((self.digital_constellation_decoder_cb_0, 0), (self.digital_diff_decoder_bb_0, 0))
        self.connect((self.digital_constellation_decoder_cb_0_0, 0), (self.digital_diff_decoder_bb_0_0, 0))
        self.connect((self.digital_constellation_modulator_0, 0), (self.uhd_usrp_sink_0, 0))
        self.connect((self.digital_constellation_modulator_0_0, 0), (self.uhd_usrp_sink_1, 0))
        self.connect((self.digital_correlate_access_code_xx_ts_0, 0), (self.blocks_repack_bits_bb_0, 0))
        self.connect((self.digital_correlate_access_code_xx_ts_0_0, 0), (self.blocks_repack_bits_bb_0_0, 0))
        self.connect((self.digital_costas_loop_cc_0, 0), (self.digital_constellation_decoder_cb_0, 0))
        self.connect((self.digital_costas_loop_cc_0_0, 0), (self.digital_constellation_decoder_cb_0_0, 0))
        self.connect((self.digital_diff_decoder_bb_0, 0), (self.digital_map_bb_0, 0))
        self.connect((self.digital_diff_decoder_bb_0_0, 0), (self.digital_map_bb_0_0, 0))
        self.connect((self.digital_map_bb_0, 0), (self.blocks_unpack_k_bits_bb_0, 0))
        self.connect((self.digital_map_bb_0_0, 0), (self.blocks_unpack_k_bits_bb_0_0, 0))
        self.connect((self.digital_symbol_sync_xx_0, 0), (self.digital_costas_loop_cc_0, 0))
        self.connect((self.digital_symbol_sync_xx_0_0, 0), (self.digital_costas_loop_cc_0_0, 0))
        self.connect((self.filter_fft_rrc_filter_0, 0), (self.digital_symbol_sync_xx_0, 0))
        self.connect((self.filter_fft_rrc_filter_0_0, 0), (self.digital_symbol_sync_xx_0_0, 0))
        self.connect((self.pdu_pdu_to_tagged_stream_0, 0), (self.blocks_tagged_stream_mux_0, 1))
        self.connect((self.pdu_pdu_to_tagged_stream_0_1, 0), (self.blocks_tagged_stream_mux_0, 0))
        self.connect((self.pdu_pdu_to_tagged_stream_0_1_0, 0), (self.blocks_tagged_stream_mux_0_0, 0))
        self.connect((self.pdu_pdu_to_tagged_stream_0_2, 0), (self.blocks_tagged_stream_mux_0_0, 1))
        self.connect((self.uhd_usrp_source_0, 0), (self.filter_fft_rrc_filter_0_0, 0))
        self.connect((self.uhd_usrp_source_1, 0), (self.filter_fft_rrc_filter_0, 0))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "TwoRadioTest")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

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
        self.set_hdrFormat1(digital.header_format_default(self.accessKey1, self.thresh))
        self.set_hdrFormat2(digital.header_format_default(self.accessKey2, self.thresh))

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.set_channelFilter(firdes.complex_band_pass(1.0, self.samp_rate, -10e3, 10e3, 2e3, window.WIN_HAMMING, 6.76))
        self.digital_costas_loop_cc_0.set_loop_bandwidth((5*self.fDiffMax2*self.RRC_Dec/self.samp_rate))
        self.digital_costas_loop_cc_0_0.set_loop_bandwidth((5*self.fDiffMax1*self.RRC_Dec/self.samp_rate))
        self.filter_fft_rrc_filter_0.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.excess_BW, (11*self.sps)))
        self.filter_fft_rrc_filter_0_0.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.excess_BW, (11*self.sps)))
        self.uhd_usrp_sink_0.set_samp_rate(self.samp_rate)
        self.uhd_usrp_sink_1.set_samp_rate(self.samp_rate)
        self.uhd_usrp_source_0.set_samp_rate(self.samp_rate)
        self.uhd_usrp_source_1.set_samp_rate(self.samp_rate)

    def get_radioFreqError(self):
        return self.radioFreqError

    def set_radioFreqError(self, radioFreqError):
        self.radioFreqError = radioFreqError
        self.set_fDiffMax1((2*self.radioFreqError+self.v/self.c)*self.freq1)
        self.set_fDiffMax2((2*self.radioFreqError+self.v/self.c)*self.freq2)

    def get_freq2(self):
        return self.freq2

    def set_freq2(self, freq2):
        self.freq2 = freq2
        self.set_fDiffMax2((2*self.radioFreqError+self.v/self.c)*self.freq2)
        self.uhd_usrp_sink_1.set_center_freq(self.freq2, 0)
        self.uhd_usrp_source_1.set_center_freq(self.freq2, 0)

    def get_freq1(self):
        return self.freq1

    def set_freq1(self, freq1):
        self.freq1 = freq1
        self.set_fDiffMax1((2*self.radioFreqError+self.v/self.c)*self.freq1)
        self.uhd_usrp_sink_0.set_center_freq(self.freq1, 0)
        self.uhd_usrp_source_0.set_center_freq(self.freq1, 0)

    def get_c(self):
        return self.c

    def set_c(self, c):
        self.c = c
        self.set_fDiffMax1((2*self.radioFreqError+self.v/self.c)*self.freq1)
        self.set_fDiffMax2((2*self.radioFreqError+self.v/self.c)*self.freq2)

    def get_accessKey2(self):
        return self.accessKey2

    def set_accessKey2(self, accessKey2):
        self.accessKey2 = accessKey2
        self.set_hdrFormat2(digital.header_format_default(self.accessKey2, self.thresh))

    def get_accessKey1(self):
        return self.accessKey1

    def set_accessKey1(self, accessKey1):
        self.accessKey1 = accessKey1
        self.set_hdrFormat1(digital.header_format_default(self.accessKey1, self.thresh))

    def get_sps(self):
        return self.sps

    def set_sps(self, sps):
        self.sps = sps
        self.digital_symbol_sync_xx_0.set_sps((self.sps/self.RRC_Dec))
        self.digital_symbol_sync_xx_0_0.set_sps((self.sps/self.RRC_Dec))
        self.filter_fft_rrc_filter_0.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.excess_BW, (11*self.sps)))
        self.filter_fft_rrc_filter_0_0.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.excess_BW, (11*self.sps)))

    def get_sendGain(self):
        return self.sendGain

    def set_sendGain(self, sendGain):
        self.sendGain = sendGain
        self.uhd_usrp_sink_0.set_normalized_gain(self.sendGain, 0)
        self.uhd_usrp_sink_1.set_normalized_gain(self.sendGain, 0)

    def get_qpsk(self):
        return self.qpsk

    def set_qpsk(self, qpsk):
        self.qpsk = qpsk
        self.digital_constellation_decoder_cb_0.set_constellation(self.qpsk)
        self.digital_constellation_decoder_cb_0_0.set_constellation(self.qpsk)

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
        self.digital_costas_loop_cc_0.set_loop_bandwidth((5*self.fDiffMax2*self.RRC_Dec/self.samp_rate))

    def get_fDiffMax1(self):
        return self.fDiffMax1

    def set_fDiffMax1(self, fDiffMax1):
        self.fDiffMax1 = fDiffMax1
        self.digital_costas_loop_cc_0_0.set_loop_bandwidth((5*self.fDiffMax1*self.RRC_Dec/self.samp_rate))

    def get_excess_BW(self):
        return self.excess_BW

    def set_excess_BW(self, excess_BW):
        self.excess_BW = excess_BW
        self.filter_fft_rrc_filter_0.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.excess_BW, (11*self.sps)))
        self.filter_fft_rrc_filter_0_0.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.excess_BW, (11*self.sps)))

    def get_channelFilter(self):
        return self.channelFilter

    def set_channelFilter(self, channelFilter):
        self.channelFilter = channelFilter

    def get_RRC_Dec(self):
        return self.RRC_Dec

    def set_RRC_Dec(self, RRC_Dec):
        self.RRC_Dec = RRC_Dec
        self.digital_costas_loop_cc_0.set_loop_bandwidth((5*self.fDiffMax2*self.RRC_Dec/self.samp_rate))
        self.digital_costas_loop_cc_0_0.set_loop_bandwidth((5*self.fDiffMax1*self.RRC_Dec/self.samp_rate))
        self.digital_symbol_sync_xx_0.set_loop_bandwidth((0.045*self.RRC_Dec))
        self.digital_symbol_sync_xx_0.set_sps((self.sps/self.RRC_Dec))
        self.digital_symbol_sync_xx_0_0.set_loop_bandwidth((0.045*self.RRC_Dec))
        self.digital_symbol_sync_xx_0_0.set_sps((self.sps/self.RRC_Dec))




def main(top_block_cls=TwoRadioTest, options=None):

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
