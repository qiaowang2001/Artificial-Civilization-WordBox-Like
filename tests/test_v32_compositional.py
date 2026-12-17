from collections import Counter
from types import SimpleNamespace
from civilization.compositional_skills import ConditionalSkillPlanner,CompositionalWorld,CompositionalConfig

def recipe(signature,inputs,product):
    return {'experiment':SimpleNamespace(signature=signature,inputs=tuple(inputs)),
            'outcome':SimpleNamespace(success=True,product=product)}

def test_multistep_plan():
    k={'a':recipe('a',['wood','fiber'],'frame'),
       'b':recipe('b',['frame','clay'],'artifact:storage')}
    plan=ConditionalSkillPlanner.build('artifact:storage',Counter(),k)
    assert plan.feasible
    assert [s.kind for s in plan.steps]==['acquire','acquire','craft','acquire','craft']
    assert [s.item for s in plan.steps if s.kind=='craft']==['frame','artifact:storage']

def test_no_knowledge_no_hidden_recipe():
    p=ConditionalSkillPlanner.build('artifact:storage',Counter(),{})
    assert not p.feasible and p.reason=='cycle_or_depth_limit'
    assert not p.steps

def test_cycles_blocked():
    k={'a':recipe('a',['b'],'a'),'b':recipe('b',['a'],'b')}
    p=ConditionalSkillPlanner.build('a',Counter(),k)
    assert not p.feasible and p.reason=='cycle_or_depth_limit'

def test_no_material_mutation():
    stock=Counter({'wood':2})
    k={'a':recipe('a',['wood'],'artifact:tool')}
    ConditionalSkillPlanner.build('artifact:tool',stock,k)
    assert stock==Counter({'wood':2})

def test_world_smoke():
    w=CompositionalWorld(CompositionalConfig(seed=9,initial_agents=8,plan_interval=1))
    for _ in range(3):w.step()
    assert w.tick==3
