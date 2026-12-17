from collections import Counter
from civilization.settlements import SettlementWorld,SettlementConfig
from civilization.ecosystem import Site

def world():
    return SettlementWorld(SettlementConfig(seed=7,initial_agents=12,predator_count=0,prey_count=0))

def test_stable_id():
    w=world();before={tuple((v['x'],v['y'])):v['id'] for v in w.persistent_settlements()}
    for _ in range(3):w.step()
    after={tuple((v['x'],v['y'])):v['id'] for v in w.persistent_settlements()}
    assert all(after[k]==v for k,v in before.items())

def test_trade_conserves_goods():
    w=world();ids=sorted(w.agents)[:2]
    i,j=ids
    w.homes[i]=(5,5);w.homes[j]=(15,5)
    w.agents[i].x=w.agents[j].x=10;w.agents[i].y=w.agents[j].y=5
    # Populate each settlement with enough residents.
    for k in sorted(w.agents)[2:6]:w.homes[k]=(5,5)
    for k in sorted(w.agents)[6:10]:w.homes[k]=(15,5)
    w._update_settlements()
    w.inventory[i]=Counter({'wood':4});w.inventory[j]=Counter({'stone':4})
    before=sum(w.inventory[k]['wood']+w.inventory[k]['stone'] for k in w.agents)
    w._trade_between()
    after=sum(w.inventory[k]['wood']+w.inventory[k]['stone'] for k in w.agents)
    assert before==after
    assert w.settlement_stats['intersettlement_barter']>=1

def test_abandoned_identity_retained():
    w=world();k=next(iter(w.settlement_registry),None)
    if k is None:
        for i in sorted(w.agents)[:3]:w.homes[i]=(5,5)
        w._update_settlements();k=next(iter(w.settlement_registry))
    sid=w.settlement_registry[k]['id']
    for i in list(w.agents):
        if (w.homes[i][0]//5,w.homes[i][1]//5)==k:w.homes[i]=(w.cfg.width-1,w.cfg.height-1)
    w._update_settlements()
    assert w.settlement_registry[k]['id']==sid
    assert next(e for e in w.persistent_settlements() if e['id']==sid)['status']=='abandoned'

def test_metrics_have_serializable_values():
    w=world();w.step()
    assert isinstance(w.settlement_metrics()['active_settlements'],int)
