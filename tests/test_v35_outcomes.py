from civilization.action_outcomes import OutcomeWorld, OutcomeConfig
from server_v35 import OutcomeBridge

def test_outcome_schema_and_counts():
    w=OutcomeWorld(OutcomeConfig(seed=42,initial_agents=12,predator_count=0,prey_count=0))
    for _ in range(25):w.step()
    assert sum(w.outcome_metrics().values())==len(w.audited_outcomes)
    for record in w.audited_outcomes:
        assert record['status'] in {'success','progress','blocked','failed'}
        assert isinstance(record['inventory_delta'],dict)
        assert record['source']=='skill_executor'

def test_bridge_exposes_history():
    b=OutcomeBridge(seed=42,agents=8,predators=0,prey=0,width=32,height=32)
    b.world.step()
    state=b.snapshot()
    assert 'recent_action_outcomes' in state
    assert 'outcome_metrics' in state
    assert 'action_history' in state['agents'][0]

def test_reproducible_outcomes():
    def run():
        w=OutcomeWorld(OutcomeConfig(seed=17,initial_agents=10,predator_count=0,prey_count=0))
        for _ in range(20):w.step()
        return w.audited_outcomes
    assert run()==run()
