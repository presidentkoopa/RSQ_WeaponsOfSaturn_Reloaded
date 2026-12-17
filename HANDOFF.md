# WoS_Reloaded handoff (2026-12-17)

## UNDONE (next session, 2026-12-17 05:00; owner's order: GNRC, WoS, then the rest)
- DONE (1.3.2, delivered unlaunched): Lego look for the fists, Chainsaw, both grenades and the M203's grenade (tools/gunlook_cfg.py, done)
  with GNRC's newer tools/gunlook.py (affine fit, copied). Not run yet: copy out/tree to /tmp/wos_tree,
  `python3 tools/gunlook_only.py /tmp/wos_tree` (do NOT run build.py: it clears out/tree and needs the parent mod), check
  the MODELDEFs, pack with build.py's pack() (models LZMA), deliver as WoS_Reloaded_1.3.2.pk3, copy back, commit.
- The kick's boot and the hands are not Lego: they wait for the cube hands.
- Engine launches need the owner's word each time (owner 2026-12-17: "code fixes only"; auto mode blocked a launch). Ask
  for one batched load check, then build the pk3 and deliver to C:\Users\Command\Desktop\WEAPONTEST.

State: WoS_Reloaded 1.3 as released (pk3/WoS_Reloaded_1.3.pk3, the set folder's pack files = the last suite-passed tree),
plus GUN LOOK built and wired in tools/ and src/, and applied to out/tree (not committed: out/ is the build's; tree hash
d27ba92e97da891e in out/tree.sha256). Not yet in a pk3: the owner's rule (no rig launch without his permission,
2026-12-17 07:13Z) came before the suite could run, and the build refuses a pk3 without a passing suite.

## Gun Look (owner 2026-12-16: the cube look as a menu option in every set, Cube by default, maximum detail)
- Options > Gun Look (rsqws_gun_look, user int, 1 Cube default, 0 Original), first row of the front page, with its tip.
  Source rows: tools/lib/MENUDEF.base, tools/lib/CVARINFO.base (the root MENUDEF.rsq / CVARINFO.rsq stay the last
  suite-passed tree until a build passes).
- tools/gunlook.py (shared with GNRC_Reloaded, the same file; this set's table: tools/gunlook_cfg.py) gives every gun mesh a
  CUBE TWIN: the mesh's own shape sampled into cubes (Voxel CubeKit's forge model, full one-colour blocks joined), each cube
  the mean of the texels it covers snapped to the nearest colour (Lab) of the gun's pickup in Voxels of Saturn (the 1911:
  its pickup sprite COLPA0; the Nova Rifle: SRCGA), one majority pass against single-cube speckle, then greedy meshing.
  Every surface stays its own surface in the same order; the BD22 meshes animate as rigid surfaces, so each surface's
  cubes follow its own rigid move, frame by frame, from the frame where the gun lies most nearly along x.
  A non-rigid surface is kept as it is.
- The twin lies where the original lies and moves as it moves, so the reload rows (rsr / rsb / rsp / rsm) and their
  measured numbers hold unchanged in both looks.
- Drawn by A_ChangeModel (zscript/wos/gunlook.zs, RSQWS_GunLook, in MAPINFO's handler list): MODEL only, never the skin,
  so the per-surface skins that hide parts in the reload blocks (rsr_clear) keep working. For that:
  - each gun mesh gets its own model slot in every block that draws it (gunlook.assign; WoS: slots 0-6, 8-12), so one
    override never reaches another model of the same actor; 54 class / slot rows in zscript/wos/gunlook_table.zs;
  - the twin reads the gun's own texture: the set's colours are a strip of 4x4 cells added under it, and the original
    mesh's texture coordinates are scaled to keep reading its own part (t * H / (H + strip)); tiny textures enlarged first;
  - gunlook.json (models/rsqws/cube/) records what was done; a rerun undoes it first.
- SCOPE GLASS (the Nova Rifle, surface 1, scope_glass.png): stays the original surface in the twin, with its own texture
  coordinates and no strip, because rsq/scope_real.zs swaps that surface's skin for the live scope picture. scope_real.zs
  called A_ChangeModel on slot 0; the build now rewrites it to RSQWS_GunLookTable.GlassSlot(class, 0) (slot 11 here).
- MAIN HAND AND OFF HAND ALWAYS IN THE SAME LOOK (owner 2026-12-17): the look is the player's (user cvar), and
  RSQWS_GunLook.WorldTick puts that one look on everything of that player's that draws a gun mesh: the guns in the
  inventory, every off-hand copy (RSQ_Off_RSQWS_*), every psprite caller (both hands' layers), and the held parts
  RSQ_Hands draws (magazines, rounds, shells). Parts spawned in the world (RSR_GunParts, RSR_DroppedMag, RSB_GunParts,
  RSB_Round, RSM_SpentCase, RSP_DroppedShell) take the look of the player who spawned them (target / master, else the
  first player). One generated table lists every class and slot; there is no per-hand switch to drift apart.
- DECIDED 2026-12-17 (not the owner's call, noted for him): each twin is kept to 1.5 million vertex records (faces x 4 x
  animation frames); at 2 mm everywhere the guns came to about 3 GB of model data (an animated MD3 stores every vertex in
  every frame). A gun over the budget is rebuilt with larger cubes: Beretta, 1911, MP40 2.0 mm; grenade launcher 2.2;
  Nova Rifle 2.5; Rotary Cannon 2.9; Titan 3.7; Riot Gun 3.9; Coach Gun 4.4; Maschine Rifle 5.0; Saturn V 6.8. Twins:
  141 MB unpacked. Faces in README's table; the render is docs/gunlook_cube_guns.png.
- Look notes for the owner: the Beretta and 1911 keep some speckle (the textures' own noise, snapped to few colours);
  the Saturn V at 6.8 mm is the coarsest; the Titan is the set's orange.
- Not twinned: the Chainsaw, the Knuckles, the Frag (not guns; their chain and fingers do not move rigidly).

## Menu audit (2026-12-17)
- Every row on every page has a "// tip:" line (rstips: 0 untipped, 180 tooltip rows).
- 49 cvars have no row, on purpose: the basics' grenade and barrel package (wosb_gn_*, a pinned copy of RSQ Grenade's,
  whose own menu has them when RSQ Grenade is loaded), and internal ones (rsq_punch, rsq_ballistics_cfg, rsq_switch_log,
  rsr_eat_grip, rsr_grab_buttons, rsr_grip_keys, rsr_magrelease, rsm_ammo, rsa_rl_lock_cone: markers, logs, button
  masks, a tuning constant).

## RSQ Wheel (owner 2026-12-17: every weapon must appear in it)
- Checked statically: all 12 weapon classes have a slot and a spawn sprite with an image (the Beretta's icon CLIPB0);
  the Knuckles are the fist. Gun Look changes no icon or sprite.
- Not run yet (rig): Wheel loaded, every gun given, wr_ring_layout 0, wr_subcards_max 99, wr_debug 1, wr_toggle_main,
  then "WR open tN: K cards" must show K = 12.

## Waiting for the owner's permission (rig): the exact commands
    cd /home/claude/rsq_weaponsofsaturn_reloaded
    export RSQ_RIG=/home/claude/rsq_ubqseries/weaponsets/rigws WS_IWAD=/home/claude/gamedata/doom2.wad
    python3 tools/compile_check.py out/tree      # one launch: the tree compiles and loads
    python3 tools/suite.py                       # the suite: one launch per weapon, writes out/suite.json on a pass
  then pack the passed tree (out/tree.sha256 holds its hash; build.py's pack() and to_folder()):
    python3 -c "import sys; sys.path[:0]=['tools','tools/lib']; import json, build; S=json.load(open('out/suite.json')); fp=open('out/tree.sha256').read().strip(); assert S['passed'] and S['tree']==fp; build.pack('out/WoS_Reloaded_1.3.pk3'); build.to_folder()"
  Also for the rig run: the Gun Look switch both ways; the Nova Rifle's scope picture on the glass in the Cube look.
  A full rebuild from inputs (tools/build.py) runs tools/gunlook.py too (about 30 minutes beside other work).

## Open from before (carried)
- suite09.py "kick while the gun reloads: lands at once, from the leg" fails the same, tic for tic, on 1.3 as before the
  kick work (the kick's hit is not logged).
- Found, not changed: SNDINFO.wos:296 closes its $random with ")" (whiz01..10 never defined, unused); the Combat FX reload
  set in SNDINFO.rsqfx is never played.
- Older entries asked the owner about the dry click sound and Enhanced fire sounds; their answers are not recorded here
  (git log, HANDOFF.md before this commit).

## Older notes
History is in git log (2026-12-16 kick, sounds, dual defaults, own repo; 2026-12-15 tooltip panel; 1.3 and earlier).
