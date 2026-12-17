from collections import Counter
from civilization.goal_actions import GoalWorld,GoalConfig
from civilization.open_discovery import Experiment

def setup_world():
    w=GoalWorld(GoalConfig(width=20,height=20,initial_agents=1,predator_count=0,allow_predators=False,seed=7,enable_goal_planning=False))
    i=next(iter(w.agents)); w.agents[i].energy=25
    return w,i

def test_unknown_recipe_cannot_be_used():
    w,i=setup_world()
    craft,missing=w._requirements(i,'artifact:cutting_tool')
    assert craft is None and missing is None

def test_known_recipe_requests_missing_material():
    w,i=setup_world()
    exp=Experiment(('wood','stone'),'cut',2)
    outcome=w.discovery.physics.evaluate(exp)
    assert outcome.success
    w.discovery.minds[i].knowledge[exp.signature]=dict(experiment=exp,outcome=outcome)
    w.inventory[i]=Counter({'wood':1})
    craft,missing=w._requirements(i,'artifact:cutting_tool')
    assert craft is None and missing=='stone'

def test_goal_gather_and_craft_consumes_stock():
    w,i=setup_world(); a=w.agents[i]
    exp=Experiment(('wood','stone'),'cut',2)
    outcome=w.discovery.physics.evaluate(exp)
    w.discovery.minds[i].knowledge[exp.signature]=dict(experiment=exp,outcome=outcome)
    w.inventory[i]=Counter({'wood':1})
    w.resource_maps['stone'][a.y][a.x]=3
    w.goal_states[i]=dict(target='artifact:cutting_tool',created=w.tick)
    w._execute_goal(i)
    assert w.inventory[i]['stone']==1
    w._execute_goal(i)
    assert w.inventory[i]['artifact:cutting_tool']==1
    assert w.inventory[i]['wood']==0 and w.inventory[i]['stone']==0

def test_no_goal_mode():
    w,i=setup_world();w.cfg.enable_goal_execution=False
    for _ in range(4):w.step()
    assert not w.goal_events
