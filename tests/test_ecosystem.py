from civilization.ecosystem import EcosystemWorld,EcosystemConfig,RECIPES,RESOURCES,Site

def test_resources_and_recipe_chain():
    assert len(RESOURCES)>=8
    assert 'cord' in RECIPES['basket'][0]
    assert 'plank' in RECIPES['granary_parts'][0]

def test_world_runs_and_records():
    w=EcosystemWorld(EcosystemConfig(width=12,height=12,initial_agents=8,predator_count=1,seed=8,log_every=2))
    w.run(6)
    assert w.tick==6
    assert len(w.resource_maps)==len(RESOURCES)
    assert 'predator_attacks' in w.history[-1]

def test_building_requires_contributions():
    w=EcosystemWorld(EcosystemConfig(width=12,height=12,initial_agents=2,predator_count=0,seed=3))
    a=next(iter(w.agents.values()))
    w.inventory[a.id]['hut_parts']=2
    w._build(a.id)
    assert len(w.structures)==0
    w._build(a.id)
    assert len(w.structures)==1

def test_predator_wall_reduces_damage():
    w=EcosystemWorld(EcosystemConfig(width=12,height=12,initial_agents=1,predator_count=1,seed=2,predator_move_probability=0))
    a=next(iter(w.agents.values()));p=w.predators[0];p.x=a.x;p.y=a.y
    start=a.energy;w._predator_step();without=start-a.energy
    a.energy=start;w.structures.append(Site(a.x,a.y,'wall'))
    w._predator_step();assert start-a.energy<without

def test_save_outputs(tmp_path):
    w=EcosystemWorld(EcosystemConfig(width=12,height=12,initial_agents=3,predator_count=0,seed=2))
    w.run(3);w.save_ecosystem(tmp_path)
    assert (tmp_path/'ecosystem_events.jsonl').exists()
    assert (tmp_path/'settlements.json').exists()
