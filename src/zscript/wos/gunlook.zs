// gunlook.zs: GUN LOOK (owner 2026-12-16: the cube look as a menu option in every set, Cube by default).
//
// tools/gunlook.py gives every gun mesh a cube twin that lies and moves exactly as the mesh does, and its own model slot in
// every MODELDEF block that draws it. This handler swaps that slot's model to the twin, per actor, with A_ChangeModel
// (measured on the 17.3 rig, zscript/rsq/handtone.zs: RenderHUDModel reads the psprite caller's modelData, per actor and
// per slot). Only the model is swapped: the skins stay MODELDEF's own (the twin reads the gun's own texture, whose added
// strip holds Weapons of Saturn's colours), so the per-surface skins that hide parts during a reload keep working.
//
// rsqws_gun_look (user): 1 Cube, 0 Original. A player's own guns, hands and off-hand copies follow that player's setting;
// a loose part in the world (a dropped magazine, a shell, a case) follows its owner's, else the first player's.
class RSQWS_GunLook : EventHandler
{
	Array<Name> cls;
	Array<int> slot;
	Array<String> path;
	Array<Name> model;
	Array<Actor> worn;
	Array<int> wornLook;
	bool ready;

	void Load()
	{
		ready = true;
		for (int i = 0; i < RSQWS_GunLookTable.Count(); i++)
		{
			Name c; int s; String p; Name m;
			RSQWS_GunLookTable.Row(i, c, s, p, m);
			cls.Push(c); slot.Push(s); path.Push(p); model.Push(m);
		}
	}

	bool Has(Actor a)
	{
		Name n = a.GetClassName();
		for (int i = 0; i < cls.Size(); i++) if (cls[i] == n) return true;
		return false;
	}

	static int LookOf(PlayerInfo p)
	{
		if (!p) return 1;
		let c = CVar.GetCVar('rsqws_gun_look', p);
		return c ? clamp(c.GetInt(), 0, 1) : 1;
	}

	void Wear(Actor a, int look)
	{
		if (!a) return;
		int k = worn.Find(a);
		if (k < worn.Size() && wornLook[k] == look) return;
		Name n = a.GetClassName();
		for (int i = 0; i < cls.Size(); i++)
		{
			if (cls[i] != n) continue;
			// model 'None' is "no override": MODELDEF's own mesh. The skin is never overridden ('None': MODELDEF's skins).
			if (look == 1) a.A_ChangeModel('None', slot[i], path[i], model[i], slot[i], "", 'None');
			else a.A_ChangeModel('None', slot[i], "", 'None', slot[i], "", 'None');
		}
		if (k < worn.Size()) wornLook[k] = look;
		else { worn.Push(a); wornLook.Push(look); }
	}

	override void WorldThingSpawned(WorldEvent e)
	{
		if (!ready) Load();
		let a = e.Thing;
		if (!a || a is 'Inventory' || !Has(a)) return;
		PlayerInfo p = null;
		if (a.target && a.target.player) p = a.target.player;
		else if (a.master && a.master.player) p = a.master.player;
		else for (int i = 0; i < MAXPLAYERS; i++) if (playeringame[i]) { p = players[i]; break; }
		Wear(a, LookOf(p));
	}

	override void WorldTick()
	{
		if (!ready) Load();
		// forget the gone
		for (int i = worn.Size() - 1; i >= 0; i--) if (!worn[i]) { worn.Delete(i); wornLook.Delete(i); }
		for (int pn = 0; pn < MAXPLAYERS; pn++)
		{
			if (!playeringame[pn] || !players[pn].mo) continue;
			let p = players[pn]; int look = LookOf(p);
			for (let it = p.mo.Inv; it; it = it.Inv) if (Has(it)) Wear(it, look);
			for (let psp = p.psprites; psp; psp = psp.Next) if (psp.Caller && Has(psp.Caller)) Wear(psp.Caller, look);
		}
	}
}
