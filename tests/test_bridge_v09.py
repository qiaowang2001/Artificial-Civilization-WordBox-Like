from server_v09 import Bridge

def test_snapshot_and_edit():
    b=Bridge(agents=3,predators=1,prey=2)
    initial=b.snapshot()
    assert initial['population']==3
    assert len(initial['food'])==initial['height']
    b.command({'cmd':'spawn','x':2,'y':2})
    assert len(b.world.agents)==4
    b.command({'cmd':'food','x':2,'y':2})
    assert b.world.food[2][2]>=initial['food'][2][2]+4.9

def test_replay_and_reset():
    b=Bridge(agents=3)
    b.command({'cmd':'step'})
    assert b.world.tick==1
    assert b.command({'cmd':'history','index':0})['state']['tick']==0
    assert b.command({'cmd':'history','index':1})['state']['tick']==1
    b.command({'cmd':'reset'})
    assert b.world.tick==0
    assert len(b.snapshots)==1

def test_bounds_and_capacity():
    b=Bridge(agents=2)
    b.command({'cmd':'spawn','x':-1,'y':2})
    b.command({'cmd':'food','x':999,'y':999})
    assert len(b.world.agents)==2
