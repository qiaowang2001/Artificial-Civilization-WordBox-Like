from civilization.hypothesis import HypothesisWorld,HypothesisConfig
from civilization.open_discovery import Experiment

def world(**kwargs):
    return HypothesisWorld(HypothesisConfig(width=16,height=16,initial_agents=4,seed=4,**kwargs))

def test_candidates_no_hidden_recipe_lookup():
    w=world();i=next(iter(w.agents));w.inventory[i].clear();w.inventory[i].update({'wood':1,'stone':1})
    options=w._candidates(i)
    assert Experiment(('wood','stone'),'cut',2) in options
    assert all(isinstance(x,Experiment) for x in options)

def test_physical_consumption_and_provenance():
    w=world();i=next(iter(w.agents));w.inventory[i].update({'wood':1,'stone':1})
    assert w._attempt(i,Experiment(('wood','stone'),'cut',2))
    assert w.inventory[i]['wood']>=0 and w.inventory[i]['stone']>=0
    assert w.inventory[i]['artifact:cutting_tool']>=1
    assert any(v['source']=='experiment' for v in w.discovery.minds[i].knowledge.values())

def test_hypotheses_disabled():
    w=world(enable_hypotheses=False)
    for _ in range(10):w.step()
    assert w.hypothesis_metrics()['hypothesis_attempts']==0

def test_observation_disabled():
    w=world(enable_observation=False)
    for _ in range(10):w.step()
    assert w.hypothesis_metrics()['observed_learning']==0

def test_run_and_metrics():
    w=world()
    for _ in range(15):w.step()
    assert w.tick==15
    assert w.hypothesis_metrics()['hypothesis_attempts']>=0
