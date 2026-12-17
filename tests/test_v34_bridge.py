from server_v34 import CognitiveBridge

def test_cognitive_bridge_schema():
    b=CognitiveBridge(seed=42,agents=6,predators=0,prey=0,width=32,height=32,history_limit=3)
    state=b.snapshot()
    assert state['engine'].startswith('v3.4')
    assert state['population']==6
    assert all('knowledge_count' in a and 'goal' in a and 'last_action' in a for a in state['agents'])
    assert 'recent_cognitive_events' in state
    b.command({'cmd':'step'})
    assert b.world.tick==1
    assert b.snapshot()['tick']==1

def test_cognitive_bridge_replay():
    b=CognitiveBridge(seed=5,agents=4,predators=0,prey=0,width=32,height=32,history_limit=3)
    b.command({'cmd':'step'})
    h=b.command({'cmd':'history','index':0})
    assert h['type']=='history' and h['state']['tick']==0
