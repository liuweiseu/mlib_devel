from .dsp_block import DSPBlock


class rfdc_rts_if(DSPBlock):
    # The bus_create / bus_expand that the Simulink rfdc block holds between
    # its ADC real-time status (RTS) bus ports and the 1-bit RTS signals of
    # the jasper rfdc yellow block (xps_library/add_rts_ports.m). Added by
    # the frontend (see xps_frontend/rfdc.py), not placed by the user.
    # Combinational. Per tile T (params rts_tiles, adcT_rts_out_sigs,
    # adcT_rts_in_sigs: the signal names in bus order, MSB first):
    #   adcT_rts_out = {yb_<out signal 1>, ..., yb_<out signal N>}
    #   yb_<in signal k> = adcT_rts_in[M-k]
    # An adcT_rts_in with no link is tied to 0.

    def initialize(self):
        self.tiles = []
        for name in str(self.rts_tiles).split():
            t = int(name.lstrip('t'))
            outs = str(getattr(self, 'adc%d_rts_out_sigs' % t)).split()
            ins = str(getattr(self, 'adc%d_rts_in_sigs' % t)).split()
            self.tiles.append((t, outs, ins))

    def _connected(self, port):
        sig = self.fullname + '_' + port
        return any(link['dst_blk_name'] == self.unique_name and link['dst_port_name'] == sig
                   for link in self.link_info)

    def modify_top(self, top):
        # the yellow-block-side signals are parent ports (links to / from rfdc)
        self._populate_parent_ports(top)
        f = self.fullname
        for t, outs, ins in self.tiles:
            bus_out = '%s_adc%d_rts_out' % (f, t)
            bus_in = '%s_adc%d_rts_in' % (f, t)
            top.add_signal(bus_out, width=len(outs))
            top.add_signal(bus_in, width=len(ins))
            for s in outs + ins:
                top.add_signal('%s_yb_%s' % (f, s), width=1)
            top.assign_signal(bus_out, '{%s}' % ', '.join('%s_yb_%s' % (f, s) for s in outs))
            if not self._connected('adc%d_rts_in' % t):
                top.assign_signal(bus_in, "%d'd0" % len(ins))
            for k, s in enumerate(ins):
                top.assign_signal('%s_yb_%s' % (f, s), '%s[%d]' % (bus_in, len(ins) - 1 - k))
