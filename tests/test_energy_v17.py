from civilization.energy import EnergyWorld,EnergyConfig

def world():return EnergyWorld(EnergyConfig(width=64,height=64,initial_agents=30,seed=7))

def tech(w,sid,upto='electricity'):
    for t in ('agriculture','masonry','roads','mechanization','electricity','motor_transport','coal_mining','metallurgy','railways'):
        if t=='railways' and upto!='railways':break
        assert w.grant_technology(sid,t)
        if t==upto:break

def test_coal_is_material_and_power_needs_coal():
    w=world();s=next(s for s in w.persistent_settlements() if s['members']);sid=s['id']
    tech(w,sid);w.infrastructure[sid]['power_plant']=1
    w.inventory[s['members'][0]]['ore']=20
    w._industry_step();assert w.power[sid]==0
    w.inventory[s['members'][0]]['coal']=2
    w._industry_step();assert w.electricity_supply[sid]==10
    assert w.inventory[s['members'][0]]['coal']==1
    assert w.pollution[s['y']][s['x']]>0

def test_steel_consumes_real_inputs():
    w=world();s=next(s for s in w.persistent_settlements() if s['members']);sid=s['id']
    tech(w,sid,'metallurgy');w.infrastructure[sid]['power_plant']=1;w.infrastructure[sid]['steel_mill']=1
    i=s['members'][0];w.inventory[i].update({'coal':3,'ore':2})
    w._industry_step()
    assert w.inventory[i]['steel']==1
    assert w.inventory[i]['ore']==0 and w.inventory[i]['coal']==1

def test_grid_uses_real_material_and_shares_power():
    w=world();ss=[s for s in w.persistent_settlements() if s['members']]
    assert len(ss)>=2
    a,b=ss[:2]
    for s in (a,b):tech(w,s['id'])
    w.cfg.grid_radius=1000
    i=a['members'][0];w.inventory[i].update({'ore':2,'wood':2,'coal':1})
    w.infrastructure[a['id']]['power_plant']=1;w.infrastructure[b['id']]['factory']=1
    assert w.connect_grid(a['id'],b['id'])
    assert w.inventory[i]['ore']==0 and w.inventory[i]['wood']==0
    w._industry_step();assert w.power[b['id']]==4

def test_pollution_decay():
    w=world();w.pollution[0][0]=10
    w._pollution_step()
    assert 0<sum(map(sum,w.pollution))<10

def test_rail_freight_conserves_cargo():
    w=world();ss=[s for s in w.persistent_settlements() if s['members']];a,b=ss[:2]
    for s in (a,b):tech(w,s['id'],'railways');w.infrastructure[s['id']]['rail_terminal']=1
    i=a['members'][0];j=b['members'][0]
    w.inventory[i]['wood']=8
    assert w.dispatch_caravan(a['id'],b['id'],'wood',3)
    assert w.inventory[i]['wood']==5
    for _ in range(200):
        if not w.caravans:break
        w._move_caravans()
    assert w.inventory[j]['wood']==3
    assert w.freight_delivered['wood']==3
