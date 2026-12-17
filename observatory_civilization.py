"""Live simulation with bounded timeline, NPC tracking and share-interaction network.

Run: python observatory_history.py --steps 3000 --snapshot-every 5
Replay: python observatory_history.py --load results/timeline
Requires numpy and matplotlib. Network edges are observed share events, not inferred friendships.
"""
import argparse
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Button, Slider
from civilization.core import Config, World
from civilization.timeline import Timeline
from civilization.analysis import analyze_timeline, frame_analysis, export_analysis

BG='#111827'; PANEL='#1f2937'; TEXT='#e5e7eb'; CYAN='#38bdf8'

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--agents',type=int,default=50)
    p.add_argument('--steps',type=int,default=3000)
    p.add_argument('--snapshot-every',type=int,default=5)
    p.add_argument('--max-frames',type=int,default=2000)
    p.add_argument('--interval',type=int,default=100)
    p.add_argument('--load',type=str,default=None,help='Replay an exported timeline directory')
    p.add_argument('--export',type=str,default='results/timeline')
    p.add_argument('--min-shares',type=int,default=2)
    args=p.parse_args()
    playback_only=bool(args.load)
    world=None if playback_only else World(Config(seed=args.seed,initial_agents=args.agents,log_every=args.snapshot_every))
    timeline=Timeline.load(args.load) if playback_only else Timeline(args.snapshot_every,args.max_frames)
    if world:timeline.capture(world,force=True)
    paused=[playback_only]; selected=[None]; index=[0]; speed=[1]; dragging=[False]
    fig=plt.figure(figsize=(16,9),facecolor=BG)
    gs=fig.add_gridspec(2,3,left=.055,right=.96,top=.88,bottom=.23,width_ratios=[1.4,1,1],hspace=.35,wspace=.32)
    ax_map=fig.add_subplot(gs[:,0]); ax_graph=fig.add_subplot(gs[0,1:]); ax_metrics=fig.add_subplot(gs[1,1:])
    for ax in (ax_map,ax_graph,ax_metrics):
        ax.set_facecolor(PANEL);ax.tick_params(colors=TEXT,labelsize=8)
        for spine in ax.spines.values():spine.set_color('#4b5563')
    fig.suptitle('ARTIFICIAL CIVILIZATION  /  EMERGENCE OBSERVATORY',color='white',fontsize=17,y=.965)
    ax_map.set_title('World — click an agent to track',color=TEXT)
    ax_graph.set_title('Social network — observed resource sharing',color=TEXT)
    ax_metrics.set_title('Population / sharing / communication',color=TEXT)
    food=ax_map.imshow(np.asarray(timeline.frames[0].food),origin='lower',cmap='YlGn',vmin=0,vmax=5,interpolation='nearest')
    dots=ax_map.scatter([],[],s=30,c=[],cmap='plasma',vmin=0,vmax=1,edgecolors='white',linewidths=.2,picker=5)
    highlight=ax_map.scatter([],[],s=220,facecolors='none',edgecolors='#22d3ee',linewidths=2)
    path_line,=ax_map.plot([],[],color='#22d3ee',alpha=.7,lw=1.2)
    line_pop,=ax_metrics.plot([],[],color=CYAN,label='Population')
    line_share,=ax_metrics.plot([],[],color='#4ade80',label='Shares')
    line_signal,=ax_metrics.plot([],[],color='#c084fc',label='Signals')
    ax_metrics.legend(facecolor=PANEL,labelcolor=TEXT,fontsize=8,loc='upper left')
    ax_metrics.grid(alpha=.15)
    status=fig.text(.055,.18,'',color=TEXT,fontsize=10)
    details=fig.text(.055,.145,'Select a dot to inspect its life history.',color='#93c5fd',fontsize=9)
    ax_slider=fig.add_axes([.16,.088,.73,.024]); seek=Slider(ax_slider,'Timeline',0,max(1,len(timeline.frames)-1),valinit=0,valstep=1,color=CYAN)
    ax_play=fig.add_axes([.055,.025,.10,.043]);btn_play=Button(ax_play,'Play' if playback_only else 'Pause')
    ax_save=fig.add_axes([.175,.025,.11,.043]);btn_save=Button(ax_save,'Export')
    ax_speed=fig.add_axes([.43,.035,.30,.02]);slider_speed=Slider(ax_speed,'Frames/step',1,15,valinit=1,valstep=1,color='#4ade80')
    event_text=fig.text(.055,.118,'',color='#fbbf24',fontsize=8)
    helptext=fig.text(.76,.04,'Drag timeline to rewind  |  Export to save',color='#9ca3af',fontsize=8)
    def toggle(_):
        paused[0]=not paused[0]
        btn_play.label.set_text('Play' if paused[0] else 'Pause')
    btn_play.on_clicked(toggle)
    def export(_):
        target=timeline.export(args.export)
        export_analysis(analyze_timeline(timeline,min_shares=args.min_shares),target/'analysis')
        helptext.set_text('Saved: '+str(target))
        fig.canvas.draw_idle()
    btn_save.on_clicked(export)
    slider_speed.on_changed(lambda v:speed.__setitem__(0,int(v)))
    def seek_to(v):
        index[0]=int(v)
        paused[0]=True
        btn_play.label.set_text('Play')
        refresh()
        fig.canvas.draw_idle()
    seek.on_changed(seek_to)
    def on_pick(event):
        if event.artist is not dots or not len(event.ind):return
        frame=timeline.frame(index[0]); i=int(event.ind[0])
        if i<len(frame.agents):
            selected[0]=frame.agents[i]['id'];refresh();fig.canvas.draw_idle()
    fig.canvas.mpl_connect('pick_event',on_pick)
    def refresh():
        frame=timeline.frame(index[0]); agents=frame.agents
        food.set_data(np.asarray(frame.food))
        if agents:
            dots.set_offsets(np.array([[a['x'],a['y']] for a in agents]))
            dots.set_array(np.array([a['sociality'] for a in agents]))
        else:
            dots.set_offsets(np.empty((0,2)));dots.set_array(np.array([]))
        chosen=timeline.agent_at(frame,selected[0])
        highlight.set_offsets(np.array([[chosen['x'],chosen['y']]]) if chosen else np.empty((0,2)))
        if selected[0] is not None:
            track=[v for v in timeline.agent_history.get(selected[0],[]) if v[0]<=frame.tick]
            path_line.set_data([t[1] for t in track],[t[2] for t in track])
            if chosen:
                details.set_text(f"NPC #{chosen['id']} | age {chosen['age']} | gen {chosen['generation']} | parent {chosen['parent']} | energy {chosen['energy']:.1f} | sociality {chosen['sociality']:.2f} | symbols {len(chosen['lexicon'])} | Q states {chosen['q_entries']}")
            else:
                details.set_text(f'NPC #{selected[0]} not alive at tick {frame.tick}; path shows earlier observations.')
        else:
            path_line.set_data([],[]);details.set_text('Click a dot to track position, ancestry and learning state.')
        current=frame_analysis(frame,min_shares=args.min_shares)
        event_text.set_text(f"Communities {len(current['communities'])} | Largest {current['largest_community']} | Symbol alignment {current['mean_symbol_agreement'] if current['mean_symbol_agreement'] is not None else 'N/A'}")
        ax_graph.clear();ax_graph.set_facecolor(PANEL)
        ax_graph.set_title('Cooperation communities — observed shares',color=TEXT)
        active={a['id']:a for a in agents}
        edges=[(u,v,n) for u,v,k,n in frame.edges if k=='share' and n>=args.min_shares and u in active and v in active]
        edges=sorted(edges,key=lambda e:-e[2])[:90]
        involved={v for u,v,_ in edges}|{u for u,v,_ in edges}
        if selected[0] in active:involved.add(selected[0])
        if not involved:
            ax_graph.text(.5,.5,'No observed share links among living agents',transform=ax_graph.transAxes,ha='center',color='#9ca3af')
        else:
            # Stable deterministic layout by ID, not physical position
            ids=sorted(involved); angles=np.linspace(0,2*np.pi,len(ids),endpoint=False)
            pos={i:(np.cos(a),np.sin(a)) for i,a in zip(ids,angles)}
            for u,v,n in edges:
                x1,y1=pos[u];x2,y2=pos[v]
                ax_graph.plot([x1,x2],[y1,y2],color='#4ade80',alpha=min(.8,.2+.12*n),lw=min(4,.6+.4*n))
            memberships={i:j for j,g in enumerate(current['communities']) for i in g}
            palette=['#fbbf24','#a78bfa','#4ade80','#fb7185','#38bdf8','#fdba74']
            for i in ids:
                x,y=pos[i];ax_graph.scatter(x,y,s=90 if i==selected[0] else 32,c='#22d3ee' if i==selected[0] else palette[memberships.get(i,0)%len(palette)],zorder=3)
                if i==selected[0]:ax_graph.annotate(str(i),(x,y),xytext=(5,5),textcoords='offset points',color=TEXT,fontsize=8)
        ax_graph.set_xlim(-1.2,1.2);ax_graph.set_ylim(-1.2,1.2);ax_graph.set_xticks([]);ax_graph.set_yticks([])
        visible=timeline.frames[:index[0]+1]
        xs=[f.tick for f in visible]
        for line,key in ((line_pop,'population'),(line_share,'shares'),(line_signal,'signals')):
            line.set_data(xs,[f.metrics[key] for f in visible])
        ax_metrics.relim();ax_metrics.autoscale_view();ax_metrics.set_xlim(0,max(10,frame.tick))
        status.set_text(f"Tick {frame.tick:,} | Living {len(agents)} | Shares {frame.metrics['shares']} | Signals {frame.metrics['signals']} | Accuracy {frame.metrics['signal_accuracy']:.1%} | {'PAUSED' if paused[0] else 'PLAYING'}")
    def animate(_):
        if not paused[0]:
            for __ in range(speed[0]):
                if playback_only:
                    if index[0]>=len(timeline.frames)-1:paused[0]=True;break
                    index[0]+=1
                else:
                    if index[0]<len(timeline.frames)-1:
                        index[0]+=1
                    else:
                        if world.tick>=args.steps or not world.agents:
                            paused[0]=True;break
                        for _ in range(args.snapshot_every):
                            if world.tick>=args.steps or not world.agents:break
                            world.step()
                        timeline.capture(world,force=True)
                        index[0]=len(timeline.frames)-1
        seek.valmax=max(1,len(timeline.frames)-1)
        seek.ax.set_xlim(seek.valmin,seek.valmax)
        if int(seek.val)!=index[0]:
            seek.eventson=False;seek.set_val(index[0]);seek.eventson=True
        btn_play.label.set_text('Play' if paused[0] else 'Pause')
        refresh()
    refresh()
    animation=FuncAnimation(fig,animate,interval=args.interval,cache_frame_data=False)
    plt.show()
    return animation
if __name__=='__main__':main()
