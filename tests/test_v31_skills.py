from civilization.parameterized_skills import SkillWorld,SkillConfig

def make_world():return SkillWorld(SkillConfig(seed=9,initial_agents=8))

def test_skill_learning_requires_agent():
    w=make_world()
    assert not w._record_skill(-999,'artifact:cutting_tool')
    i=next(iter(w.agents))
    assert w._record_skill(i,'artifact:cutting_tool')
    assert not w._record_skill(i,'artifact:cutting_tool')
    assert w.production_skills[i]['artifact:cutting_tool'].demonstrations==2

def test_teaching_requires_known_recipe():
    w=make_world(); ids=list(w.agents)[:2]
    w._record_skill(ids[0],'artifact:cutting_tool')
    assert not w.teach_skill(ids[0],ids[1],'artifact:cutting_tool')

def test_craft_events_create_skills():
    w=make_world();i=next(iter(w.agents))
    w.goal_events.append({'tick':w.tick,'kind':'goal_craft','agent':i,'product':'artifact:cutting_tool'})
    w._observe_completed_crafts()
    assert 'artifact:cutting_tool' in w.production_skills[i]
    w._observe_completed_crafts()
    assert w.production_skills[i]['artifact:cutting_tool'].demonstrations==1

def test_smoke():
    w=make_world()
    for _ in range(4):w.step()
    assert w.tick==4
