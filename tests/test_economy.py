from collections import Counter
from civilization.economy import EconomyWorld,EconomyConfig
from civilization.ecosystem import Site

def make_world(**kwargs):
    return EconomyWorld(EconomyConfig(width=12,height=12,initial_agents=3,predator_count=0,prey_count=0,seed=2,**kwargs))

def test_deposit_withdraw_conservation():
    w=make_world();a=next(iter(w.agents.values()))
    w.structures.append(Site(a.x,a.y,'granary'))
    w.inventory[a.id]['grain']=5
    assert w.deposit(a.id,'grain',3)==3
    assert w.stores[0]['grain']==3 and w.inventory[a.id]['grain']==2
    assert w.withdraw(a.id,'grain',2)==2
    assert w.stores[0]['grain']==1 and w.inventory[a.id]['grain']==4

def test_no_free_food_without_stock():
    w=make_world();a=next(iter(w.agents.values()))
    w.structures.append(Site(a.x,a.y,'granary'))
    energy=a.energy
    w._structures_effect()
    assert a.energy==energy
    assert w.withdraw(a.id,'grain')==0

def test_recursive_planning():
    w=make_world()
    assert w.next_requirement('basket',Counter())==('reeds',2)
    assert w.next_requirement('basket',Counter({'reeds':2}))==('fiber',2)
    assert w.next_requirement('basket',Counter({'reeds':2,'fiber':2}))==('cord',1)

def test_prey_grazes_real_grain():
    w=make_world(enable_prey=True)
    from civilization.economy import Prey
    w.prey=[Prey(0,0,0)]
    w.cfg.prey_birth_probability=0
    w.cfg.prey_graze=.2
    w.resource_maps['grain'][0][0]=2
    w.rng.random=lambda: 1.0
    w._prey_step()
    assert abs(w.resource_maps['grain'][0][0]-1.8)<1e-9

def test_export_and_run(tmp_path):
    w=make_world();w.run(5);w.save_economy(tmp_path)
    assert (tmp_path/'economy_events.jsonl').exists()
    assert (tmp_path/'granary_stocks.json').exists()
    assert 'stored_grain' in w.history[-1]
