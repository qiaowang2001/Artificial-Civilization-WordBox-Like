from civilization.cognitive_scheduler import CognitiveConfig,CognitiveWorld

def test_low_energy_rest():
    w=CognitiveWorld(CognitiveConfig(seed=1,initial_agents=3))
    i=next(iter(w.agents));w.agents[i].energy=1
    assert w._choice(i)=='rest'

def test_one_cognitive_action_per_tick():
    w=CognitiveWorld(CognitiveConfig(seed=2,initial_agents=4))
    i=next(iter(w.agents));w._choice(i)
    actions=[w._permit(i,a) for a in ('goal','need','hypothesis')]
    assert sum(actions)<=1

def test_disabled_scheduler_legacy():
    w=CognitiveWorld(CognitiveConfig(seed=3,initial_agents=3,enable_cognitive_scheduler=False))
    i=next(iter(w.agents));assert w._permit(i,'goal') and w._permit(i,'need')

def test_short_run():
    w=CognitiveWorld(CognitiveConfig(seed=4,initial_agents=8))
    for _ in range(10):w.step()
    assert w.tick==10
