"""v0.6: bounded material physics, multistep crafting, settlements and wildlife."""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import csv, json, math
from .innovation_world import InnovationWorld, InnovationConfig

RESOURCES = ('wood','stone','fiber','clay','ore','water','grain','reeds','herbs')
# Inputs are consumed; output can be a component, tool, or construction material.
# Multiple recipes can share outputs, enabling alternative technological paths.
RECIPES = {
 'cord':({'fiber':2},'twist',1),
 'plank':({'wood':2},'split',1),
 'stone_blade':({'stone':2},'chip',1),
 'basket':({'reeds':2,'cord':1},'weave',2),
 'axe':({'wood':1,'stone_blade':1,'cord':1},'bind',2),
 'kiln':({'clay':3,'stone':2},'fire',3),
 'brick':({'clay':2,'wood':1},'fire',2),
 'pot':({'clay':2,'kiln':1},'fire',2),
 'granary_parts':({'plank':3,'brick':2,'cord':1},'assemble',3),
 'hut_parts':({'plank':2,'fiber':2,'cord':1},'assemble',2),
 'wall_parts':({'stone':3,'brick':2},'assemble',3),
 'well_parts':({'stone':3,'plank':1},'assemble',3),
 'workshop_parts':({'plank':3,'stone_blade':1,'brick':2},'assemble',4),
}
STRUCTURES = {'hut':'hut_parts','granary':'granary_parts','wall':'wall_parts','well':'well_parts','workshop':'workshop_parts'}

@dataclass
class EcosystemConfig(InnovationConfig):
    resource_regrowth: float = .025
    predator_count: int = 7
    predator_damage: float = 1.4
    predator_move_probability: float = .6
    gather_probability: float = .48
    craft_probability: float = .25
    build_probability: float = .22
    village_min_structures: int = 3
    city_min_structures: int = 12
    city_min_population: int = 15
    allow_predators: bool = True
    allow_crafting: bool = True
    allow_cooperative_building: bool = True

@dataclass
class Predator:
    id: int
    x: int
    y: int
    energy: float = 12.0

@dataclass
class Site:
    x: int
    y: int
    kind: str
    builders: list = field(default_factory=list)
    tick: int = 0

class EcosystemWorld(InnovationWorld):
    def __init__(self, config=None):
        super().__init__(config or EcosystemConfig())
        self.resource_maps = {r:[[self.rng.uniform(0,3) for _ in range(self.cfg.width)] for _ in range(self.cfg.height)] for r in RESOURCES}
        self.inventory = {i:Counter() for i in self.agents}
        self.craft_knowledge = {i:set() for i in self.agents}
        self.experiment_attempts = defaultdict(Counter)
        self.experiment_success = defaultdict(Counter)
        self.structures = []
        self.build_contributions = defaultdict(Counter)
        self.build_participants = defaultdict(set)
        self.predators = [Predator(i,self.rng.randrange(self.cfg.width),self.rng.randrange(self.cfg.height)) for i in range(self.cfg.predator_count if self.cfg.allow_predators else 0)]
        self.eco_events=[]
        self.eco_stats=Counter()
        self.history[0].update(self.eco_metrics())

    def _new_agents(self):
        for i,a in self.agents.items():
            if i not in self.inventory:
                self.inventory[i]=Counter()
                self.craft_knowledge[i]=set()
                if a.parent in self.craft_knowledge and self.cfg.enable_technology_inheritance:
                    self.craft_knowledge[i].update(self.craft_knowledge[a.parent])
                    for recipe in self.craft_knowledge[i]:
                        self._eco_event('knowledge_inherited',i,recipe,source=a.parent)

    def _eco_event(self,kind,agent,subject,**extra):
        self.eco_events.append({'tick':self.tick,'kind':kind,'agent':agent,'subject':subject,**extra})
        self.eco_stats[kind]+=1

    def _gather(self,i):
        a=self.agents[i]
        available=[r for r in RESOURCES if self.resource_maps[r][a.y][a.x]>=1]
        if not available:return
        # Target understocked resources, with local observation only.
        resource=max(available,key=lambda r:(2-self.inventory[i][r],self.resource_maps[r][a.y][a.x],self.rng.random()*.05))
        self.resource_maps[resource][a.y][a.x]-=1
        self.inventory[i][resource]+=1
        a.energy-=.09
        self._eco_event('gather',i,resource)

    def _experiment(self,i):
        if not self.cfg.allow_crafting:return
        a=self.agents[i]; inv=self.inventory[i]
        feasible=[key for key,(need,_,_) in RECIPES.items() if all(inv[k]>=v for k,v in need.items())]
        if not feasible:return
        # Experience-guided upper confidence bound: successes, exploration and inventory availability.
        total=1+sum(self.experiment_attempts[i].values())
        def score(key):
            n=self.experiment_attempts[i][key]
            mean=self.experiment_success[i][key]/max(1,n)
            return mean+1.3*math.sqrt(math.log(total+1)/(n+1))+self.rng.random()*.03
        key=max(feasible,key=score)
        self.experiment_attempts[i][key]+=1
        need,operation,difficulty=RECIPES[key]
        a.energy-=.14*difficulty
        # Unknown recipes are tested against world physics; success is stochastic and costs materials.
        for r,n in need.items():inv[r]-=n
        probability=min(.95,.42+.07*self.experiment_success[i][key]+(.15 if key in self.craft_knowledge[i] else 0))
        success=self.rng.random()<probability
        if success:
            inv[key]+=1
            self.experiment_success[i][key]+=1
            if key not in self.craft_knowledge[i]:
                self.craft_knowledge[i].add(key)
                self._eco_event('invention',i,key)
            self._eco_event('craft',i,key)
        else:
            self._eco_event('failed_experiment',i,key)

    def _teach(self,i):
        if not self.cfg.enable_technology_teaching or not self.craft_knowledge[i]:return
        a=self.agents[i]
        neighbors=[b for b in self.nearby(a) if b.id in self.craft_knowledge]
        if not neighbors:return
        b=self.rng.choice(neighbors)
        missing=sorted(self.craft_knowledge[i]-self.craft_knowledge[b.id])
        if missing and self.rng.random()<self.cfg.teaching_probability:
            recipe=self.rng.choice(missing)
            self.craft_knowledge[b.id].add(recipe)
            self._eco_event('knowledge_taught',b.id,recipe,source=i)

    def _build(self,i):
        inv=self.inventory[i]
        parts=[(name,component) for name,component in STRUCTURES.items() if inv[component]>=1]
        if not parts:return
        a=self.agents[i]
        # Construction requires multiple contributions, making collaboration functionally useful.
        name,component=self.rng.choice(parts)
        inv[component]-=1
        key=(a.x//5,a.y//5,name)
        self.build_contributions[key][i]+=1
        self.build_participants[key].add(i)
        self._eco_event('construction_contribution',i,name,site=list(key))
        required=2 if name in ('hut','wall') else 3
        if sum(self.build_contributions[key].values())>=required:
            if self.cfg.allow_cooperative_building or len(self.build_participants[key])==1:
                self.structures.append(Site(key[0]*5+2,key[1]*5+2,name,sorted(self.build_participants[key]),self.tick))
                self._eco_event('structure_completed',i,name,builders=sorted(self.build_participants[key]))
                del self.build_contributions[key];del self.build_participants[key]

    def _structures_effect(self):
        for site in self.structures:
            local=[a for a in self.agents.values() if abs(a.x-site.x)+abs(a.y-site.y)<=5]
            if site.kind=='hut':
                for a in local:a.energy=min(32,a.energy+.035)
            elif site.kind=='granary':
                for a in local:a.energy=min(32,a.energy+.055)
            elif site.kind=='well':
                for a in local:a.energy=min(32,a.energy+.025)
            elif site.kind=='workshop':
                for a in local:
                    if a.id in self.experiment_success:self.experiment_success[a.id]['cord']+=.002

    def _predator_step(self):
        for p in self.predators:
            if self.rng.random()<self.cfg.predator_move_probability:
                candidates=[a for a in self.agents.values() if abs(a.x-p.x)+abs(a.y-p.y)<=5]
                if candidates:
                    victim=min(candidates,key=lambda a:abs(a.x-p.x)+abs(a.y-p.y))
                    dx=1 if victim.x>p.x else -1 if victim.x<p.x else 0
                    dy=1 if victim.y>p.y else -1 if victim.y<p.y else 0
                    if self.rng.random()<.5:p.x=(p.x+dx)%self.cfg.width
                    else:p.y=(p.y+dy)%self.cfg.height
                else:
                    p.x=(p.x+self.rng.choice([-1,0,1]))%self.cfg.width
                    p.y=(p.y+self.rng.choice([-1,0,1]))%self.cfg.height
            for a in list(self.agents.values()):
                if abs(a.x-p.x)+abs(a.y-p.y)<=1:
                    walls=sum(s.kind=='wall' and abs(s.x-a.x)+abs(s.y-a.y)<=5 for s in self.structures)
                    huts=sum(s.kind=='hut' and abs(s.x-a.x)+abs(s.y-a.y)<=5 for s in self.structures)
                    damage=self.cfg.predator_damage*(.35 if walls else .7 if huts else 1)
                    a.energy-=damage
                    self._eco_event('predator_attack',a.id,p.id,damage=round(damage,3))
                    break

    def settlements(self):
        # Spatial clusters of structures; city label also requires resident population.
        clusters=defaultdict(list)
        for s in self.structures:clusters[(s.x//10,s.y//10)].append(s)
        output=[]
        for (gx,gy),sites in clusters.items():
            residents=sum(1 for a in self.agents.values() if a.x//10==gx and a.y//10==gy)
            n=len(sites)
            level='city' if n>=self.cfg.city_min_structures and residents>=self.cfg.city_min_population else 'village' if n>=self.cfg.village_min_structures else 'camp'
            output.append({'cell':[gx,gy],'structures':n,'residents':residents,'level':level})
        return output

    def eco_metrics(self):
        settlements=self.settlements()
        return {'resource_types':len(RESOURCES),'predators':len(self.predators),'structures':len(self.structures),
                'villages':sum(s['level']=='village' for s in settlements),
                'cities':sum(s['level']=='city' for s in settlements),
                'crafts':self.eco_stats['craft'],'inventions':self.eco_stats['invention'],
                'predator_attacks':self.eco_stats['predator_attack'],
                'knowledge_teaching':self.eco_stats['knowledge_taught'],
                'collaborative_structures':sum(len(s.builders)>1 for s in self.structures)}

    def step(self):
        super().step()
        self._new_agents()
        for r,grid in self.resource_maps.items():
            for row in grid:
                for x,value in enumerate(row):row[x]=min(4,value+self.cfg.resource_regrowth*(1-value/4))
        for i in sorted(self.agents):
            a=self.agents[i]
            if a.energy<3:continue
            roll=self.rng.random()
            if roll<self.cfg.gather_probability:self._gather(i)
            elif roll<self.cfg.gather_probability+self.cfg.craft_probability:self._experiment(i)
            elif roll<self.cfg.gather_probability+self.cfg.craft_probability+self.cfg.build_probability:self._build(i)
            self._teach(i)
        self._structures_effect()
        if self.cfg.allow_predators:self._predator_step()
        if self.history and self.history[-1]['tick']==self.tick:self.history[-1].update(self.eco_metrics())

    def record(self):
        row=super().record()
        if hasattr(self,'resource_maps'):row.update(self.eco_metrics())
        return row

    def save_ecosystem(self,out):
        out=Path(out);out.mkdir(parents=True,exist_ok=True)
        self.save(out)
        self.save_innovation(out)
        (out/'ecosystem_events.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in self.eco_events),encoding='utf-8')
        (out/'structures.json').write_text(json.dumps([vars(s) for s in self.structures],indent=2),encoding='utf-8')
        (out/'settlements.json').write_text(json.dumps(self.settlements(),indent=2),encoding='utf-8')
        (out/'inventories.json').write_text(json.dumps({str(i):dict(inv) for i,inv in self.inventory.items()},indent=2),encoding='utf-8')
        (out/'craft_knowledge.json').write_text(json.dumps({str(i):sorted(k) for i,k in self.craft_knowledge.items()},indent=2),encoding='utf-8')
        (out/'predators.json').write_text(json.dumps([vars(p) for p in self.predators],indent=2),encoding='utf-8')
