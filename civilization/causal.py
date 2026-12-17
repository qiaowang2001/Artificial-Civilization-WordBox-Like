"""Descriptive lineage, network transitions and randomized intervention summaries.
Interventions identify simulator-specific effects, not real-world human causality.
"""
from collections import Counter, defaultdict
from statistics import mean, stdev
from .analysis import frame_analysis


def cultural_lineage(timeline):
    events=getattr(timeline,'lineage_events',[])
    by_channel=Counter(e['kind'] for e in events)
    graph=defaultdict(set)
    for e in events:
        graph[e['source']].add(e['target'])
    return {'total_transmissions':len(events), 'by_channel':dict(by_channel),
            'unique_teachers':len(graph),
            'cross_generation':sum(e['kind']=='vertical' for e in events),
            'events':events}


def community_transitions(timeline,min_shares=2,min_size=3,overlap=.5):
    records=[frame_analysis(f,min_shares) for f in timeline.frames]
    changes=[]
    for before,after in zip(records,records[1:]):
        old=[set(x) for x in before['communities'] if len(x)>=min_size]
        new=[set(x) for x in after['communities'] if len(x)>=min_size]
        links={(i,j) for i,a in enumerate(old) for j,b in enumerate(new)
               if len(a&b)/max(1,min(len(a),len(b)))>=overlap}
        for j,b in enumerate(new):
            origins=[i for i,k in links if k==j]
            if not origins:changes.append({'tick':after['tick'],'kind':'community_appeared','members':sorted(b)})
            elif len(origins)>1:changes.append({'tick':after['tick'],'kind':'community_merged','from':len(origins),'members':sorted(b)})
        for i,a in enumerate(old):
            destinations=[j for k,j in links if k==i]
            if not destinations:changes.append({'tick':after['tick'],'kind':'community_disappeared','members':sorted(a)})
            elif len(destinations)>1:changes.append({'tick':after['tick'],'kind':'community_split','into':len(destinations),'members':sorted(a)})
    return changes


def reciprocal_pairs(events):
    directed=Counter((e['actor'],e['target']) for e in events if e.get('kind')=='share')
    pairs={tuple(sorted((u,v))) for u,v in directed}
    mutual=sum(directed.get((u,v),0)>0 and directed.get((v,u),0)>0 for u,v in pairs)
    return {'unique_pairs':len(pairs),'reciprocal_pairs':mutual,
            'reciprocity_fraction':mutual/len(pairs) if pairs else 0.0}


def aggregate_runs(rows):
    groups=defaultdict(list)
    for r in rows:groups[r['condition']].append(r)
    out={}
    for name,items in groups.items():
        out[name]={'n':len(items)}
        for metric in ('population','shares','signal_accuracy','peer_transmissions','mean_trust','reciprocity_fraction'):
            values=[float(x[metric]) for x in items]
            out[name][metric]={'mean':mean(values),'sd':stdev(values) if len(values)>1 else None}
    return out
