from civilization.action_intents import IntentWorld,IntentConfig

def test_one_primary_action_per_agent_tick():
    w=IntentWorld(IntentConfig(seed=5,initial_agents=8))
    for _ in range(8):w.step()
    seen=set()
    for e in w.intent_events:
        key=e['tick'],e['agent']
        assert key not in seen
        seen.add(key)
    assert len(seen)>0

def test_selected_actions_execute():
    w=IntentWorld(IntentConfig(seed=6,initial_agents=8,primary_cognition_probability=1.0))
    for _ in range(10):w.step()
    m=w.intent_metrics()
    for k in ('base','goal','need','hypothesis'):
        assert m.get('intent_selected_'+k,0)==m.get('intent_executed_'+k,0)

def test_reproducible_intents():
    def run():
        w=IntentWorld(IntentConfig(seed=7,initial_agents=8))
        for _ in range(10):w.step()
        return w.intent_events
    assert run()==run()
