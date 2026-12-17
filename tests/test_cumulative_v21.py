from collections import Counter
from civilization.cumulative import CumulativeWorld, CumulativeConfig, KnowledgePlanner
from civilization.open_discovery import Experiment, Physics

def known(*exps):
    p=Physics()
    return {e.signature:{'experiment':e,'outcome':p.evaluate(e)} for e in exps}

def test_unknown_technology_is_not_available():
    assert KnowledgePlanner.next_step('artifact:storage',Counter({'wood':3,'fiber':3,'clay':3}),{}) is None

def test_known_multistep_plan():
    frame=Experiment(('wood','fiber'),'bind',2)
    ceramic=Experiment(('clay',),'fire',3)
    storage=Experiment(('artifact:frame','ceramic'),'assemble',2)
    plan=KnowledgePlanner.next_step('artifact:storage',Counter({'wood':1,'fiber':1,'clay':1}),known(frame,ceramic,storage))
    assert plan in (frame,ceramic)

def test_missing_material_stops_plan():
    frame=Experiment(('wood','fiber'),'bind',2)
    ceramic=Experiment(('clay',),'fire',3)
    storage=Experiment(('artifact:frame','ceramic'),'assemble',2)
    assert KnowledgePlanner.next_step('artifact:storage',Counter({'wood':1,'fiber':1}),known(frame,ceramic,storage)) is None

def test_cycle_rejected():
    # A malformed cultural knowledge graph must not recurse forever.
    class O:
        success=True
        product='artifact:frame'
    e=Experiment(('artifact:frame',),'assemble',2)
    assert KnowledgePlanner.next_step('artifact:frame',Counter(),{e.signature:{'experiment':e,'outcome':O()}}) is None

def test_storage_reduces_spoilage_with_same_random_stream():
    c=CumulativeConfig(width=32,height=32,initial_agents=1,seed=4,personal_grain_spoilage=.5,storage_spoilage_multiplier=0)
    a=CumulativeWorld(c); b=CumulativeWorld(c)
    i=next(iter(a.agents))
    a.inventory[i]['grain']=100;b.inventory[i]['grain']=100
    b.inventory[i]['artifact:storage']=1
    a._personal_spoilage();b._personal_spoilage()
    assert a.inventory[i]['grain']<100 and b.inventory[i]['grain']==100

def test_planned_craft_consumes_actual_materials():
    c=CumulativeConfig(width=32,height=32,initial_agents=1,seed=4,planning_chance=1)
    w=CumulativeWorld(c);i=next(iter(w.agents))
    e=Experiment(('wood','stone'),'cut',2)
    w.discovery.minds[i].knowledge=known(e)
    w.inventory[i].update({'wood':1,'stone':1})
    w.agents[i].energy=20
    assert w.plan_for(i,'artifact:cutting_tool')==e
    w._planning_step()
    assert w.inventory[i]['artifact:cutting_tool']==1
    assert w.inventory[i]['wood']==0 and w.inventory[i]['stone']==0
