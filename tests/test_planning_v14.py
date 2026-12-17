from collections import Counter
from civilization.planning import PlanningWorld,PlanningConfig
from civilization.ecosystem import RECIPES


def world():
    return PlanningWorld(PlanningConfig(seed=3,initial_agents=8,predator_count=0,prey_count=0))


def test_raw_bill():
    w=world()
    bill=w._bill('granary_parts',2)
    assert bill==Counter({'wood':16,'clay':8,'fiber':4})


def test_no_free_crafting():
    w=world();pool=Counter({'wood':7,'clay':8,'fiber':4})
    before=pool.copy()
    assert not w._produce('granary_parts',pool,0)
    assert pool==before


def test_crafting_conserves_recipe_inputs():
    w=world();pool=w._bill('granary_parts')
    assert w._produce('granary_parts',pool,0)
    assert pool['granary_parts']==1
    assert all(pool[r]==0 for r in ('wood','clay','fiber'))


def test_completed_project_requires_real_delivered_resources():
    w=world();key=(0,0);hub=w._hub(key)
    members=list(w.agents)[:3]
    for i in members:
        w.homes[i]=hub
        w.agents[i].x,w.agents[i].y=hub
        w.agents[i].energy=30
    # No inventory or raw resources in pool means no instant building.
    w._project_step(key,members)
    assert w.planning_stats['work_granary_completed']==0
    # Supplying exactly the required raw resources to project pool allows construction.
    w.collective_projects[key]['pool']=w._bill('granary_parts',w.cfg.project_target_parts)
    w._project_step(key,members)
    assert w.planning_stats['work_granary_completed']==1
    assert any(s.kind=='granary' for s in w.structures)


def test_disable_planning():
    w=PlanningWorld(PlanningConfig(seed=3,initial_agents=8,predator_count=0,prey_count=0,enable_collective_planning=False))
    for _ in range(3):w.step()
    assert not w.collective_projects
