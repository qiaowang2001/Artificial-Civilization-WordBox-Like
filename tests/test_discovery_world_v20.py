from civilization.discovery_world import DiscoveryWorld, DiscoveryConfig
from civilization.open_discovery import Experiment

def world():
    return DiscoveryWorld(DiscoveryConfig(width=32,height=32,initial_agents=3,seed=3,discovery_chance=0))

def test_real_inventory_and_product():
    w=world();i=min(w.agents);w.inventory[i]['clay']=1
    assert w._attempt(i,Experiment(('clay',),'fire',3))
    assert w.inventory[i]['clay']==0 and w.inventory[i]['ceramic']==1
    assert w.discovery_metrics()['new_discoveries']==1

def test_no_material_no_invention():
    w=world();i=min(w.agents);w.inventory[i]['clay']=0
    assert not w._attempt(i,Experiment(('clay',),'fire',3))
    assert w.discovery_metrics()['new_discoveries']==0

def test_failed_experiment_consumes_inputs():
    w=world();i=min(w.agents);w.inventory[i]['stone']=1
    assert not w._attempt(i,Experiment(('stone',),'fire',3))
    assert w.inventory[i]['stone']==0

def test_birth_sync_and_provenance():
    w=world();parent=min(w.agents)
    w.inventory[parent]['clay']=1
    w._attempt(parent,Experiment(('clay',),'fire',3))
    child=w.spawn(w.agents[parent].x,w.agents[parent].y,parent=w.agents[parent])
    w._sync_minds()
    assert child in w.discovery.minds
    assert w.discovery.minds[child].parents==(parent,)

def test_live_simulation():
    w=world()
    for _ in range(5):w.step()
    assert w.tick==5
    assert w.discovery_metrics()['discovery_attempts']==0

def test_tool_bonus_draws_from_finite_cell():
    w=world();i=min(w.agents);a=w.agents[i]
    w.inventory[i]['artifact:cutting_tool']=1
    w.food[a.y][a.x]=10
    before=w.food[a.y][a.x]
    w.act(a,'forage',[])
    assert before-w.food[a.y][a.x]>=0.4
    assert w.discovery_stats['tool_uses']==1
