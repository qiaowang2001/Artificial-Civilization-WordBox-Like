from collections import Counter
from civilization.industry import IndustryWorld, IndustryConfig

def make_world():
    return IndustryWorld(IndustryConfig(width=64,height=64,initial_agents=24,seed=7,clustered_start=True))

def test_large_map_and_camps():
    w=make_world()
    assert len(w.terrain)==64 and len(w.terrain[0])==64
    assert len([s for s in w.persistent_settlements() if s['residents']])>=2

def test_technology_prerequisites_and_unlock():
    w=make_world();sid=w.persistent_settlements()[0]['id']
    assert not w.grant_technology(sid,'electricity')
    assert w.grant_technology(sid,'agriculture')
    assert w.grant_technology(sid,'masonry')
    assert w.grant_technology(sid,'roads')
    assert w.grant_technology(sid,'mechanization')
    assert w.grant_technology(sid,'electricity')

def test_building_consumes_real_material():
    w=make_world();s=w.persistent_settlements()[0];sid=s['id']
    for t in ('agriculture','masonry','roads'):w.grant_technology(sid,t)
    donor=s['members'][0]
    w.inventory[donor].update({'stone':3,'wood':2})
    assert w.build_infrastructure(sid,'road')
    assert w.inventory[donor]['stone']==0 and w.inventory[donor]['wood']==0
    assert not w.build_infrastructure(sid,'road')

def test_caravan_conserves_goods_and_moves():
    w=make_world();ss=[s for s in w.persistent_settlements() if s['residents']]
    a,b=ss[:2];sid=a['id']
    for t in ('agriculture','masonry','roads'):w.grant_technology(sid,t)
    donor=a['members'][0];recipient=b['members'][0]
    w.inventory[donor]['wood']=6
    assert w.dispatch_caravan(sid,b['id'],'wood',3)
    assert w.inventory[donor]['wood']==3
    assert w.inventory[recipient]['wood']==0
    for _ in range(200):
        if not w.caravans:break
        w._move_caravans()
    assert not w.caravans
    assert w.inventory[recipient]['wood']==3
    assert w.industry_stats['caravan_delivered']==1

def test_power_requires_fuel():
    w=make_world();s=w.persistent_settlements()[0];sid=s['id']
    for t in ('agriculture','masonry','roads','mechanization','electricity'):w.grant_technology(sid,t)
    w.infrastructure[sid]['power_plant']=1
    w._industry_step()
    assert w.power[sid]==0
    w.inventory[s['members'][0]]['ore']=2
    w._industry_step()
    assert w.power[sid]==10
    assert w.inventory[s['members'][0]]['ore']==1
