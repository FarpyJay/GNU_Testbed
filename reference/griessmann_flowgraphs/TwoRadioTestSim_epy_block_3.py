"""
Embedded Python Blocks:

Each time this file is saved, GRC will instantiate the first class it finds
to get ports and parameters of your block. The arguments to __init__  will
be the parameters. All of them are required to have default values!
"""

import numpy as np
from gnuradio import gr
import pmt


class blk(gr.basic_block):  # other base classes are basic_block, decim_block, interp_block
    """Embedded Python Block example - a simple multiply const"""

    def __init__(self, vector="0"):  # only default arguments here
        """arguments to this function show up as parameters in GRC"""
        gr.basic_block.__init__(
            self,
            name='Append Preamble',   # will show up in GRC
            in_sig=None,
            out_sig=None

        )
        # if an attribute with the same name as a parameter is found,
        # a callback is registered (properties work, too).
        self.vector = bytes(np.packbits(np.array([int(b) for b in vector], dtype=np.uint8)))
        self.PDUInPN = 'msgIn'
        self.PDUOutPN = 'msgOut'
        self.message_port_register_in(pmt.intern(self.PDUInPN))
        self.message_port_register_out(pmt.intern(self.PDUOutPN))
        self.set_msg_handler(pmt.intern(self.PDUInPN), self.handle_msg)

    def handle_msg(self, msg):
        if pmt.is_pair(msg):
            meta = pmt.car(msg)
            data = pmt.cdr(msg)
        else:
            data = msg
            meta = pmt.make_dict()

        if pmt.is_u8vector(data):
            try:
                orig = bytes(pmt.u8vector_elements(data))
                byte8Val = self.vector + orig
                dataVec = pmt.init_u8vector(len(byte8Val), list(byte8Val))
                self.message_port_pub(pmt.intern(self.PDUOutPN), pmt.cons(meta, dataVec))
            except Exception as e:
                gr.log.error(f"Error could not append preamble: {str(e)}")
        else:
            pass
        return None
