from civilization.action_budget import ActionBudgetWorld,ActionBudgetConfig

def test_primary_accounting():
    w=ActionBudgetWorld(ActionBudgetConfig(seed=7,initial_agents=10,primary_cognition_probability=1.0))
    for _ in range(20):w.step()
    assert w.primary_conflicts == 0
    assert sum(w.primary_counts.values()) == sum(w.primary_executions.values())
    assert sum(w.primary_counts.values()) > 0

def test_base_only():
    w=ActionBudgetWorld(ActionBudgetConfig(seed=3,initial_agents=8,primary_cognition_probability=0))
    for _ in range(5):w.step()
    assert w.primary_counts['base'] > 0
    assert w.primary_counts['goal'] == 0

def test_cognitive_reservation_has_no_free_rest():
    w=ActionBudgetWorld(ActionBudgetConfig(seed=1,initial_agents=1))
    a=next(iter(w.agents.values()))
    w.tick=1
    w.primary_decisions[a.id]=(1,'need')
    before=a.energy
    assert w.act(a,'rest',[]) == 0
    assert a.energy == before
