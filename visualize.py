import argparse,csv
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--csv',default='results/baseline/metrics.csv')
    p.add_argument('--out',default='results/baseline/plot.png')
    a=p.parse_args()
    try:import matplotlib.pyplot as plt
    except ImportError:raise SystemExit('Install matplotlib: pip install matplotlib')
    with open(a.csv,newline='') as f:rows=list(csv.DictReader(f))
    t=[int(r['tick']) for r in rows]
    fig,axs=plt.subplots(3,1,figsize=(10,9),sharex=True)
    for ax,key,title in zip(axs,['population','signal_accuracy','shares'],['Population','Cumulative signal accuracy','Cumulative resource-sharing events']):
        ax.plot(t,[float(r[key]) for r in rows]);ax.set_ylabel(title);ax.grid(alpha=.25)
    axs[-1].set_xlabel('Simulation step')
    fig.tight_layout();Path(a.out).parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(a.out,dpi=140);print(a.out)

if __name__=='__main__':main()
