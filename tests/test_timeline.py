from civilization.core import Config,World
from civilization.timeline import Timeline

def test_timeline_export_and_load(tmp_path):
    w=World(Config(width=12,height=12,initial_agents=8,seed=3,log_every=2))
    t=Timeline(interval=2,max_frames=20)
    t.capture(w,force=True)
    for _ in range(12):
        w.step();t.capture(w)
    assert len(t.frames)==7
    assert t.frames[0].tick==0
    assert t.frames[-1].tick==12
    assert len(t.agent_history)>0
    t.export(tmp_path)
    r=Timeline.load(tmp_path)
    assert len(r.frames)==len(t.frames)
    assert r.frames[-1].agents==t.frames[-1].agents

def test_bounded_frames():
    w=World(Config(width=8,height=8,initial_agents=5,seed=4,log_every=1))
    t=Timeline(interval=1,max_frames=3)
    t.capture(w)
    for _ in range(7):
        w.step();t.capture(w)
    assert len(t.frames)==3
    assert t.frames[-1].tick==7
