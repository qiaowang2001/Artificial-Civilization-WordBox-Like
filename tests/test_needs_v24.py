from collections import Counter
from civilization.needs_discovery import NeedsWorld, NeedsConfig

def test_need_initial():
    w=NeedsWorld(NeedsConfig(initial_agents=3,width=16,height=16))
    i=sorted(w.agents)[0]
    assert w._need(i)=='cutting'

def test_candidate_generation_does_not_require_physics_oracle():
    w=NeedsWorld(NeedsConfig(initial_agents=3,width=16,height=16))
    i=sorted(w.agents)[0]
    w.inventory[i].update({'wood':2,'stone':2})
    w.discovery.physics.evaluate=lambda e: (_ for _ in ()).throw(AssertionError('oracle called'))
    assert w._candidate_experiments(i,'cutting')

def test_need_research_can_attempt():
    w=NeedsWorld(NeedsConfig(initial_agents=3,width=16,height=16))
    i=sorted(w.agents)[0]
    w.inventory[i].update({'wood':2,'stone':2})
    w._need_research(i)
    assert w.need_metrics()['need_experiments']==1

def test_disabled_guidance():
    w=NeedsWorld(NeedsConfig(initial_agents=3,width=16,height=16,enable_need_guidance=False))
    for _ in range(4):w.step()
    assert w.need_metrics()['need_experiments']==0
