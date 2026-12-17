from collections import Counter
from civilization.village import VillageWorld,VillageConfig
from civilization.ecosystem import Site

def make_world():
    return VillageWorld(VillageConfig(seed=42,initial_agents=8,predator_count=0,prey_count=0))

def test_deposit_preserves_total_grain():
    w=make_world();i=next(iter(w.agents));a=w.agents[i]
    w.structures.append(Site(a.x,a.y,'granary',[i],w.tick))
    j=len(w.structures)-1
    w.inventory[i]['grain']=7
    before=w.inventory[i]['grain']+w.stores.get(j,Counter())['grain']
    w._village_food(i)
    assert w.inventory[i]['grain']+w.stores[j]['grain']==before
    assert w.stores[j]['grain']>0

def test_no_free_construction():
    w=make_world();i=next(iter(w.agents));before=len(w.structures)
    w._construction(i)
    assert len(w.structures)==before

def test_construction_consumes_parts():
    w=make_world();i=next(iter(w.agents));a=w.agents[i]
    w.homes[i]=(a.x,a.y);w.inventory[i]['granary_parts']=3
    for _ in range(3):w._construction(i)
    assert w.inventory[i]['granary_parts']==0
    assert w.village_stats['village_granary_completed']==1

def test_village_metrics_and_step():
    w=make_world();w.step()
    assert w.village_history[-1]['tick']==w.tick
    assert 'villages' in w.village_metrics()
