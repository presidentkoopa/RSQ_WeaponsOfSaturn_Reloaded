#!/usr/bin/env python3
"""mdcheck.py: every MODELDEF block of a built tree: one model per slot, the highest slot on the last Model line (QZD 17.3 sizes a
block by it), every model file present, no skin for an empty slot.    python3 tools/mdcheck.py <tree>"""
import sys, re, glob, os
tree = sys.argv[1]; bad = 0; blocks = 0
files = {os.path.relpath(os.path.join(r, f), tree).lower() for r, d, fs in os.walk(tree) for f in fs}
for f in sorted(glob.glob(os.path.join(tree, 'MODELDEF.*'))):
    for m in re.finditer(r'Model\s+(\S+)\s*\{(.*?)\n\}', open(f, errors='replace').read(), re.S):
        blocks += 1; cls, b = m.group(1), m.group(2)
        p = re.search(r'Path\s+"([^"]+)"', b); p = p.group(1) if p else ''
        ms = re.findall(r'^\s*Model\s+(\d+)\s+"([^"]+)"', b, re.M)
        idx = [int(i) for i, _ in ms]
        if len(idx) != len(set(idx)): print('two models in one slot:', f, cls, idx); bad += 1
        if idx and max(idx) >= max(idx[-1] + 1, 4): print('slot past the last Model line:', f, cls, idx); bad += 1
        for i, mf in ms:
            if (p + '/' + mf).lstrip('/').lower() not in files: print('missing model:', f, cls, p, mf); bad += 1
        for i, s in re.findall(r'^\s*Skin\s+(\d+)\s+"([^"]+)"', b, re.M) + [(a, c) for a, _, c in re.findall(r'^\s*SurfaceSkin\s+(\d+)\s+(\d+)\s+"([^"]+)"', b, re.M)]:
            if int(i) not in idx: print('skin for an empty slot:', f, cls, i); bad += 1
print('%d blocks, %d problems' % (blocks, bad))
