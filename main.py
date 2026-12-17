import argparse
from dataclasses import replace
from civilization import Config,World

def main():
    p=argparse.ArgumentParser(description='Artificial Civilization v0.1')
    p.add_argument('--steps',type=int,default=1000)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--agents',type=int,default=50)
    p.add_argument('--size',type=int,default=64)
    p.add_argument('--out',default='results/baseline')
    p.add_argument('--no-communication',action='store_true')
    p.add_argument('--no-culture',action='store_true')
    p.add_argument('--no-cooperation',action='store_true')
    args=p.parse_args()
    if args.steps<0 or args.agents<1 or args.size<2: p.error('steps>=0, agents>=1, size>=2 required')
    cfg=Config(width=args.size,height=args.size,initial_agents=args.agents,steps=args.steps,seed=args.seed,
               enable_communication=not args.no_communication,
               enable_culture=not args.no_culture,
               enable_cooperation=not args.no_cooperation)
    w=World(cfg);w.run();w.save(args.out)
    print('Saved to:',args.out)
    print('Final metrics:',w.history[-1])

if __name__=='__main__':main()
