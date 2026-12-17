"""Headless primary-action audit and skill-executor audit."""
import argparse, csv, json
from pathlib import Path
from civilization.action_outcomes import OutcomeWorld, OutcomeConfig

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--steps',type=int,default=150)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--agents',type=int,default=20)
    p.add_argument('--out',default='results/v36')
    a=p.parse_args()
    w=OutcomeWorld(OutcomeConfig(seed=a.seed,initial_agents=a.agents,log_every=10))
    for _ in range(a.steps):w.step()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    summary={'tick':w.tick,'population':len(w.agents),'primary_actions':len(w.primary_audit),
             'skill_executor_events':len(w.audited_outcomes),
             'primary_statuses':dict(__import__('collections').Counter(e['status'] for e in w.primary_audit)),
             'scope':'primary_action_and_skill_executor_only; legacy background systems not globally audited'}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    for name,rows in [('primary_actions',w.primary_audit),('skill_outcomes',w.audited_outcomes)]:
        (out/(name+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf-8')
        if rows:
            with (out/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
                wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader()
                for row in rows:wr.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
