"""WoS_Reloaded's own table for tools/gunlook.py: each gun mesh, its real length (cm, the cube size's scale) and the
Weapons of Saturn pickup its colours come from (the set's voxel pack; the 1911, which has no voxel, its pickup sprite)."""
PREFIX = 'RSQWS'
ZDIR = 'zscript/wos'
GUNS = {
    'models/bd/BrutalPistol/BrutalPistol.md3': (21.7, 'voxels/PISTA.kvx'),
    'models/rsqws/1911/bw_1911.md3':           (21.6, 'SPRITES/1911/COLPA0.png'),
    'models/bd/MP40/MP40.md3':                 (83.0, 'voxels/MP40I0.kvx'),
    'models/bd/ShotGun/Shotgun.md3':           (100.0, 'voxels/SHATA.kvx'),
    'models/bd/SSG/SSG.md3':                   (70.0, 'voxels/DBBLA.kvx'),
    'models/bd/Rifle/Rifle.md3':               (84.0, 'voxels/RIFLA.kvx'),
    'models/bd/Rifle/M203.md3':                (38.0, 'voxels/RIFLA.kvx'),
    'models/bd/Rifle/m203_round.md3':          (10.0, 'voxels/RIFLA.kvx'),
    'models/bd/Rifle/m203_spent.md3':          (6.0, 'voxels/RIFLA.kvx'),
    'models/bd/Minigun/Minigun.md3':           (80.0, 'voxels/MNIGA.kvx'),
    'models/bd/Minigun/Minigun_rsr.md3':       (80.0, 'voxels/MNIGA.kvx'),
    'models/rsqws/ammobox/ammobox.md3':        (25.0, 'voxels/MNIGA.kvx'),
    'models/bd/RPG/RPG.md3':                   (95.0, 'voxels/LAWNA.kvx'),
    'models/bd/RailGun/RailGun.md3':           (100.0, 'voxels/SRCGA.kvx'),	# the Nova Rifle's pickup voxel
    'models/bd/Nuker/Nuker.md3':               (110.0, 'voxels/DEBFA.kvx'),
    'models/bd/Nuker/Nuker_rsr.md3':           (110.0, 'voxels/DEBFA.kvx'),
    # the rest of the arsenal in the Lego look (owner 2026-12-17: complete WoS): the Chainsaw in the chainsaw voxel's colours,
    # the grenade in the grenade pickup's (SGRNA), the fists in their own texture's (no voxel)
    'models/bd/Chain_saw/Chain_saw.md3':       (75.0, 'voxels/CSAWA.kvx'),
    'models/bd/FIST/fistclosed.md3':           (30.0, 'models/bd/FIST/fist.png'),
    'models/bd/Grenade/nade.md3':              (10.0, 'voxels/SGRNA.kvx'),
    'models/rsqgn/nade.md3':                   (10.0, 'voxels/SGRNA.kvx'),	# the set's own grenade weapon and the thrown one
    'models/rsqm203/nade.md3':                 (10.0, 'voxels/SGRNA.kvx'),	# the M203's grenade in flight
}
