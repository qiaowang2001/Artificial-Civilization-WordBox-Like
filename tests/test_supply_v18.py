from civilization.supply import SupplyWorld, SupplyConfig


def world():
    return SupplyWorld(SupplyConfig(width=48,height=48,initial_agents=30,seed=42))


def test_supply_dispatch_and_delivery():
    w=world()
    a,b=w.persistent_settlements()[:2]
    origin,dest=a['id'],b['id']
    w.technology[origin].add('roads')
    donor=min(a['members'])
    w.inventory[donor]['wood']=30
    initial_dest=w.settlement_stock(dest,'wood')
    w._automatic_caravans()
    assert len(w.caravans)==1
    c=w.caravans[0]
    assert c['origin']==origin and c['destination']==dest
    assert c['resource']=='wood'
    assert w.supply_stats['shipment_requested']==1
    amount=c['quantity']
    for _ in range(len(c['path'])+2):
        w._move_caravans()
    assert not w.caravans
    assert w.settlement_stock(dest,'wood')==initial_dest+amount


def test_no_overshipping_when_incoming_satisfies_target():
    w=world()
    a,b=w.persistent_settlements()[:2]
    w.technology[a['id']].add('roads')
    w.inventory[min(a['members'])]['wood']=40
    w.inventory[min(b['members'])]['wood']=w.cfg.target_wood-3
    w._automatic_caravans()
    assert len(w.caravans)==1
    w._automatic_caravans()
    assert sum(c["destination"]==b["id"] and c["resource"]=="wood" for c in w.caravans)==1


def test_pollution_energy_cost_and_toggle():
    w=world()
    a=next(iter(w.agents.values()))
    a.energy=80
    w.pollution[a.y][a.x]=4
    w._pollution_health_step()
    assert a.energy<80
    assert w.supply_stats['pollution_exposure']>=1
    w.cfg.enable_pollution_health=False
    old=a.energy
    w._pollution_health_step()
    assert a.energy==old


def test_supply_chain_disabled_uses_legacy_logic():
    w=world()
    w.cfg.enable_supply_chain=False
    w._automatic_caravans()
    assert w.supply_stats['shipment_requested']==0
