"""v0.8 settlement economies: home choice, specialization, local exchange and public projects.

Bounded ABM mechanisms, not evidence of human civilization emergence.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import json
from .economy import EconomyWorld, EconomyConfig
from .ecosystem import Site, RECIPES, STRUCTURES

JOBS = ('forager','artisan','builder','courier')

@dataclass
class SocietyConfig(EconomyConfig):
    enable_settlement: bool = True
    enable_specialization: bool = True
    enable_exchange: bool = True
    enable_public_projects: bool = True
    social_action_probability: float = .45
    home_radius: int = 7
    exchange_radius: int = 3
    project_radius: int = 6
    max_projects: int = 8
    project_cost: int = 3
    max_inventory_per_item: int = 16

class SocietyWorld(EconomyWorld):
    def __init__(self,config=None):
        super().__init__(config or SocietyConfig())
        self.homes = {i:(a.x,a.y) for i,a in self.agents.items()}
        self.jobs = {i:JOBS[i%len(JOBS)] for i in self.agents}
        self.trades = []
        self.projects = {}  # (cell_x,cell_y,kind) -> {contributors, parts}
        self.social_events = []
        self.social_stats = Counter()
        self.history[0].update(self.society_metrics())

    def _social_event(self,kind,agent=None,**fields):
        self.social_stats[kind]+=1
        self.social_events.append(dict(tick=self.tick,kind=kind,agent=agent,**fields))

    def _new_society_agents(self):
        for i,a in self.agents.items():
            if i not in self.homes:
                parent=a.parent
                self.homes[i]=self.homes.get(parent,(a.x,a.y))
                self.jobs[i]=self.jobs.get(parent,self.rng.choice(JOBS)) if self.cfg.enable_specialization else 'forager'
                self._social_event('home_inherited',i,parent=parent)

    def _near(self,a,b,radius):
        return abs(a.x-b.x)+abs(a.y-b.y)<=radius

    def _settle(self,i):
        a=self.agents[i]
        hx,hy=self.homes[i]
        if not self.cfg.enable_settlement:return
        # Prefer a nearby functioning settlement, else return to the inherited home.
        nearby=[s for s in self.structures if s.kind in ('hut','granary','well') and abs(s.x-a.x)+abs(s.y-a.y)<=self.cfg.home_radius]
        if nearby and self.rng.random()<.08:
            s=min(nearby,key=lambda s:abs(s.x-a.x)+abs(s.y-a.y))
            self.homes[i]=(s.x,s.y)
            self._social_event('home_changed',i,x=s.x,y=s.y)
            return
        if abs(a.x-hx)+abs(a.y-hy)>self.cfg.home_radius:
            # One step toward home; no teleportation.
            if a.x!=hx:a.x+=(1 if hx>a.x else -1)
            elif a.y!=hy:a.y+=(1 if hy>a.y else -1)
            self._social_event('homeward_move',i)

    def _trade(self,i):
        if not self.cfg.enable_exchange:return False
        a=self.agents[i]
        own=self.inventory[i]
        # Reciprocal barter with physically nearby agents, two items and no credit.
        partners=[j for j,b in self.agents.items() if j!=i and self._near(a,b,self.cfg.exchange_radius)]
        self.rng.shuffle(partners)
        for j in partners[:8]:
            other=self.inventory[j]
            offered=[r for r,n in own.items() if n>=3 and other[r]<2]
            wanted=[r for r,n in other.items() if n>=3 and own[r]<2]
            if not offered or not wanted:continue
            give=self.rng.choice(offered);take=self.rng.choice(wanted)
            if give==take:continue
            own[give]-=1;other[give]+=1
            other[take]-=1;own[take]+=1
            event=dict(tick=self.tick,a=i,b=j,gave=give,received=take)
            self.trades.append(event)
            self._social_event('barter',i,partner=j,gave=give,received=take)
            return True
        return False

    def _work(self,i):
        if not self.cfg.enable_specialization:return
        a=self.agents[i];job=self.jobs[i]
        if job=='forager':
            self._gather(i)
        elif job=='artisan':
            if self.cfg.enable_planning:self._plan_action(i)
            else:self._experiment(i)
        elif job=='builder':
            self._public_project(i)
        elif job=='courier':
            # Couriers physically bring grain to a nearby store, not instantly across the map.
            if self.inventory[i]['grain']>=2:
                self.deposit(i,'grain',1)
            elif self.inventory[i]['grain']==0:
                self.withdraw(i,'grain',1)

    def _public_project(self,i):
        if not self.cfg.enable_public_projects:return False
        a=self.agents[i];inv=self.inventory[i]
        # Use one of the existing structure components. No free materials.
        kind=next((k for k in ('hut','granary','well','workshop') if inv[STRUCTURES[k]]>0),None)
        if kind is None:
            if self.cfg.enable_planning:self._plan_action(i)
            return False
        hx,hy=self.homes[i]
        if abs(a.x-hx)+abs(a.y-hy)>self.cfg.project_radius:return False
        key=(hx//5,hy//5,kind)
        if key not in self.projects and len(self.projects)>=self.cfg.max_projects:return False
        project=self.projects.setdefault(key,{'parts':0,'contributors':set()})
        inv[STRUCTURES[kind]]-=1
        project['parts']+=1;project['contributors'].add(i)
        self._social_event('project_contribution',i,project=list(key))
        if project['parts']>=self.cfg.project_cost:
            sx=min(self.cfg.width-1,key[0]*5+2)
            sy=min(self.cfg.height-1,key[1]*5+2)
            self.structures.append(Site(sx,sy,kind,sorted(project['contributors']),self.tick))
            self._social_event('public_structure',i,structure_kind=kind,builders=len(project['contributors']))
            del self.projects[key]
        return True

    def step(self):
        super().step()
        self._new_society_agents()
        for i in sorted(self.agents):
            if self.agents[i].energy<=3:continue
            if self.cfg.enable_settlement:self._settle(i)
            if self.rng.random()<self.cfg.social_action_probability:
                self._work(i)
            if self.cfg.enable_exchange and self.rng.random()<self.cfg.social_action_probability*.45:
                self._trade(i)
        if self.history and self.history[-1]['tick']==self.tick:
            self.history[-1].update(self.society_metrics())

    def society_metrics(self):
        job_counts=Counter(self.jobs[i] for i in self.agents if i in self.jobs)
        homes=Counter((x//5,y//5) for i,(x,y) in self.homes.items() if i in self.agents)
        return {'barters':len(self.trades),'public_structures':self.social_stats['public_structure'],
                'active_projects':len(self.projects),'home_clusters':sum(n>=3 for n in homes.values()),
                'largest_home_cluster':max(homes.values(),default=0),
                **{'job_'+k:job_counts[k] for k in JOBS}}

    def record(self):
        row=super().record()
        if hasattr(self,'jobs'):row.update(self.society_metrics())
        return row

    def save_society(self,out):
        out=Path(out);out.mkdir(parents=True,exist_ok=True)
        self.save_economy(out)
        (out/'social_events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in self.social_events),encoding='utf-8')
        (out/'trades.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in self.trades),encoding='utf-8')
        (out/'society_state.json').write_text(json.dumps({'homes':self.homes,'jobs':self.jobs,'projects':[
            {'cell':list(k),'parts':v['parts'],'contributors':sorted(v['contributors'])} for k,v in self.projects.items()],
            'metrics':self.society_metrics()},indent=2),encoding='utf-8')
