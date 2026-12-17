"""v1.3: local food logistics, village membership and seasonal reserves.
Explicit bounded agent-based mechanisms; no automatic claims of emergent institutions.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from .geography import GeographyWorld, GeographyConfig
from .ecosystem import Site

@dataclass
class VillageConfig(GeographyConfig):
    enable_village_economy: bool = True
    village_radius: int = 7
    village_min_residents: int = 3
    food_reserve_target: int = 12
    farm_work_probability: float = .22
    village_logistics_probability: float = .65
    construction_probability: float = .06
    granary_part_cost: int = 3

class VillageWorld(GeographyWorld):
    def __init__(self,config=None):
        super().__init__(config or VillageConfig())
        self.village_events=[]
        self.village_stats=Counter()
        self.village_projects={}  # home cell -> contributed real granary_parts
        self.village_history=[]
        self._record_village()

    def _village_event(self,kind,agent=None,**kw):
        self.village_stats[kind]+=1
        self.village_events.append(dict(tick=self.tick,kind=kind,agent=agent,**kw))

    def villages(self):
        """Stable spatial home clusters, not political governments."""
        groups={}
        for i in sorted(self.agents):
            x,y=self.homes.get(i,(self.agents[i].x,self.agents[i].y))
            key=(x//5,y//5)
            groups.setdefault(key,[]).append(i)
        result=[]
        for key,members in sorted(groups.items()):
            if len(members)<self.cfg.village_min_residents:continue
            x=min(self.cfg.width-1,key[0]*5+2);y=min(self.cfg.height-1,key[1]*5+2)
            nearby=[(j,s) for j,s in enumerate(self.structures) if abs(s.x-x)+abs(s.y-y)<=self.cfg.village_radius]
            granaries=[j for j,s in nearby if s.kind=='granary']
            result.append(dict(id=f'{key[0]}_{key[1]}',x=x,y=y,residents=len(members),members=members,
                buildings=len(nearby),granaries=len(granaries),stored_grain=sum(self.stores.get(j,Counter())['grain'] for j in granaries),
                status='village' if granaries and len(members)>=5 else 'camp'))
        return result

    def _local_granary(self,i):
        a=self.agents[i]
        options=[(abs(a.x-s.x)+abs(a.y-s.y),j,s) for j,s in enumerate(self.structures) if s.kind=='granary']
        if not options:return None
        d,j,s=min(options)
        return (j,s) if d<=self.cfg.village_radius else None

    def _village_food(self,i):
        a=self.agents[i]; inv=self.inventory[i]
        near=self._local_granary(i)
        if not near:return
        j,s=near
        stock=self.stores.setdefault(j,Counter())
        # Retain seeds and emergency rations; transfer only actual grain.
        if inv['grain']>=4 and stock['grain']<self.cfg.food_reserve_target:
            moved=self.deposit(i,'grain',min(inv['grain']-2,3))
            if moved:self._village_event('village_deposit',i,quantity=moved,granary=j)
        elif inv['grain']==0 and a.energy<18 and stock['grain']>0:
            moved=self.withdraw(i,'grain',1)
            if moved:
                inv['grain']-=1
                a.energy=min(32,a.energy+1.1)
                self._village_event('village_food_consumed',i,quantity=1,granary=j)

    def _farm_work(self,i):
        a=self.agents[i];inv=self.inventory[i]
        pos=(a.x,a.y)
        if pos in self.farms:
            if self.farms[pos]['crop']>=1:self.harvest(i)
            return
        # Seed grain is consumed by the existing planting rule.
        if inv['grain']>=self.cfg.farm_cost_grain+2 and self.season in ('spring','summer'):
            if self.plant(i):self._village_event('village_plant',i)

    def _construction(self,i):
        """Build a granary only with contributed, physically owned components."""
        inv=self.inventory[i]
        a=self.agents[i]
        if inv['granary_parts']<=0:return
        hx,hy=self.homes.get(i,(a.x,a.y))
        if abs(a.x-hx)+abs(a.y-hy)>self.cfg.village_radius:return
        key=(hx//5,hy//5)
        p=self.village_projects.setdefault(key,{'parts':0,'contributors':set()})
        inv['granary_parts']-=1;p['parts']+=1;p['contributors'].add(i)
        self._village_event('village_contribution',i,cell=list(key))
        if p['parts']>=self.cfg.granary_part_cost:
            x,y=self._nearest_land(min(self.cfg.width-1,key[0]*5+2),min(self.cfg.height-1,key[1]*5+2))
            if not any(s.kind=='granary' and abs(s.x-x)+abs(s.y-y)<=3 for s in self.structures):
                self.structures.append(Site(x,y,'granary',sorted(p['contributors']),self.tick))
                self.stores[len(self.structures)-1]=Counter()
                self._village_event('village_granary_completed',i,contributors=len(p['contributors']))
            del self.village_projects[key]

    def _record_village(self):
        metrics=self.village_metrics()
        self.village_history.append(dict(tick=self.tick,**metrics))
        if self.history and self.history[-1]['tick']==self.tick:self.history[-1].update(metrics)

    def village_metrics(self):
        settlements=self.villages()
        return dict(camps=sum(v['status']=='camp' for v in settlements),
            villages=sum(v['status']=='village' for v in settlements),
            village_residents=sum(v['residents'] for v in settlements),
            village_grain=sum(v['stored_grain'] for v in settlements),
            village_deposits=self.village_stats['village_deposit'],
            village_meals=self.village_stats['village_food_consumed'],
            village_builds=self.village_stats['village_granary_completed'],
            village_harvest=self.geography_stats['harvest'])

    def step(self):
        super().step()
        if self.cfg.enable_village_economy:
            for i in sorted(self.agents):
                if self.agents[i].energy<=3:continue
                if self.rng.random()<self.cfg.farm_work_probability:self._farm_work(i)
                if self.rng.random()<self.cfg.village_logistics_probability:self._village_food(i)
                if self.rng.random()<self.cfg.construction_probability:self._construction(i)
        self._record_village()
