"""v0.7: inventory-backed infrastructure, recursive production goals, and prey ecology.

This is an explicit bounded agent-based model, not open-ended chemistry.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import json, math
from .ecosystem import EcosystemWorld, EcosystemConfig, RECIPES, STRUCTURES, Site

@dataclass
class EconomyConfig(EcosystemConfig):
    enable_logistics: bool = True
    enable_planning: bool = True
    enable_prey: bool = True
    prey_count: int = 16
    prey_birth_probability: float = .025
    prey_graze: float = .22
    grain_spoilage: float = .004
    granary_capacity: int = 100
    transfer_radius: int = 5
    logistics_probability: float = .45
    planned_craft_probability: float = .3
    max_prey: int = 70

@dataclass
class Prey:
    id: int
    x: int
    y: int
    energy: float = 5.0

class EconomyWorld(EcosystemWorld):
    def __init__(self, config=None):
        super().__init__(config or EconomyConfig())
        self.stores = {}  # structure index -> Counter of actual items
        self.prey = [Prey(i,self.rng.randrange(self.cfg.width),self.rng.randrange(self.cfg.height)) for i in range(self.cfg.prey_count if self.cfg.enable_prey else 0)]
        self.next_prey_id = len(self.prey)
        self.economy_stats = Counter()
        self.economy_events = []
        self.history[0].update(self.economy_metrics())

    def _log(self,kind,agent=None,**data):
        self.economy_stats[kind]+=1
        self.economy_events.append(dict(tick=self.tick,kind=kind,agent=agent,**data))

    def _structures_effect(self):
        # Replace v0.6 free-energy granary: grain must be withdrawn and consumed.
        for s in self.structures:
            if s.kind=='hut':
                for a in self.agents.values():
                    if abs(a.x-s.x)+abs(a.y-s.y)<=5:a.energy=min(32,a.energy+.035)
            elif s.kind=='well':
                for a in self.agents.values():
                    if abs(a.x-s.x)+abs(a.y-s.y)<=5:a.energy=min(32,a.energy+.025)

    def _nearest_granary(self,a):
        options=[(abs(s.x-a.x)+abs(s.y-a.y),j) for j,s in enumerate(self.structures) if s.kind=='granary']
        if not options:return None
        dist,j=min(options)
        return j if dist<=self.cfg.transfer_radius else None

    def deposit(self,agent_id,resource='grain',amount=1):
        if not self.cfg.enable_logistics or agent_id not in self.agents:return 0
        a=self.agents[agent_id];j=self._nearest_granary(a)
        if j is None or amount<=0:return 0
        inv=self.inventory[agent_id];store=self.stores.setdefault(j,Counter())
        room=max(0,self.cfg.granary_capacity-sum(store.values()))
        moved=min(int(amount),inv[resource],room)
        if moved:
            inv[resource]-=moved;store[resource]+=moved
            self._log('deposit',agent_id,structure=j,resource=resource,quantity=moved)
        return moved

    def withdraw(self,agent_id,resource='grain',amount=1):
        if not self.cfg.enable_logistics or agent_id not in self.agents:return 0
        j=self._nearest_granary(self.agents[agent_id])
        if j is None or amount<=0:return 0
        store=self.stores.setdefault(j,Counter())
        moved=min(int(amount),store[resource])
        if moved:
            store[resource]-=moved;self.inventory[agent_id][resource]+=moved
            self._log('withdraw',agent_id,structure=j,resource=resource,quantity=moved)
        return moved

    def _goal(self,i):
        # Explicit need-driven goals; structures are not magically instantiated.
        inv=self.inventory[i]
        nearby=[s.kind for s in self.structures if abs(s.x-self.agents[i].x)+abs(s.y-self.agents[i].y)<=8]
        if inv['grain']<2 and 'granary' in nearby:return 'grain'
        if 'hut' not in nearby:return 'hut_parts'
        if 'granary' not in nearby:return 'granary_parts'
        if 'workshop' not in nearby:return 'workshop_parts'
        return self.rng.choice(['basket','axe','pot','wall_parts'])

    def next_requirement(self,goal,inventory):
        """Recursive bill-of-materials planner; does not grant knowledge or resources.

        Returns (raw material, quantity) or (craftable recipe, 1), or None.
        """
        virtual=Counter(inventory)
        def visit(item,amount,stack):
            available=min(amount,virtual[item]);virtual[item]-=available
            missing=amount-available
            if not missing:return None
            if item not in RECIPES:return (item,missing)
            if item in stack:raise ValueError('recipe dependency cycle')
            ingredients=RECIPES[item][0]
            for k,n in ingredients.items():
                result=visit(k,n*missing,stack|{item})
                if result:return result
            return (item,missing)
        return visit(goal,1,set())

    def _plan_action(self,i):
        if not self.cfg.enable_planning:return
        goal=self._goal(i)
        required=self.next_requirement(goal,self.inventory[i])
        if required is None:
            if goal.endswith('_parts'):
                self._build(i)
            return
        item,amount=required
        if item in RECIPES:
            # Reuse v0.6 physical success/failure; planner only selects what to attempt.
            need,_,difficulty=RECIPES[item]
            inv=self.inventory[i]
            if not all(inv[k]>=v for k,v in need.items()):return
            self.experiment_attempts[i][item]+=1
            for k,v in need.items():inv[k]-=v
            self.agents[i].energy-=.14*difficulty
            p=min(.95,.42+.07*self.experiment_success[i][item]+(.15 if item in self.craft_knowledge[i] else 0))
            if self.rng.random()<p:
                inv[item]+=1;self.experiment_success[i][item]+=1
                if item not in self.craft_knowledge[i]:
                    self.craft_knowledge[i].add(item);self._eco_event('invention',i,item)
                self._eco_event('craft',i,item)
                self._log('planned_craft',i,recipe=item,goal=goal)
            else:self._eco_event('failed_experiment',i,item)
        else:
            # A local gather only; no teleportation or resource creation.
            a=self.agents[i]
            if item in self.resource_maps and self.resource_maps[item][a.y][a.x]>=1:
                self.resource_maps[item][a.y][a.x]-=1
                self.inventory[i][item]+=1
                a.energy-=.09
                self._log('planned_gather',i,resource=item,goal=goal)

    def _prey_step(self):
        if not self.cfg.enable_prey:return
        survivors=[]
        for p in self.prey:
            if self.rng.random()<.6:
                dx,dy=self.rng.choice([(1,0),(-1,0),(0,1),(0,-1),(0,0)])
                p.x=(p.x+dx)%self.cfg.width;p.y=(p.y+dy)%self.cfg.height
            # Prey graze grain in the shared finite ecosystem.
            cell=self.resource_maps['grain'][p.y][p.x]
            eaten=min(cell,self.cfg.prey_graze)
            self.resource_maps['grain'][p.y][p.x]-=eaten
            p.energy+=eaten*.35-.055
            if p.energy>0:survivors.append(p)
        self.prey=survivors
        if self.prey and len(self.prey)<self.cfg.max_prey and self.rng.random()<self.cfg.prey_birth_probability*len(self.prey):
            parent=self.rng.choice(self.prey)
            if parent.energy>5:
                parent.energy-=1
                self.prey.append(Prey(self.next_prey_id,parent.x,parent.y,3))
                self.next_prey_id+=1;self._log('prey_birth')
        # Predator encounters are limited by spatial overlap, never guaranteed.
        for predator in self.predators:
            targets=[p for p in self.prey if abs(p.x-predator.x)+abs(p.y-predator.y)<=1]
            if targets:
                victim=self.rng.choice(targets)
                self.prey.remove(victim)
                predator.energy+=1.5
                self._log('predator_hunt',prey=victim.id,predator=predator.id)

    def step(self):
        super().step()
        for j,s in enumerate(self.structures):
            if s.kind=='granary':self.stores.setdefault(j,Counter())
        for i in sorted(self.agents):
            if self.agents[i].energy<=3:continue
            if self.cfg.enable_planning and self.rng.random()<self.cfg.planned_craft_probability:self._plan_action(i)
            if self.cfg.enable_logistics and self.rng.random()<self.cfg.logistics_probability:
                if self.inventory[i]['grain']>=3:self.deposit(i,'grain',self.inventory[i]['grain']-1)
                elif self.inventory[i]['grain']==0:
                    if self.withdraw(i,'grain',1):
                        self.inventory[i]['grain']-=1
                        self.agents[i].energy=min(32,self.agents[i].energy+1.1)
                        self._log('stored_food_consumed',i)
        # Integer stock spoilage via Bernoulli per unit (not floor rounding).
        for j,stock in self.stores.items():
            n=stock['grain']
            lost=sum(self.rng.random()<self.cfg.grain_spoilage for _ in range(n))
            if lost:stock['grain']-=lost;self._log('spoilage',structure=j,quantity=lost)
        self._prey_step()
        if self.history and self.history[-1]['tick']==self.tick:self.history[-1].update(self.economy_metrics())

    def economy_metrics(self):
        return {'stored_grain':sum(s['grain'] for s in self.stores.values()),
                'prey':len(self.prey),'deposits':self.economy_stats['deposit'],
                'withdrawals':self.economy_stats['withdraw'],
                'planned_crafts':self.economy_stats['planned_craft'],
                'predator_hunts':self.economy_stats['predator_hunt']}

    def record(self):
        row=super().record()
        if hasattr(self,'stores'):row.update(self.economy_metrics())
        return row

    def save_economy(self,out):
        out=Path(out);out.mkdir(parents=True,exist_ok=True)
        self.save_ecosystem(out)
        (out/'economy_events.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in self.economy_events),encoding='utf-8')
        (out/'granary_stocks.json').write_text(json.dumps({str(k):dict(v) for k,v in self.stores.items()},indent=2),encoding='utf-8')
        (out/'prey.json').write_text(json.dumps([vars(p) for p in self.prey],indent=2),encoding='utf-8')
