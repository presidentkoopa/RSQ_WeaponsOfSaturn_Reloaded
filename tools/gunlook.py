#!/usr/bin/env python3
"""gunlook.py: GUN LOOK (owner 2026-12-16: the cube look as a menu option in every set, Cube by default, maximum detail).

Every gun mesh of the pack (BD22 VR's, animated MD3s) gets a CUBE TWIN, drawn in its place while Gun Look is Cube:
  - the shape is our own model of the gun, sampled into cubes (Voxel CubeKit's forge model: full one-colour blocks joined
    into whole cubes), Q_CM a quarter cube;
  - the colours are GNRC's own art for that gun: each cube takes the nearest colour (Lab) of the gun's pickup voxel in the
    GNRC voxel pack (VOX below);
  - every surface stays its own surface, in the same order, so every part (magazine, slide, bolt, pump, barrels, the held
    round) moves and hides exactly as before: the BD22 meshes animate as rigid surfaces (measured: worst residual 0.035
    units), so each surface's cubes follow its own rigid move frame by frame (Kabsch fit of the surface's own vertices).
    A surface that does not move rigidly is kept as it is.
The twin lies where the original lies and moves as it moves, so the reload system's numbers (rsr / rsb / rsp rows) hold for
both looks unchanged: they are the same measurements (gunlook.json records the per-surface bounds of both).

HOW IT IS DRAWN (no MODELDEF block is duplicated): QuestZDoom 17.3's A_ChangeModel swaps a model SLOT per actor, and the
hidden parts are per-surface skins in the blocks (rsr_clear), so the skins must stay MODELDEF's own:
  - each gun mesh gets its own model slot in every block that draws it (SLOTS), so one override never reaches another mesh
    drawn by the same actor (RSQ_Hands draws every gun's magazine);
  - the twin draws with the gun's own texture name: GNRC's colours are added under the texture as a strip of 4x4 cells,
    and the original mesh's texture coordinates are scaled to keep reading the original part (t * H / (H + strip));
  - zscript/gnrc/gunlook.zs (RSQGW_GunLook) sets or clears the model override per actor and slot when the player's Gun Look
    (rsqgw_gun_look) differs from what that actor wears.
    python3 tools/gunlook.py <tree>      (idempotent: gunlook.json in the tree records what was done)"""
import os, sys, re, json, math, glob, struct, shutil, pickle, tempfile, gc
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
HUB = os.environ.get('RSQ_UBQ', '/home/claude/rsq_ubqseries')
CK = os.environ.get('CUBEKIT', '/home/claude/blender-cubekit')
sys.path[:0] = [CK, os.path.join(HUB, 'FlashFlare', 'tools'), '/home/claude/presidentkoopa/rsq_brutaldoom_reloaded/tools/rsm_nades']
import forge, forge_sprite, md3io, kvx
forge.NOISE = 0.0

Q_CM = 0.2		# a quarter cube, cm
TMP = tempfile.mkdtemp(prefix='gunlook_')
# THE SET'S OWN TABLE (tools/gunlook_cfg.py): GUNS = {mesh (tree path): (real length cm, palette source in the tree: a
# voxel (.kvx / .dat) or a pickup sprite (.png))}, PREFIX (the set's class and cvar prefix), ZDIR (its zscript folder)
sys.path.insert(0, HERE)
from gunlook_cfg import GUNS, PREFIX, ZDIR
CUBE_DIR = 'models/%s/cube' % PREFIX.lower()
STATE = CUBE_DIR + '/gunlook.json'
# a twin's vertex records (faces x 4 x animation frames): an animated MD3 stores every vertex in every frame, so a twin
# over this is rebuilt with larger cubes (decided 2026-12-17: the whole set at 2 mm came to 100 million records)
BUDGET = 1500000
RIGID_TOL = 0.06		# units: a surface whose frames fit its first frame this well moves rigidly


# ------------------------------------------------------------------------------------------------ md3 out (all frames)
def write_md3(path, src, surfs):
    """surfs: name, shaders (raw 68-byte list), tris, st, xyz (F, V, 3), nrm (F, V) int16. Frames' names, origins and the
    tags are the source file's own (src: md3io.read dict plus its path)."""
    d = open(src['path'], 'rb').read()
    ident, ver, name, flags, nF, nT, nS, nSk, oF, oT, oS, oE = struct.unpack_from('<4si64s' + 'i' * 9, d, 0)
    tags = d[oT:oT + nF * nT * 112]
    frames = b''
    for f in range(nF):
        allv = np.concatenate([s['xyz'][f] for s in surfs]); mn = allv.min(0); mx = allv.max(0)
        fr = src['frames'][f]; org = fr['origin']; rad = float(np.linalg.norm(allv - np.array(org), axis=1).max())
        frames += struct.pack('<3f3f3ff16s', *mn, *mx, *org, rad, fr['name'][:16])
    blobs = []
    for s in surfs:
        V = s['xyz'].shape[1]; T = len(s['tris']); sh = b''.join(x.ljust(68, b'\0')[:68] for x in s['shaders']) or b'\0' * 68
        nsh = max(1, len(s['shaders']))
        oTri = 108; oSh = oTri + T * 12; oST = oSh + 68 * nsh; oXyz = oST + V * 8; oEndS = oXyz + nF * V * 8
        q = np.round(np.asarray(s['xyz']) * 64.0)
        if np.abs(q).max() >= 32767: raise SystemExit('%s: outside the MD3 range' % path)
        raw = np.zeros((nF, V, 4), dtype='<i2'); raw[:, :, :3] = q.astype('<i2'); raw[:, :, 3] = s['nrm']
        b = struct.pack('<4s64s' + 'i' * 10, b'IDP3', s['name'].ljust(64, b'\0')[:64], s.get('flags', 0), nF, nsh, V, T, oTri, oSh, oST, oXyz, oEndS)
        b += np.asarray(s['tris'], dtype='<i4').tobytes() + sh + np.asarray(s['st'], dtype='<f4').tobytes() + raw.tobytes()
        blobs.append(b)
    oF2 = 108; oT2 = oF2 + len(frames); oS2 = oT2 + len(tags); body = b''.join(blobs); oE2 = oS2 + len(body)
    h = struct.pack('<4si64s' + 'i' * 9, b'IDP3', 15, name, flags, nF, nT, len(surfs), 0, oF2, oT2, oS2, oE2)
    open(path, 'wb').write(h + frames + tags + body)


def enc(n):
    x, y, z = n
    lat = int(round(math.atan2(y, x) * 255 / (2 * math.pi))) & 255 if (abs(x) > 1e-6 or abs(y) > 1e-6) else 0
    lng = int(round(math.acos(max(-1, min(1, z))) * 255 / (2 * math.pi))) & 255
    return np.int16(np.uint16((lng << 8) | lat).view(np.int16))


def greedy(F):
    """Greedy meshing: on each plane, the faces of one colour merged into as few rectangles as cover them. Same look, far
    fewer faces (forge's faces are axis-aligned squares on the quarter grid). Returns (corners, dir, rgb)."""
    groups = {}
    for part, corners, d, rgb in F:
        C = np.round(np.array(corners) * 4).astype(int); ax = int(np.argmax(np.abs(d))); sg = 1 if d[ax] > 0 else -1
        u, v = [i for i in range(3) if i != ax]
        lo = C.min(0); hi = C.max(0)
        g = groups.setdefault((ax, sg, int(C[0][ax]), tuple(int(x) for x in rgb)), set())
        for a in range(lo[u], hi[u]):
            for b in range(lo[v], hi[v]): g.add((a, b))
    out = []
    for (ax, sg, w, rgb), cells in groups.items():
        u, v = [i for i in range(3) if i != ax]
        left = set(cells)
        for (a, b) in sorted(cells):
            if (a, b) not in left: continue
            # grow along v, then along u while the whole column is there
            b1 = b
            while (a, b1 + 1) in left: b1 += 1
            a1 = a
            while all((a1 + 1, y) in left for y in range(b, b1 + 1)): a1 += 1
            for x in range(a, a1 + 1):
                for y in range(b, b1 + 1): left.discard((x, y))
            def P(x, y):
                q = [0, 0, 0]; q[ax] = w; q[u] = x; q[v] = y; return np.array(q, float) / 4.0
            d = [0, 0, 0]; d[ax] = sg
            out.append(([P(a, b), P(a1 + 1, b), P(a1 + 1, b1 + 1), P(a, b1 + 1)], tuple(d), rgb))
    return out


def affine(A, B):
    """the 3x3 move and slide that best takes points A to points B: a rigid part's own move, and also a part that hides by
    shrinking to a point (the grenade's pin ring and button), which no rigid fit follows"""
    M = np.linalg.lstsq(np.c_[A, np.ones(len(A))], B, rcond=None)[0]
    return M[:3].T, M[3]


def part_rest(X, r):
    """the frame a surface is laid out in: the mesh's rest frame, unless the surface is shrunk (hidden) there; then its largest"""
    ext = [np.ptp(X[k], 0).max() for k in range(len(X))]
    return r if ext[r] >= 0.9 * max(ext) else int(np.argmax(ext))


def kabsch(A, B):
    ca, cb = A.mean(0), B.mean(0); H = (A - ca).T @ (B - cb); U, S, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T)); R = Vt.T @ np.diag([1, 1, d]) @ U.T
    return R, cb - R @ ca


# ------------------------------------------------------------------------------------------------ colours
def lab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.9505, 1.0, 1.089]); f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


class Pal:
    def __init__(self, cols):
        self.rgb = sorted(set(cols)); self.lab = lab(self.rgb); self.memo = {}
    def to(self, c):
        c = tuple(int(v) for v in c[:3])
        if c not in self.memo: self.memo[c] = self.rgb[int(((self.lab - lab(c)) ** 2).sum(1).argmin())]
        return self.memo[c]


def palette_from(path):
    if path.lower().endswith('.png'):
        return [c[:3] for c in Image.open(path).convert('RGBA').getdata() if c[3] >= 128]
    return voxel_colours(path)


def voxel_colours(path):
    k = kvx.Kvx.read(path)
    return [tuple(min(255, v * 4) for v in k.pal[c]) for c in set(k.vox.values())]


def rest_frame(m):
    """the frame the cubes are laid out in: the one where the mesh's largest surface lies most nearly along x (the gun's
    length), so the cube grid runs along the gun in its usual poses, not across it"""
    big = max(m['surfs'], key=lambda s: len(s['tris']))
    best, bf = -1.0, 0
    for f in range(len(big['xyz'])):
        V = np.asarray(big['xyz'][f]); V = V - V.mean(0); w, vec = np.linalg.eigh(V.T @ V); ax = vec[:, -1]
        a = abs(ax[0])
        if a > best + 1e-6: best, bf = a, f
    return bf


def sample_mesh(m, q, imgs, pal, reg, glass=()):
    """every surface of the mesh in cubes of q units: (surfaces out, faces)"""
    surfs_out = []; total = 0; r = rest_frame(m); arrs = [np.asarray(im, dtype=float) for im in imgs]
    for si, s in enumerate(m['surfs']):
        X = np.asarray(s['xyz']); rs = part_rest(X, r)
        rigid = len(X[rs]) >= 4 and all(np.abs(X[rs] @ L.T + t - X[k]).max() < RIGID_TOL for k in range(len(X)) for L, t in [affine(X[rs], X[k])])
        if not rigid or len(s["tris"]) == 0 or si in glass:
            surfs_out.append(dict(s, keep=True)); continue
        acc = {}
        st = np.asarray(s['st'])
        for tri in s['tris']:
            P = X[rs][tri]; U = st[tri]
            e = max(np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[0]), np.linalg.norm(P[2] - P[1]))
            n = max(1, int(math.ceil(e / (q * 0.3))))
            a = np.arange(n + 1); wa, wb = np.meshgrid(a, a, indexing='ij'); keep = (wa + wb) <= n
            wa = wa[keep] / n; wb = wb[keep] / n
            pts = P[0] + np.outer(wa, P[1] - P[0]) + np.outer(wb, P[2] - P[0])
            uvs = U[0] + np.outer(wa, U[1] - U[0]) + np.outer(wb, U[2] - U[0])
            cells = np.floor(pts / q).astype(int)
            cols = np.concatenate([A[(np.mod(uvs[:, 1], 1.0) * A.shape[0]).astype(int) % A.shape[0], (np.mod(uvs[:, 0], 1.0) * A.shape[1]).astype(int) % A.shape[1]] for A in arrs], 1)
            u, inv = np.unique(cells, axis=0, return_inverse=True); inv = inv.ravel()
            sums = np.zeros((len(u), cols.shape[1])); np.add.at(sums, inv, cols); cnt = np.bincount(inv)
            for i, c in enumerate(map(tuple, u)):
                if c in acc: acc[c][0] += sums[i]; acc[c][1] += cnt[i]
                else: acc[c] = [sums[i].copy(), int(cnt[i])]
        # each cube: the mean of every texel it covers, then the nearest of the parent's colours (no single-texel speckle)
        grid = {}
        for c, (sm, k) in acc.items():
            v = sm / k
            grid[c] = tuple(pal.to(v[4 * i:4 * i + 4]) if v[4 * i + 3] >= 128 else (0, 0, 0, 0) for i in range(len(imgs)))
        # one majority pass: a cube unlike four or more of its six neighbours, which agree, takes theirs
        maj = {}
        for (x, y, z), key in grid.items():
            nb = [grid.get(n) for n in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1))]
            nb = [v for v in nb if v is not None]
            if nb:
                best = max(set(nb), key=nb.count)
                if best != key and nb.count(best) >= 4: key = best
            maj[(x, y, z)] = key
        grid = maj
        if not grid: surfs_out.append(dict(s, keep=True)); continue
        # the inside, across (y), between the outside cells of each row: the nearest outside cell's colours
        rows = {}
        for (x, y, z) in grid: rows.setdefault((x, z), []).append(y)
        full = dict(grid)
        for (x, z), ys in rows.items():
            ys.sort()
            for y in range(ys[0], ys[-1] + 1):
                if (x, y, z) not in full: full[(x, y, z)] = grid[(x, min(ys, key=lambda v: abs(v - y)), z)]
        fm = forge.Model('gl')
        for (x, y, z), key in full.items():
            cid = reg.setdefault(key, len(reg))
            fm.put_q(x, y, z, (cid // 65536, (cid // 256) % 256, cid % 256), cid=1, part='s')
        forge_sprite.join_blocks(fm)
        F0 = fm.faces(); F = greedy(F0)
        xyz0 = []; cells = []; dirs = []; tris = []
        for corners, dvec, rgb in F:
            b = len(xyz0); cid = int(rgb[0]) * 65536 + int(rgb[1]) * 256 + int(rgb[2])
            for c in corners: xyz0.append(np.array(c) * 4 * q); cells.append(cid); dirs.append(np.array(dvec, float))
            a0, a1, a2 = (np.array(corners[k]) for k in (0, 1, 2))
            if np.dot(np.cross(a1 - a0, a2 - a0), dvec) > 0: tris += [(b, b + 2, b + 1), (b, b + 3, b + 2)]
            else: tris += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        xyz0 = np.array(xyz0); dirs = np.array(dirs)
        fx = []; fn = []
        for k in range(len(X)):
            L, t = affine(X[rs], X[k]); fx.append(xyz0 @ L.T + t)
            try: N = dirs @ np.linalg.inv(L)		# normals: the inverse transpose of the move
            except np.linalg.LinAlgError: N = dirs @ L.T	# squashed flat to hide: any normal will do
            fn.append([enc(v / (np.linalg.norm(v) or 1.0)) for v in N])
        surfs_out.append(dict(name=s['name'], flags=s['flags'], shaders=s['shaders'], tris=np.array(tris), cells=cells,
                              xyz=np.array(fx), nrm=np.array(fn, dtype='<i2'), faces=len(F)))
        total += len(F)
    return surfs_out, total, r


# ------------------------------------------------------------------------------------------------ the pass
def glass_of(tree):
    """(mesh, surface) pairs a block skins with a scope glass: kept as they are in the twin (rsq/scope_real.zs swaps the
    glass surface's skin to the scope's camera picture, which needs the surface's own texture coordinates)"""
    out = set()
    for f in glob.glob(os.path.join(tree, 'MODELDEF.*')):
        for m in re.finditer(r'Model\s+\S+\s*\{(.*?)\n\}', open(f).read(), re.S):
            b = m.group(1); p = re.search(r'Path\s+"([^"]+)"', b); p = p.group(1) if p else ''
            models = dict(re.findall(r'^\s*Model\s+(\d+)\s+"([^"]+)"', b, re.M))
            for i, surf, sk in re.findall(r'^\s*SurfaceSkin\s+(\d+)\s+(\d+)\s+"([^"]+)"', b, re.M):
                if 'scope_glass' in sk.lower() and i in models: out.add(((p + '/' + models[i]).lstrip('/'), int(surf)))
    return out


def textures_of(tree):
    """mesh -> the textures MODELDEF draws it with (its own: Skin / SurfaceSkin, never rsr_clear)"""
    use = {}
    for f in glob.glob(os.path.join(tree, 'MODELDEF.*')):
        for m in re.finditer(r'Model\s+\S+\s*\{(.*?)\n\}', open(f).read(), re.S):
            b = m.group(1); p = re.search(r'Path\s+"([^"]+)"', b); p = p.group(1) if p else ''
            models = dict(re.findall(r'^\s*Model\s+(\d+)\s+"([^"]+)"', b, re.M))
            for i, mf in models.items():
                key = (p + '/' + mf).lstrip('/')
                if key not in GUNS: continue
                names = [s for j, s in re.findall(r'^\s*Skin\s+(\d+)\s+"([^"]+)"', b, re.M) if j == i]
                names += [s for j, _, s in re.findall(r'^\s*SurfaceSkin\s+(\d+)\s+(\d+)\s+"([^"]+)"', b, re.M) if j == i]
                for s in names:
                    if 'rsr_clear' in s.lower() or 'scope_glass' in s.lower(): continue	# the glass: not ours (glass_of)
                    use.setdefault(key, set()).add(os.path.join(p, s).lstrip('/'))
    return {k: sorted(v) for k, v in use.items()}


def restore(tree, state):
    """undo a previous pass (textures to their own height, the original meshes' texture coordinates back)"""
    for tex, H in state.get('heights', {}).items():
        p = os.path.join(tree, tex); im = Image.open(p); im.crop((0, 0, im.size[0], H)).save(p)
    for mesh, k in state.get('uvscale', {}).items():
        p = os.path.join(tree, mesh); m = md3io.read(p); m['path'] = p
        keep = set(state.get('meshes', {}).get(mesh, {}).get('glass', []))
        surfs = [dict(s, st=np.asarray(s['st']) * np.array([1.0, 1.0 if i in keep else 1.0 / k])) for i, s in enumerate(m['surfs'])]
        write_md3(p, m, surfs)
    for tex, (w, h) in state.get('upscaled', {}).items():
        p = os.path.join(tree, tex); Image.open(p).resize((w, h), Image.NEAREST).save(p)


def run(tree, note=lambda s: print(s, flush=True)):
    sp = os.path.join(tree, STATE)
    if os.path.exists(sp):
        restore(tree, json.load(open(sp))); os.remove(sp); note('gunlook: the previous pass undone')
    uses = textures_of(tree); glass = glass_of(tree)
    state = dict(heights={}, uvscale={}, upscaled={}, meshes={})
    # 1. sample every mesh's every surface into cubes; a cell's key is its colours in each of the mesh's textures
    groups = {}		# textures tuple -> {key: cell id}
    built = {}; sizes = {}; rests = {}
    for mesh, (real_cm, vname) in GUNS.items():
        slot = -1
        p = os.path.join(tree, mesh)
        if not os.path.exists(p) or mesh not in uses: note('gunlook: %s not drawn by this pack, skipped' % mesh); continue
        texs = tuple(uses[mesh]); pal = Pal(palette_from(os.path.join(tree, vname)))
        imgs = [Image.open(os.path.join(tree, t)).convert('RGBA') for t in texs]
        m = md3io.read(p); m['path'] = p
        X0 = np.concatenate([s['xyz'][0] for s in m['surfs']]); length = np.ptp(X0[:, 0])
        nF = len(m['frames']); qcm = Q_CM; gl = {sf for ms, sf in glass if ms == mesh}
        reg = groups.setdefault(texs, {})
        for attempt in range(3):
            trial = dict(reg)
            surfs_out, faces, rest = sample_mesh(m, length / (real_cm / qcm), imgs, pal, trial, gl)
            if faces * 4 * nF <= BUDGET: break
            qcm *= math.sqrt(faces * 4 * nF / BUDGET) * 1.05
            note('gunlook: %-40s %d faces x %d frames is over the budget: cubes of %.1f mm' % (mesh, faces, nF, qcm * 10))
        reg.clear(); reg.update(trial)
        sizes[mesh] = round(qcm * 10, 2); rests[mesh] = rest
        # kept on disk, not in memory, until the strips are laid out (the whole set at once does not fit beside other work)
        tmpf = os.path.join(TMP, mesh.replace('/', '__') + '.pkl')
        pickle.dump((surfs_out, texs, slot, sorted(gl)), open(tmpf, 'wb')); built[mesh] = tmpf
        note('gunlook: %-40s sampled, %d surfaces' % (mesh, len(surfs_out)))
        surfs_out = None; gc.collect()
    # 2. the strips under each texture, and where each cell is
    strip_of = {}
    for texs, reg in groups.items():
        for ti, tex in enumerate(texs):
            p = os.path.join(tree, tex); im = Image.open(p).convert('RGBA'); W0, H0 = im.size
            if W0 < 64:		# a tiny texture is enlarged (nearest: the same picture) so a strip of cells fits
                k = int(math.ceil(64 / W0)); state['upscaled'][tex] = (W0, H0); im = im.resize((W0 * k, H0 * k), Image.NEAREST)
            W, H = im.size; per = W // 4; rows = (len(reg) + per - 1) // per; h = rows * 4
            out = Image.new('RGBA', (W, H + h), (0, 0, 0, 0)); out.paste(im, (0, 0))
            for key, cid in reg.items():
                c = key[ti]; x0 = (cid % per) * 4; y0 = H + (cid // per) * 4
                for dy in range(4):
                    for dx in range(4): out.putpixel((x0 + dx, y0 + dy), tuple(c) + ((255,) if len(c) == 3 else ()))
            out.save(p); state['heights'][tex] = H
            strip_of[tex] = (W, H, h, per)
    # 3. the twins (their cells' texture coordinates), and the originals' coordinates kept on their own part
    os.makedirs(os.path.join(tree, CUBE_DIR), exist_ok=True)
    total = {}
    for mesh, tmpf in built.items():
        surfs_out, texs, slot, gl = pickle.load(open(tmpf, 'rb'))
        m = md3io.read(os.path.join(tree, mesh)); m['path'] = os.path.join(tree, mesh)
        W, H, h, per = strip_of[texs[0]]
        for t in texs[1:]:
            if strip_of[t][2] * strip_of[texs[0]][1] != strip_of[t][1] * h and False: pass
        k = H / (H + h)
        out = []; faces = 0
        orig = [dict(s, st=np.asarray(s['st']) * np.array([1.0, 1.0 if i in gl else k])) for i, s in enumerate(m['surfs'])]
        for s, o in zip(surfs_out, orig):
            if s.get('keep'): out.append(dict(o, xyz=np.asarray(o['xyz']), nrm=np.asarray(o['nrm']))); continue
            st = np.array([(((c % per) * 4 + 2) / W, (H + (c // per) * 4 + 2) / (H + h)) for c in s['cells']])
            out.append(dict(s, st=st)); faces += s['faces']
        twin = os.path.join(tree, CUBE_DIR, mesh.replace('/', '__'))
        write_md3(twin, m, out)
        write_md3(os.path.join(tree, mesh), m, orig)
        state['uvscale'][mesh] = k
        state['meshes'][mesh] = dict(twin=os.path.relpath(twin, tree), slot=slot, faces=faces, frames=len(m['frames']), rest=rests[mesh], cube_mm=sizes[mesh], textures=list(texs), glass=list(gl))
        total[mesh] = faces
        note('gunlook: %-40s twin %6d faces x %2d frames, cubes %.1f mm' % (mesh, faces, len(m['frames']), sizes[mesh]))
    for mesh, slot in assign(tree, list(state['meshes'])).items(): state['meshes'][mesh]['slot'] = slot
    json.dump(state, open(sp, 'w'), indent=1)
    return state


# ------------------------------------------------------------------------------------------------ MODELDEF slots
def blocks(tree):
    for f in sorted(glob.glob(os.path.join(tree, 'MODELDEF.*'))):
        for m in re.finditer(r'Model\s+(\S+)\s*\{(.*?)\n\}', open(f).read(), re.S):
            cls, body = m.groups(); p = re.search(r'Path\s+"([^"]+)"', body); p = p.group(1) if p else ''
            yield f, cls, [((p + '/' + mf).lstrip('/'), int(i)) for i, mf in re.findall(r'^\s*Model\s+(\d+)\s+"([^"]+)"', body, re.M)]


def assign(tree, meshes):
    """each gun mesh's slot: the lowest one that no actor drawing it uses for anything else (other meshes, and the other gun
    meshes it shares an actor with), so one override never reaches another model of the same actor"""
    drawn = {}; other = {}
    for f, cls, models in blocks(tree):
        for key, i in models:
            if key in meshes: drawn.setdefault(key, set()).add(cls)
            else: other.setdefault(cls, set()).add(i)
    got = {}
    for key in meshes:
        bad = set()
        for cls in drawn.get(key, ()):
            bad |= other.get(cls, set())
            bad |= {s for k, s in got.items() if cls in drawn.get(k, ())}
        s = 0
        while s in bad: s += 1
        got[key] = s
    return got


def slots(tree, state, note=print):
    """every block that draws a gun mesh draws it in that mesh's own slot (Model / Skin / SurfaceSkin / FrameIndex)"""
    want = {m: v['slot'] for m, v in state['meshes'].items()}
    pairs = set()
    for f in sorted(glob.glob(os.path.join(tree, 'MODELDEF.*'))):
        t = open(f).read(); changed = False
        def block(m):
            nonlocal changed
            head, body = m.group(1), m.group(2)
            cls = head.split()[1]
            p = re.search(r'Path\s+"([^"]+)"', body); p = p.group(1) if p else ''
            remap = {}
            for i, mf in re.findall(r'^\s*Model\s+(\d+)\s+"([^"]+)"', body, re.M):
                key = (p + '/' + mf).lstrip('/')
                if key in want and int(i) != want[key]: remap[i] = str(want[key])
                if key in want: pairs.add((cls, want[key], key))
            if not remap: return m.group(0)
            body = re.sub(r'^(\s*(?:Model|Skin|SurfaceSkin)\s+)(\d+)(\s)', lambda x: x.group(1) + remap.get(x.group(2), x.group(2)) + x.group(3), body, flags=re.M)
            body = re.sub(r'^(\s*FrameIndex\s+\S+\s+\S+\s+)(\d+)(\s)', lambda x: x.group(1) + remap.get(x.group(2), x.group(2)) + x.group(3), body, flags=re.M)
            changed = True
            return head + '{' + body + '\n}'
        t2 = re.sub(r'(Model\s+\S+\s*)\{(.*?)\n\}', block, t, flags=re.S)
        if changed: open(f, 'w').write(t2)
    note('gunlook: %d actor / slot pairs draw a gun mesh, slots %s' % (len(pairs), sorted(set(want.values()))))
    return sorted(pairs)


def model_order(tree, note=print):
    """QuestZDoom 17.3 sizes a MODELDEF block by its LAST Model line (at least 4 slots): a slot past that is "Too many
    models". So in every block the Model line with the highest slot goes last (BD22 VR's handtone_build.py has the rule)."""
    moved = 0
    for f in sorted(glob.glob(os.path.join(tree, 'MODELDEF.*'))):
        t = open(f).read()
        def block(m):
            nonlocal moved
            head, body = m.group(1), m.group(2)
            lines = body.split('\n')
            mi = [(i, int(re.match(r'\s*Model\s+(\d+)', l).group(1))) for i, l in enumerate(lines) if re.match(r'\s*Model\s+\d+\s+"', l)]
            if not mi: return m.group(0)
            top = max(mi, key=lambda x: x[1]); last = mi[-1]
            if top[1] < max(last[1] + 1, 4): return m.group(0)		# already inside the block's size
            ln = lines.pop(top[0]); at = [i for i, l in enumerate(lines) if re.match(r'\s*Model\s+\d+\s+"', l)][-1]
            lines.insert(at + 1, ln); moved += 1
            return head + '{' + '\n'.join(lines) + '\n}'
        t2 = re.sub(r'(Model\s+\S+\s*)\{(.*?)\n\}', block, t, flags=re.S)
        if t2 != t: open(f, 'w').write(t2)
    note('gunlook: %d MODELDEF blocks reordered so the highest Model slot is last (QZD sizes a block by its last Model line)' % moved)


def zscript(tree, state, pairs, note=print):
    """the table RSQGW_GunLook reads: class, slot, twin path, twin file"""
    rows = []
    for cls, slot, mesh in pairs:
        twin = state['meshes'][mesh]['twin']
        rows.append('\t\tcase %d: c = \'%s\'; s = %d; p = "%s"; m = \'%s\'; return;' % (len(rows), cls, slot, os.path.dirname(twin), os.path.basename(twin)))
    z = ('// GENERATED by tools/gunlook.py: every actor class and model slot that draws a gun mesh, and that mesh\'s cube twin.\n'
         'class %sGunLookTable\n{\n\tstatic int Count() { return %d; }\n'
         '\t// the slot of the mesh with a scope glass, for rsq/scope_real.zs (the glass surface\'s skin is swapped there)\n'
         '\tstatic int GlassSlot(Name cls, int fallback)\n\t{\n%s\t\treturn fallback;\n\t}\n'
         '\tstatic void Row(int i, out Name c, out int s, out String p, out Name m)\n\t{\n\t\tc = \'None\'; s = 0; p = ""; m = \'None\';\n\t\tswitch (i)\n\t\t{\n%s\n\t\t}\n\t}\n}\n') % (PREFIX + '_', len(rows), ''.join('\t\tif (cls == \'%s\') return %d;\n' % (c, sl) for c, sl in sorted({(c, sl) for c, sl, ms in pairs if state['meshes'][ms].get('glass')})), '\n'.join(rows))
    open(os.path.join(tree, ZDIR, 'gunlook_table.zs'), 'w').write(z)
    # the live scope swaps the glass surface's skin on the gun's own model slot, which is the mesh's slot now
    sc = os.path.join(tree, 'zscript/rsq/scope_real.zs')
    if os.path.exists(sc):
        t = open(sc).read()
        t2 = re.sub(r"w\.A_ChangeModel\('None', (?:0|\w+_GunLookTable\.\w+\(w\.GetClassName\(\), 0\)), \"\", 'None', surface,",
                    "w.A_ChangeModel('None', %s_GunLookTable.GlassSlot(w.GetClassName(), 0), \"\", 'None', surface," % PREFIX, t)
        if t2 != t: open(sc, 'w').write(t2); note("gunlook: rsq/scope_real.zs swaps the glass on the gun's own slot")


if __name__ == '__main__':
    tree = sys.argv[1]
    st = run(tree)
    pr = slots(tree, st)
    model_order(tree)
    zscript(tree, st, pr)
