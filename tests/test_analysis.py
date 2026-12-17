from civilization.analysis import components,frame_analysis,analyze_timeline
from civilization.timeline import Snapshot,Timeline

def make_frame(t,edges,lex=None):
    agents=[{'id':i,'lexicon':(lex or {}).get(i,{}),'generation':i%2} for i in (1,2,3,4)]
    return Snapshot(t,[],agents,{},edges)

def test_components():
    assert components([1,2,3,4],[(1,2,1),(2,3,1)])==[[1,2,3],[4]]

def test_observed_groups_and_symbol():
    f=make_frame(0,[[1,2,'share',3],[2,3,'share',2]],{1:{'0':2},2:{'0':2},3:{'0':1}})
    r=frame_analysis(f)
    assert r['communities']==[[1,2,3]]
    assert r['symbol_agreement']['0']==.667

def test_persistent_milestone_and_export(tmp_path):
    t=Timeline()
    t.frames=[make_frame(i,[[1,2,'share',2],[2,3,'share',3]]) for i in (0,10,20,30)]
    report=analyze_timeline(t,persistence=3)
    assert any(m['kind']=='persistent_cooperation' and m['tick']==20 for m in report['milestones'])
    from civilization.analysis import export_analysis
    export_analysis(report,tmp_path)
    assert (tmp_path/'milestones.json').exists()

def test_no_false_language_milestone():
    t=Timeline();t.frames=[make_frame(0,[],{1:{'1':0}})]
    assert not any(m['kind']=='symbol_alignment' for m in analyze_timeline(t)['milestones'])
