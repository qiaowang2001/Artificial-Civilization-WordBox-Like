from civilization.learning_intents import LearningWorld,LearningConfig

def test_learning_runs_and_records():
    w=LearningWorld(LearningConfig(seed=3,initial_agents=6))
    for _ in range(4):w.step()
    assert w.learning_events
    assert len(w.learning_events)==sum(w.action_outcomes.values())
    assert all('reason' in e and 'status' in e for e in w.learning_events)

def test_action_values_update():
    w=LearningWorld(LearningConfig(seed=4,initial_agents=6,action_exploration=0))
    for _ in range(5):w.step()
    assert w.action_values

def test_no_learning_keeps_empty_values():
    w=LearningWorld(LearningConfig(seed=5,initial_agents=6,enable_action_learning=False))
    for _ in range(3):w.step()
    assert not w.action_values

def test_repeatability():
    def run():
        w=LearningWorld(LearningConfig(seed=8,initial_agents=6))
        for _ in range(5):w.step()
        return w.learning_events
    assert run()==run()
