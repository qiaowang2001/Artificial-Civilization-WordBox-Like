from civilization.world_model import ExperienceModel,Outcome
from civilization.planning_learning import PlanningWorld,PlanningConfig

def outcome(t,kind,reward=1):return Outcome(t,1,('healthy',False,False),kind,'success','ok',0,reward)

def test_empirical_mean():
    m=ExperienceModel();m.record(outcome(1,'base',2));m.record(outcome(2,'base',4))
    assert m.predict(('healthy',False,False),'base')==(3,2)

def test_skill_sequence_repetition():
    m=ExperienceModel()
    for t,a in [(1,'base'),(2,'need'),(3,'base'),(4,'need')]:m.record(outcome(t,a))
    s=m.best_skill(('healthy',False,False),['base','need'])
    assert s is not None and s.demonstrations==2

def test_blocked_does_not_create_skill():
    m=ExperienceModel();m.record(outcome(1,'base'))
    m.record(Outcome(2,1,('healthy',False,False),'need','blocked','no_material',0,-1))
    assert not m.skills

def test_world_smoke():
    w=PlanningWorld(PlanningConfig(seed=3,initial_agents=6))
    for _ in range(3):w.step()
    assert w.planning_metrics()['observed_outcomes']>0
