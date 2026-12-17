from collections import Counter
from civilization.skill_execution import ExecutionWorld, ExecutionConfig
from civilization.open_discovery import Experiment

def world():
    return ExecutionWorld(ExecutionConfig(seed=17,initial_agents=2,enable_skill_execution=True))

def teach_known(w,aid,exp):
    outcome=w.discovery.physics.evaluate(exp)
    assert outcome.success
    w.discovery.minds[aid].knowledge[exp.signature]={'experiment':exp,'outcome':outcome,'source':'test'}

def test_known_recipe_consumes_real_inventory():
    w=world();aid=sorted(w.agents)[0]
    exp=Experiment(('wood','stone'),'cut',2)
    teach_known(w,aid,exp)
    w.inventory[aid]['wood']=1;w.inventory[aid]['stone']=1
    w.goal_states[aid]={'target':'artifact:cutting_tool','created':w.tick}
    w._execute_goal(aid)
    assert w.inventory[aid]['artifact:cutting_tool']==1
    assert w.inventory[aid]['wood']==0 and w.inventory[aid]['stone']==0
    assert w.execution_counts['craft']==1

def test_no_recipe_no_free_product():
    w=world();aid=sorted(w.agents)[0]
    w.goal_states[aid]={'target':'artifact:cutting_tool','created':w.tick}
    before=w.inventory[aid]['artifact:cutting_tool']
    w._execute_goal(aid)
    assert w.inventory[aid]['artifact:cutting_tool']==before
    assert w.execution_counts['blocked_knowledge']==1

def test_one_execution_per_agent_per_tick():
    w=world();aid=sorted(w.agents)[0]
    exp=Experiment(('wood','stone'),'cut',2);teach_known(w,aid,exp)
    w.inventory[aid]['wood']=2;w.inventory[aid]['stone']=2
    w.goal_states[aid]={'target':'artifact:cutting_tool','created':w.tick}
    w._execute_goal(aid);w._execute_goal(aid)
    assert w.execution_counts['craft']==1
    assert w.inventory[aid]['wood']==1

def test_composition_plan_only_uses_known_recipes():
    w=world();aid=sorted(w.agents)[0]
    exp=Experiment(('wood','fiber'),'bind',2);teach_known(w,aid,exp)
    plan=w.propose_plan(aid,'artifact:frame')
    assert plan.feasible
    assert [x.kind for x in plan.steps]==['acquire','acquire','craft']
