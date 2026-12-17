from civilization.action_outcomes import OutcomeWorld,OutcomeConfig
from server_v35 import OutcomeBridge

def test_primary_audit_has_consistent_fields():
    w=OutcomeWorld(OutcomeConfig(seed=42,initial_agents=5,log_every=100))
    for _ in range(3):w.step()
    assert w.primary_audit
    assert all('inventory_delta' in x and 'reason' in x and x['source']=='primary_action' for x in w.primary_audit)
    assert all(x['tick']<=w.tick for x in w.primary_audit)

def test_bridge_snapshot_does_not_slice_counter():
    bridge=OutcomeBridge(42,5,0,0,10,32,32)
    bridge.world.step()
    state=bridge.snapshot()
    assert isinstance(state['recent_action_outcomes'],list)
    assert isinstance(state['recent_primary_actions'],list)
    assert 'primary_history' in state['agents'][0]
