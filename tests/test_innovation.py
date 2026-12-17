from civilization.innovation import Recipe, Knowledge, evaluate
from civilization.innovation_world import InnovationWorld, InnovationConfig

def test_physics_rejects_unknown():
    assert evaluate(Recipe('wood','wood','weave')) == (0., 'none')

def test_physics_accepts_functional_tool():
    assert evaluate(Recipe('stone','wood','sharpen'))[0] > 1

def test_knowledge_provenance():
    k=Knowledge()
    assert k.acquire('stone+wood:sharpen',2.1,{'kind':'discovery'})
    assert not k.acquire('stone+wood:sharpen',2.1,{'kind':'teaching'})
    assert k.provenance['stone+wood:sharpen']['kind']=='discovery'

def test_innovation_runs_and_is_reproducible():
    c=InnovationConfig(seed=4,initial_agents=12,max_agents=30,experiment_probability=.5)
    a=InnovationWorld(c);b=InnovationWorld(c)
    a.run(35);b.run(35)
    assert a.innovation_events==b.innovation_events
    assert a.innovation_stats['experiments']>0

def test_disable_innovation():
    w=InnovationWorld(InnovationConfig(seed=4,initial_agents=12,enable_innovation=False))
    w.run(20)
    assert w.innovation_stats['experiments']==0
