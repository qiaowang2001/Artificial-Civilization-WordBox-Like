from collections import Counter
from civilization.open_discovery import DiscoverySociety, Mind, Experiment, Physics

def test_physical_validation():
    p=Physics()
    assert p.evaluate(Experiment(('clay',),'fire',3)).product=='ceramic'
    assert not p.evaluate(Experiment(('clay',),'fire',1)).success
    assert p.evaluate(Experiment(('wood','fiber'),'bind')).product=='artifact:frame'

def test_conservation_failed_and_successful():
    m=Mind(1,Counter({'clay':2}))
    w=DiscoverySociety(minds=[m])
    assert not w.attempt(1,Experiment(('wood',),'cut')).success
    assert w.minds[1].inventory['clay']==2
    assert w.attempt(1,Experiment(('clay',),'fire',3)).success
    assert w.minds[1].inventory['clay']==1 and w.minds[1].inventory['ceramic']==1

def test_chain_and_teaching():
    a=Mind(1,Counter({'wood':2,'fiber':1,'clay':1}));b=Mind(2)
    w=DiscoverySociety(minds=[a,b])
    x=Experiment(('wood','fiber'),'bind')
    y=Experiment(('clay',),'fire',3)
    z=Experiment(('artifact:frame','ceramic'),'assemble')
    assert w.attempt(1,x).success and w.attempt(1,y).success
    assert w.attempt(1,z).product=='artifact:storage'
    assert w.teach(1,2,z.signature)
    assert w.minds[2].knowledge[z.signature]['source']=='taught:1'

def test_fork_replay_and_independence():
    w=DiscoverySociety(seed=99,minds=[Mind(1,Counter({'wood':4,'fiber':3}))])
    w.step();state=w.snapshot()
    a=DiscoverySociety.fork(state);b=DiscoverySociety.fork(state)
    for _ in range(5):a.step();b.step()
    assert a.digest()==b.digest()
    b.minds[1].inventory['wood']+=100
    assert a.digest()!=b.digest()

def test_birth_and_disable():
    w=DiscoverySociety(seed=3,minds=[Mind(1,Counter({'clay':1}))],enable_inheritance=False)
    w.attempt(1,Experiment(('clay',),'fire',3))
    child=w.birth(1)
    assert not child.knowledge and child.parents==(1,)

def test_experiment_rejects_unknown():
    assert not Physics().evaluate(Experiment(('unobtainium',),'fire',5)).success
