from civilization.society import SocietyConfig,SocietyWorld
from civilization.ecosystem import STRUCTURES

def world(**kw):
    return SocietyWorld(SocietyConfig(seed=3,initial_agents=5,predator_count=0,prey_count=0,**kw))

def test_barter_conserves_inventory():
    w=world();a,b=list(w.agents)[:2]
    w.agents[b].x=w.agents[a].x;w.agents[b].y=w.agents[a].y
    w.inventory[a]['wood']=4;w.inventory[b]['stone']=4
    before=sum(sum(c.values()) for c in w.inventory.values())
    assert w._trade(a)
    assert sum(sum(c.values()) for c in w.inventory.values())==before
    assert w.inventory[a]['stone']==1 and w.inventory[b]['wood']==1

def test_project_consumes_components():
    w=world(project_cost=2)
    i=next(iter(w.agents));w.jobs[i]='builder'
    w.inventory[i][STRUCTURES['hut']]=2
    assert w._public_project(i)
    assert w._public_project(i)
    assert w.inventory[i][STRUCTURES['hut']]==0
    assert any(s.kind=='hut' for s in w.structures)

def test_home_is_inherited():
    w=world()
    i=next(iter(w.agents))
    assert i in w.homes
    w.step()
    assert set(w.agents).issubset(w.homes)

def test_no_exchange():
    w=world(enable_exchange=False)
    assert not w._trade(next(iter(w.agents)))

def test_run():
    w=world()
    for _ in range(3):w.step()
    assert w.tick==3
    assert 'largest_home_cluster' in w.society_metrics()
