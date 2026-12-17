"""Generate historical community/cultural analysis from a saved timeline or fresh run."""
import argparse
from civilization.core import World,Config
from civilization.timeline import Timeline
from civilization.analysis import analyze_timeline,export_analysis

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--load',default=None)
    p.add_argument('--steps',type=int,default=2000)
    p.add_argument('--snapshot-every',type=int,default=10)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--out',default='results/civilization_analysis')
    p.add_argument('--min-shares',type=int,default=2)
    p.add_argument('--min-community',type=int,default=3)
    p.add_argument('--persistence',type=int,default=3)
    args=p.parse_args()
    if args.load: timeline=Timeline.load(args.load)
    else:
        world=World(Config(seed=args.seed))
        timeline=Timeline(args.snapshot_every,max(2,args.steps//args.snapshot_every+3))
        timeline.capture(world,force=True)
        for _ in range(args.steps):
            if not world.agents:break
            world.step();timeline.capture(world)
        timeline.capture(world,force=True)
        timeline.export(args.out+'/timeline')
    report=analyze_timeline(timeline,args.min_shares,args.min_community,args.persistence)
    export_analysis(report,args.out)
    print('Frames:',len(timeline.frames),'Milestones:',len(report['milestones']))
    for m in report['milestones'][:15]:print(m['tick'],m['kind'],m['detail'])
    print('Saved to',args.out)
if __name__=='__main__':main()
