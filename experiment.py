import argparse,csv
from pathlib import Path
from civilization import Config,World

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--steps',type=int,default=1000)
    p.add_argument('--seeds',type=int,default=5)
    p.add_argument('--out',default='results/experiment')
    args=p.parse_args()
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for condition,opts in [('full',{}),('no_communication',{'enable_communication':False}),
                           ('no_culture',{'enable_culture':False}),('no_cooperation',{'enable_cooperation':False})]:
        for seed in range(args.seeds):
            cfg=Config(seed=seed,steps=args.steps,**opts)
            w=World(cfg);w.run();w.save(out/condition/str(seed))
            rows.append({'condition':condition,'seed':seed,**w.history[-1]})
            print(condition,seed,'population',len(w.agents))
    with (out/'summary.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=rows[0].keys());wr.writeheader();wr.writerows(rows)
    print('Summary:',out/'summary.csv')

if __name__=='__main__':main()
