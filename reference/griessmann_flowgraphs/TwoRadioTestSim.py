#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: Two Radio Test Simulation
# Author: griessdm
# Description: Can this work in simulation?
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from PyQt5 import QtCore
from gnuradio import blocks
from gnuradio import digital
from gnuradio import fec
from gnuradio import gr
from gnuradio.filter import firdes
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import gr, pdu
import TwoRadioTestSim_epy_block_0 as epy_block_0  # embedded python block
import TwoRadioTestSim_epy_block_0_0 as epy_block_0_0  # embedded python block
import TwoRadioTestSim_epy_block_1 as epy_block_1  # embedded python block
import TwoRadioTestSim_epy_block_2 as epy_block_2  # embedded python block
import sip
import threading



class TwoRadioTestSim(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "Two Radio Test Simulation", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("Two Radio Test Simulation")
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

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "TwoRadioTestSim")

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
        self.thresh = thresh = 6
        self.radioFreqError = radioFreqError = 2.5e-6
        self.mapping = mapping = [0, 1, 3, 2]
        self.freq2 = freq2 = 2.4*10**9+5*10**6
        self.freq1 = freq1 = 2.4*10**9
        self.c = c = 3e8
        self.windowTaps = windowTaps = window.blackman_harris(256)
        self.variable_cc_encoder_def_0 = variable_cc_encoder_def_0 = fec.cc_encoder_make(16384,7, 2, [79,109], 0, fec.CC_TERMINATED, True)
        self.variable_cc_decoder_def_0 = variable_cc_decoder_def_0 = fec.cc_decoder.make(16384,7, 2, [79,109], 0, (-1), fec.CC_TERMINATED, False)
        self.squelch = squelch = -30
        self.sps = sps = 8
        self.sendGain = sendGain = 0.5
        self.samp_rate = samp_rate = 3.2*10**6
        self.qpsk = qpsk = digital.constellation_rect([-1-1j, -1+1j, 1+1j, 1-1j], mapping,
        4, 2, 2, 1, 1).base()
        self.qpsk.gen_soft_dec_lut(8)
        self.hdrFormat2 = hdrFormat2 = digital.header_format_default('11000001110010110000100100100011',thresh, 1)
        self.hdrFormat1 = hdrFormat1 = digital.header_format_default('11000111110010110000100100100011',thresh, 1)
        self.fDiffMax2 = fDiffMax2 = (2*radioFreqError+v/c)*freq2
        self.fDiffMax1 = fDiffMax1 = (2*radioFreqError+v/c)*freq1
        self.excess_BW = excess_BW = 0.35
        self.accessKey2 = accessKey2 = "11000001110010110000100100100011"
        self.accessKey1 = accessKey1 = "11000111110010110000100100100011"

        ##################################################
        # Blocks
        ##################################################

        self._squelch_range = qtgui.Range(-100, 0, 1, -30, 200)
        self._squelch_win = qtgui.RangeWidget(self._squelch_range, self.set_squelch, "'squelch'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._squelch_win)
        self._sendGain_range = qtgui.Range(0, 1, 0.01, 0.5, 200)
        self._sendGain_win = qtgui.RangeWidget(self._sendGain_range, self.set_sendGain, "'sendGain'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._sendGain_win)
        self.qtgui_edit_box_msg_0 = qtgui.edit_box_msg(qtgui.STRING, "Hi", 'Input Message Radio 2', False, False, '', None)
        self._qtgui_edit_box_msg_0_win = sip.wrapinstance(self.qtgui_edit_box_msg_0.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._qtgui_edit_box_msg_0_win)
        self.pdu_tagged_stream_to_pdu_0_0 = pdu.tagged_stream_to_pdu(gr.types.byte_t, "packet_len")
        self.pdu_tagged_stream_to_pdu_0_0.set_max_output_buffer((10**6))
        self.pdu_pdu_to_tagged_stream_0_1 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self.pdu_pdu_to_tagged_stream_0 = pdu.pdu_to_tagged_stream(gr.types.byte_t, 'packet_len')
        self._freq2_range = qtgui.Range(2.4*10**9,  2.4835*10**9, 5*10**3, 2.4*10**9+5*10**6, 200)
        self._freq2_win = qtgui.RangeWidget(self._freq2_range, self.set_freq2, "'freq2'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._freq2_win)
        self._freq1_range = qtgui.Range(2.4*10**9,  2.4835*10**9, 5*10**3, 2.4*10**9, 200)
        self._freq1_win = qtgui.RangeWidget(self._freq1_range, self.set_freq1, "'freq1'", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._freq1_win)
        self.fec_tagged_decoder_0 = fec.tagged_decoder(variable_cc_decoder_def_0, gr.sizeof_float, gr.sizeof_char,  "packet_len", 2048)
        self.fec_async_encoder_0 = fec.async_encoder(variable_cc_encoder_def_0, True, True, True, 2048)
        self.epy_block_2 = epy_block_2.blk()
        self.epy_block_1 = epy_block_1.blk()
        self.epy_block_0_0 = epy_block_0_0.blk()
        self.epy_block_0 = epy_block_0.blk()
        self.digital_protocol_formatter_async_0 = digital.protocol_formatter_async(hdrFormat2)
        self.digital_map_bb_0_0_0 = digital.map_bb(mapping)
        self.digital_crc_check_0 = digital.crc_check(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, True, 0)
        self.digital_crc_append_0 = digital.crc_append(32, 0x4C11DB7, 0xFFFFFFFF, 0xFFFFFFFF, True, True, False, 0)
        self.digital_correlate_access_code_xx_ts_0 = digital.correlate_access_code_ff_ts(accessKey2,
          thresh, "packet_len")
        self.digital_constellation_soft_decoder_cf_0 = digital.constellation_soft_decoder_cf(qpsk, -1)
        self.digital_constellation_encoder_bc_0 = digital.constellation_encoder_bc(qpsk)
        self.blocks_throttle2_0_0 = blocks.throttle( gr.sizeof_gr_complex*1, (samp_rate/sps), True, 0 if "auto" == "auto" else max( int(float(0.1) * (samp_rate/sps)) if "auto" == "time" else int(0.1), 1) )
        self.blocks_tagged_stream_mux_0 = blocks.tagged_stream_mux(gr.sizeof_char*1, 'packet_len', 0)
        self.blocks_tag_gate_0 = blocks.tag_gate(gr.sizeof_gr_complex * 1, False)
        self.blocks_tag_gate_0.set_single_key("")
        self.blocks_tag_debug_2 = blocks.tag_debug(gr.sizeof_char*1, 'Byte me!', "")
        self.blocks_tag_debug_2.set_display(True)
        self.blocks_tag_debug_1 = blocks.tag_debug(gr.sizeof_float*1, 'Correlated Problem', "")
        self.blocks_tag_debug_1.set_display(True)
        self.blocks_repack_bits_bb_1 = blocks.repack_bits_bb(1, 8, "packet_len", False, gr.GR_MSB_FIRST)
        self.blocks_repack_bits_bb_0 = blocks.repack_bits_bb(8, 2, "packet_len", False, gr.GR_MSB_FIRST)


        ##################################################
        # Connections
        ##################################################
        self.msg_connect((self.digital_crc_append_0, 'out'), (self.fec_async_encoder_0, 'in'))
        self.msg_connect((self.digital_crc_check_0, 'ok'), (self.epy_block_0, 'byteIn'))
        self.msg_connect((self.digital_crc_check_0, 'fail'), (self.epy_block_2, 'byteIn'))
        self.msg_connect((self.digital_protocol_formatter_async_0, 'payload'), (self.pdu_pdu_to_tagged_stream_0, 'pdus'))
        self.msg_connect((self.digital_protocol_formatter_async_0, 'header'), (self.pdu_pdu_to_tagged_stream_0_1, 'pdus'))
        self.msg_connect((self.epy_block_1, 'byteOut'), (self.digital_crc_append_0, 'in'))
        self.msg_connect((self.epy_block_1, 'byteOut'), (self.epy_block_0_0, 'byteIn'))
        self.msg_connect((self.fec_async_encoder_0, 'out'), (self.digital_protocol_formatter_async_0, 'in'))
        self.msg_connect((self.pdu_tagged_stream_to_pdu_0_0, 'pdus'), (self.digital_crc_check_0, 'in'))
        self.msg_connect((self.qtgui_edit_box_msg_0, 'msg'), (self.epy_block_1, 'strIn'))
        self.connect((self.blocks_repack_bits_bb_0, 0), (self.digital_map_bb_0_0_0, 0))
        self.connect((self.blocks_repack_bits_bb_1, 0), (self.pdu_tagged_stream_to_pdu_0_0, 0))
        self.connect((self.blocks_tag_gate_0, 0), (self.blocks_throttle2_0_0, 0))
        self.connect((self.blocks_tagged_stream_mux_0, 0), (self.blocks_repack_bits_bb_0, 0))
        self.connect((self.blocks_throttle2_0_0, 0), (self.digital_constellation_soft_decoder_cf_0, 0))
        self.connect((self.digital_constellation_encoder_bc_0, 0), (self.blocks_tag_gate_0, 0))
        self.connect((self.digital_constellation_soft_decoder_cf_0, 0), (self.digital_correlate_access_code_xx_ts_0, 0))
        self.connect((self.digital_correlate_access_code_xx_ts_0, 0), (self.blocks_tag_debug_1, 0))
        self.connect((self.digital_correlate_access_code_xx_ts_0, 0), (self.fec_tagged_decoder_0, 0))
        self.connect((self.digital_map_bb_0_0_0, 0), (self.digital_constellation_encoder_bc_0, 0))
        self.connect((self.fec_tagged_decoder_0, 0), (self.blocks_repack_bits_bb_1, 0))
        self.connect((self.pdu_pdu_to_tagged_stream_0, 0), (self.blocks_tag_debug_2, 0))
        self.connect((self.pdu_pdu_to_tagged_stream_0, 0), (self.blocks_tagged_stream_mux_0, 1))
        self.connect((self.pdu_pdu_to_tagged_stream_0_1, 0), (self.blocks_tagged_stream_mux_0, 0))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "TwoRadioTestSim")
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

    def get_variable_cc_encoder_def_0(self):
        return self.variable_cc_encoder_def_0

    def set_variable_cc_encoder_def_0(self, variable_cc_encoder_def_0):
        self.variable_cc_encoder_def_0 = variable_cc_encoder_def_0

    def get_variable_cc_decoder_def_0(self):
        return self.variable_cc_decoder_def_0

    def set_variable_cc_decoder_def_0(self, variable_cc_decoder_def_0):
        self.variable_cc_decoder_def_0 = variable_cc_decoder_def_0

    def get_squelch(self):
        return self.squelch

    def set_squelch(self, squelch):
        self.squelch = squelch

    def get_sps(self):
        return self.sps

    def set_sps(self, sps):
        self.sps = sps
        self.blocks_throttle2_0_0.set_sample_rate((self.samp_rate/self.sps))

    def get_sendGain(self):
        return self.sendGain

    def set_sendGain(self, sendGain):
        self.sendGain = sendGain

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.blocks_throttle2_0_0.set_sample_rate((self.samp_rate/self.sps))

    def get_qpsk(self):
        return self.qpsk

    def set_qpsk(self, qpsk):
        self.qpsk = qpsk
        self.digital_constellation_encoder_bc_0.set_constellation(self.qpsk)
        self.digital_constellation_soft_decoder_cf_0.set_constellation(self.qpsk)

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

    def get_excess_BW(self):
        return self.excess_BW

    def set_excess_BW(self, excess_BW):
        self.excess_BW = excess_BW

    def get_accessKey2(self):
        return self.accessKey2

    def set_accessKey2(self, accessKey2):
        self.accessKey2 = accessKey2

    def get_accessKey1(self):
        return self.accessKey1

    def set_accessKey1(self, accessKey1):
        self.accessKey1 = accessKey1




def main(top_block_cls=TwoRadioTestSim, options=None):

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
