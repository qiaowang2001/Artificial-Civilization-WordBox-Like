from civilization.core import Config,World
from civilization.timeline import Timeline
from civilization.causal import cultural_lineage,reciprocal_pairs,community_transitions,aggregate_runs

def test_lineage_vertical_and_export(tmp_path):
    w=World(Config(initial_agents=2,seed=1));p=w.agents[0];p.lexicon={2:1};child=w.spawn(1,1,parent=p)
    assert any(e['target']==child and e['kind']=='vertical' for e in w.lineage_events)
    t=Timeline(interval=1);t.capture(w,force=True);t.export(tmp_path)
    loaded=Timeline.load(tmp_path)
    assert cultural_lineage(loaded)['cross_generation']==1

def test_reciprocity():
    e=[{'kind':'share','actor':1,'target':2},{'kind':'share','actor':2,'target':1},{'kind':'share','actor':3,'target':4}]
    assert reciprocal_pairs(e)['reciprocal_pairs']==1

def test_no_peer_teaching():
    w=World(Config(initial_agents=12,seed=4,enable_peer_teaching=False));w.run(30)
    assert not any(e['kind']=='peer' for e in w.lineage_events)

def test_community_transitions_empty():
    w=World(Config(initial_agents=5));t=Timeline(interval=1);t.capture(w);w.step();t.capture(w)
    assert isinstance(community_transitions(t),list)

def test_aggregate():
    sample={'condition':'full','population':2,'shares':1,'signal_accuracy':.5,'peer_transmissions':0,'mean_trust':0,'reciprocity_fraction':0}
    assert aggregate_runs([sample])['full']['n']==1
