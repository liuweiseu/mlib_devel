class rfdc(object):
    # Scilab-frontend description of the xps:rfdc yellow block
    # (jasper_library/yellow_blocks/rfdc.py).
    #
    # ADC real-time status (RTS) ports, enabled by the 'ADCRTS' parameter:
    # as in Simulink (xps_library/add_rts_ports.m), the Xcos rfdc block has
    # one pair of bus ports per enabled ADC tile T,
    #     adc<T>_rts_out  output, one bit per status signal
    #     adc<T>_rts_in   input,  one bit per control signal
    # while the jasper yellow block has one 1-bit signal per status /
    # control signal. In Simulink the rfdc subsystem holds the bus_create /
    # bus_expand between the two, which ends up in the DSP IP; here the
    # frontend puts the dsp block dsp:rfdc_rts_if between them (see
    # utils/embedded_yellow.py).
    #
    # Bus order (first signal = most significant bit, as bus_create /
    # bus_expand in1 / out1): for each enabled slice, in slice order, the
    # signals below; then, on gen3 parts with ADC multi-tile sync
    # (t224_enable_mts), adc<T>_sync_out (out) / adc<T>_sysref_gate (in).
    #
    # Signal names follow rfdc.py: quad tile adc<T><a>_<sig>; dual tile
    # adc<T>_01_<sig> / adc<T>_23_<sig> for slice 0 / 1, except pl_event,
    # which stays adc<T><a>_pl_event.
    #
    # The RFSoC generation is not known here (the Xcos design has no
    # FPGA part); like block_guis/casper_xps/rfdc/mask.py it is gen 3, the
    # parts of the supported platforms (rfsoc4x2, rfsoc8x8).

    GEN = 3
    ADC_TILES = (224, 225, 226, 227)
    RTS_OUT = ['over_range', 'over_threshold1', 'over_threshold2', 'over_voltage']
    RTS_OUT_GEN3 = ['cm_over_voltage', 'cm_under_voltage']
    RTS_IN = ['pl_event', 'clear_or']
    RTS_IN_GEN3 = ['clear_ov']

    @staticmethod
    def _on(val):
        return str(val).strip().lower() in ('on', '1', 'true')

    @classmethod
    def adc_slices(cls, blk, tile):
        """(arch, enabled slices) of an ADC tile, inferred from the slice
        enables as rfdc.sci does: dual tile if any DT slice is on, else
        quad tile. No slices when the tile is off."""
        if not cls._on(blk.get('Tile%d_enable' % tile, 'off')):
            return 'DT', []
        dt = [a for a in range(2) if cls._on(blk.get('t%d_DT_adc%d_enable' % (tile, a), 'off'))]
        if dt:
            return 'DT', dt
        return 'QT', [a for a in range(4) if cls._on(blk.get('t%d_QT_adc%d_enable' % (tile, a), 'off'))]

    @classmethod
    def rts_signals(cls, blk):
        """[(T, out signals, in signals)] for each ADC tile with RTS ports,
        T = tile - 224, signals in bus order (MSB first)."""
        if not cls._on(blk.get('ADCRTS', 'off')):
            return []
        rts_o = cls.RTS_OUT + (cls.RTS_OUT_GEN3 if cls.GEN > 1 else [])
        rts_i = cls.RTS_IN + (cls.RTS_IN_GEN3 if cls.GEN > 1 else [])
        mts = cls.GEN > 1 and cls._on(blk.get('t224_enable_mts', 'off'))
        out = []
        for tile in cls.ADC_TILES:
            arch, slices = cls.adc_slices(blk, tile)
            if not slices:
                continue
            t = tile - 224
            outs, ins = [], []
            for a in slices:
                pair = 'adc%d_%s_' % (t, '01' if a == 0 else '23')
                single = 'adc%d%d_' % (t, a)
                outs += [(single if arch == 'QT' else pair) + s for s in rts_o]
                ins += [(single if arch == 'QT' or s == 'pl_event' else pair) + s for s in rts_i]
            if mts:
                outs.append('adc%d_sync_out' % t)
                ins.append('adc%d_sysref_gate' % t)
            out.append((t, outs, ins))
        return out

    @classmethod
    def dsp_interface(cls, blk):
        """The rfdc_rts_if between the RTS bus ports and the yellow block's
        1-bit RTS signals; None when ADCRTS is off."""
        tiles = cls.rts_signals(blk)
        if not tiles:
            return None
        ports, yb_ports, params = [], [], {}
        for t, outs, ins in tiles:
            ports += [('adc%d_rts_out' % t, 'out', len(outs)), ('adc%d_rts_in' % t, 'in', len(ins))]
            yb_ports += [(s, 'out', 1) for s in outs] + [(s, 'in', 1) for s in ins]
            params['adc%d_rts_out_sigs' % t] = ' '.join(outs)
            params['adc%d_rts_in_sigs' % t] = ' '.join(ins)
        params['rts_tiles'] = ' '.join('t%d' % t for t, _, _ in tiles)
        # always added, so that the yellow block's RTS inputs are driven (by 0
        # when the adc<T>_rts_in port is left open), as Simulink's unconnected
        # inport would
        return {'tag': 'dsp:rfdc_rts_if', 'params': params, 'ports': ports, 'yb_ports': yb_ports,
                'always': True}
