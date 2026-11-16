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

    def __init__(self):  # only default arguments here
        """arguments to this function show up as parameters in GRC"""
        gr.basic_block.__init__(
            self,
            name='Byte to UTF-8 & Print',   # will show up in GRC
            in_sig=None,
            out_sig=None
        )
        # if an attribute with the same name as a parameter is found,
        # a callback is registered (properties work, too).
        self.byteInPortName = 'byteIn'
        # self.charOutPortName = 'charOut'
        self.message_port_register_in(pmt.intern(self.byteInPortName))
        # self.message_port_register_out(pmt.intern(self.charOutPortName))
        self.set_msg_handler(pmt.intern(self.byteInPortName), self.handle_msg)
        # self.byte = 0


    def handle_msg(self, msg):  # Let's see if chatgpt knows what its talking about, I'm just so sick and tired of this horrid documentation.
        if pmt.is_pair(msg):
            data = pmt.cdr(msg)
        else:
            data = msg

        if pmt.is_u8vector(data):
            try:
                data_bytes = pmt.u8vector_elements(data)
                s = bytes(data_bytes).decode('utf-8', errors='ignore')
                print(f"RX: {s}")
            except Exception as e:
                gr.log.error(f"Print Block Error: {str(e)}\n")
        else:
            print(f"Received non-u8vector message: {msg}")
        return None
