#!/usr/bin/env python3
"""gunlook_only.py: the Gun Look step of tools/build.py alone, on an already built tree (2026-12-17). Use it when only
tools/gunlook_cfg.py or tools/gunlook.py changed: build.py starts by clearing out/tree and needs the parent mod's files
(RSQGW_INPUTS), which this step does not. A tree from a released pk3 works too (unpack it with Python's zipfile: the models
are LZMA). Undoes the previous Gun Look pass recorded in the tree, then samples, slots, orders and writes the table.
    python3 tools/gunlook_only.py <tree>"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, 'lib')]
import gunlook
tree = sys.argv[1]
note = lambda s: print(s, flush=True)
gst = gunlook.run(tree, note); pr = gunlook.slots(tree, gst, note); gunlook.model_order(tree, note); gunlook.zscript(tree, gst, pr, note)
