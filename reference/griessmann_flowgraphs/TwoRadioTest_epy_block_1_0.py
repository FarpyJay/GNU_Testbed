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
            name='UTF-8 to Byte',   # will show up in GRC
            in_sig=None,
            out_sig=None
        )
        # if an attribute with the same name as a parameter is found,
        # a callback is registered (properties work, too).
        self.strInPortName = 'strIn'
        self.byteOutPortName = 'byteOut'
        self.message_port_register_in(pmt.intern(self.strInPortName))
        self.message_port_register_out(pmt.intern(self.byteOutPortName))
        self.set_msg_handler(pmt.intern(self.strInPortName), self.handle_msg)

    def handle_msg(self, msg):  # Let's see if chatgpt/Gemini knows what its talking about, I'm just so sick and tired of this horrid documentation.
        mess = pmt.to_python(msg)
        if isinstance(mess, str) and len(mess) > 0:
            try:
                utf8Val = mess.encode('utf-8', errors = 'ignore')
                dataVec = pmt.init_u8vector(len(utf8Val), list(utf8Val))
                meta = pmt.make_dict()
                pdu = pmt.cons(meta, dataVec)
                self.message_port_pub(pmt.intern(self.byteOutPortName), pdu)
            except Exception as e:
                gr.log.error(f"Error in UTF-8 to Byte: {str(e)}")
        else:
            pass
        return None
