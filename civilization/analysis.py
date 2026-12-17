"""Observational social/cultural analytics. No causal or anthropological claims."""
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
import json
from pathlib import Path


def components(nodes, edges):
    parent = {x:x for x in nodes}
    def root(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    for u,v,*_ in edges:
        if u not in parent or v not in parent: continue
        a,b=root(u),root(v)
        if a!=b:parent[max(a,b)]=min(a,b)
    groups=defaultdict(list)
    for n in nodes:groups[root(n)].append(n)
    return sorted((sorted(v) for v in groups.values()),key=lambda v:(-len(v),v[0]))


def frame_analysis(frame, min_shares=2):
    agents={a['id']:a for a in frame.agents}
    edges=[(u,v,n) for u,v,k,n in frame.edges if k=='share' and n>=min_shares and u in agents and v in agents]
    groups=components(agents,edges)
    connected=[g for g in groups if len(g)>1]
    lex=Counter((str(s),int(d)) for a in agents.values() for s,d in a.get('lexicon',{}).items())
    symbol_counts=defaultdict(Counter)
    for (s,d),n in lex.items():symbol_counts[s][d]+=n
    agreements={s:round(max(counts.values())/sum(counts.values()),3) for s,counts in symbol_counts.items()}
    gen=defaultdict(list)
    for a in agents.values():gen[a.get('generation',0)].append(a)
    return {'tick':frame.tick,'population':len(agents),'share_edges':len(edges),
            'cooperating_agents':len(set(x for u,v,_ in edges for x in (u,v))),
            'communities':connected,'largest_community':max((len(g) for g in connected),default=0),
            'lexicon_assignments':sum(lex.values()),'symbol_agreement':agreements,
            'mean_symbol_agreement':round(sum(agreements.values())/len(agreements),3) if agreements else None,
            'generation_counts':{str(k):len(v) for k,v in sorted(gen.items())},
            'lexicon_by_generation':{str(k):round(sum(len(a.get('lexicon',{})) for a in v)/len(v),3) for k,v in sorted(gen.items())}}


def analyze_timeline(timeline,min_shares=2, min_community=3, persistence=3, agreement=.7):
    series=[frame_analysis(f,min_shares) for f in timeline.frames]
    milestones=[]
    def add(tick,kind,detail):milestones.append({'tick':tick,'kind':kind,'detail':detail})
    # Persistent communities: overlap >= 50% of smaller group across consecutive snapshots.
    active={}; next_id=0; prev_groups=[]
    community_history=[]
    for record in series:
        groups=record['communities']; new={}; used=set()
        for g in groups:
            candidates=sorted(((len(set(g)&set(old))/max(1,min(len(g),len(old))),cid) for cid,old in prev_groups if cid not in used),reverse=True)
            if candidates and candidates[0][0]>=.5:
                cid=candidates[0][1];used.add(cid)
                start,streak,announced=active.get(cid,(record['tick'],0,False))
                streak+=1
            else:
                cid=next_id;next_id+=1;start=record['tick'];streak=1;announced=False
            if len(g)<min_community:
                streak=0
            if len(g)>=min_community and streak>=persistence and not announced:
                add(record['tick'],'persistent_cooperation',f'Community {cid}: {len(g)} living members, {streak} consecutive sampled frames')
                announced=True
            new[cid]=(start,streak,announced)
            community_history.append({'tick':record['tick'],'community_id':cid,'members':g,'size':len(g),'streak':streak})
        active=new;prev_groups=list(zip([c for c in new],groups))
    # Agreement is descriptive, not proof of a language. Only count if multiple assignments.
    announced=set()
    for f,r in zip(timeline.frames,series):
        counts=Counter(str(s) for a in f.agents for s in a.get('lexicon',{}))
        for s,val in r['symbol_agreement'].items():
            if s not in announced and counts[s]>=5 and val>=agreement:
                add(r['tick'],'symbol_alignment',f'Symbol {s}: {val:.0%} agreement across {counts[s]} lexicon entries')
                announced.add(s)
    milestones.sort(key=lambda x:(x['tick'],x['kind']))
    return {'series':series,'milestones':milestones,'community_history':community_history,
            'parameters':{'min_shares':min_shares,'min_community':min_community,'persistence':persistence,'agreement':agreement}}


def export_analysis(report,folder):
    path=Path(folder);path.mkdir(parents=True,exist_ok=True)
    for key in ('series','milestones','community_history'):
        (path/(key+'.json')).write_text(json.dumps(report[key],ensure_ascii=False,indent=2),encoding='utf-8')
    (path/'analysis_parameters.json').write_text(json.dumps(report['parameters'],indent=2),encoding='utf-8')
    return path
