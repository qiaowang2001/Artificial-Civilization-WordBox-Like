"""v1.4: material-conserving collective granary projects with local work orders.
The coordinator is an explicit modelling assumption, NOT an emergent government.
"""
from collections import Counter
from dataclasses import dataclass
from .village import VillageWorld, VillageConfig
from .ecosystem import RECIPES, Site

@dataclass
class PlanningConfig(VillageConfig):
    enable_collective_planning: bool = True
    project_min_residents: int = 3
    work_radius: int = 9
    project_target_parts: int = 2
    max_work_actions_per_tick: int = 16
    work_energy_cost: float = .07

class PlanningWorld(VillageWorld):
    def __init__(self, config=None):
        super().__init__(config or PlanningConfig())
        self.collective_projects = {}
        self.planning_events = []
        self.planning_stats = Counter()
        self.planning_history = []
        self._record_planning()

    def _emit(self, kind, **details):
        self.planning_stats[kind] += 1
        self.planning_events.append({'tick': self.tick, 'kind': kind, **details})

    def _groups(self):
        groups = {}
        for i in sorted(self.agents):
            x,y = self.homes.get(i,(self.agents[i].x,self.agents[i].y))
            groups.setdefault((x//5,y//5), []).append(i)
        return {k:v for k,v in groups.items() if len(v)>=self.cfg.project_min_residents}

    def _hub(self,key):
        return self._nearest_land(min(self.cfg.width-1,key[0]*5+2),min(self.cfg.height-1,key[1]*5+2))

    def _has_granary(self,hub):
        return any(s.kind=='granary' and abs(s.x-hub[0])+abs(s.y-hub[1])<=3 for s in self.structures)

    def _bill(self,item,qty=1):
        """Fully expand a technology recipe into raw material units."""
        if item not in RECIPES:return Counter({item:qty})
        total=Counter()
        for ingredient,n in RECIPES[item][0].items():total.update(self._bill(ingredient,n*qty))
        return total

    def _collect(self,i,resource,hub):
        """Acquire at most one unit from an actual tile, or move toward one."""
        a=self.agents[i]
        if abs(a.x-hub[0])+abs(a.y-hub[1])>self.cfg.work_radius:
            return self.travel_one(i,hub)
        choices=[]
        for dy in range(-self.cfg.work_radius,self.cfg.work_radius+1):
            for dx in range(-self.cfg.work_radius,self.cfg.work_radius+1):
                x=(hub[0]+dx)%self.cfg.width;y=(hub[1]+dy)%self.cfg.height
                if self.resource_maps[resource][y][x]>=1 and self.is_passable(x,y):
                    distance=abs(a.x-x)+abs(a.y-y)
                    choices.append((distance,x,y))
        if not choices:return False
        _,x,y=min(choices)
        if (a.x,a.y)!=(x,y):return self.travel_one(i,(x,y))
        self.resource_maps[resource][y][x]-=1
        self.inventory[i][resource]+=1
        a.energy-=self.cfg.work_energy_cost
        self._emit('work_gather',agent=i,resource=resource,cell=[x,y])
        return True

    def _craft_from_pool(self,item,pool,agent):
        """A bounded, deterministic production recipe; ingredients are conserved."""
        needs=RECIPES[item][0]
        if not all(pool[k]>=n for k,n in needs.items()):return False
        for k,n in needs.items():pool[k]-=n
        pool[item]+=1
        self._emit('work_craft',agent=agent,item=item)
        return True

    def _produce(self,item,pool,agent):
        """Craft one item recursively only when all required inputs exist."""
        if item not in RECIPES:return pool[item]>=1
        needs=RECIPES[item][0]
        # Do not consume anything if the full raw bill is unavailable.
        bill=self._bill(item)
        if not all(pool[k]>=n for k,n in bill.items()):return False
        for k,n in needs.items():
            while pool[k]<n:
                if not self._produce(k,pool,agent):return False
        return self._craft_from_pool(item,pool,agent)

    def _project_step(self,key,members):
        hub=self._hub(key)
        if self._has_granary(hub):
            self.collective_projects.pop(key,None)
            return
        project=self.collective_projects.get(key)
        if project is None:
            project={'pool':Counter(),'parts':0,'contributors':set(),'hub':hub}
            self.collective_projects[key]=project
            self._emit('project_started',cell=list(key),hub=list(hub))
        pool=project['pool']
        goal=self._bill('granary_parts',self.cfg.project_target_parts)
        # The project can only use actual inventory delivered at the hub.
        actions=0
        for i in members:
            if actions>=self.cfg.max_work_actions_per_tick:break
            a=self.agents[i]
            if a.energy<=3:continue
            inv=self.inventory[i]
            if abs(a.x-hub[0])+abs(a.y-hub[1])<=1:
                transferred=False
                for r,need in sorted(goal.items()):
                    deficit=max(0,need-pool[r])
                    if deficit and inv[r]>0:
                        amount=min(deficit,inv[r]);inv[r]-=amount;pool[r]+=amount
                        project['contributors'].add(i)
                        self._emit('work_deliver',agent=i,resource=r,amount=amount,cell=list(key))
                        transferred=True;actions+=1;break
                if transferred:continue
            # Work orders target the highest missing raw material in the pooled bill.
            deficits=[(need-pool[r],r) for r,need in goal.items() if need>pool[r]]
            if deficits:
                _,r=max(deficits)
                if inv[r]>0:
                    if self.travel_one(i,hub):actions+=1
                elif self._collect(i,r,hub):actions+=1
            elif abs(a.x-hub[0])+abs(a.y-hub[1])>1:
                if self.travel_one(i,hub):actions+=1
        while project['parts']<self.cfg.project_target_parts and self._produce('granary_parts',pool,members[0]):
            pool['granary_parts']-=1
            project['parts']+=1
            self._emit('work_component',cell=list(key),parts=project['parts'])
        if project['parts']>=self.cfg.project_target_parts:
            self.structures.append(Site(*hub,'granary',sorted(project['contributors']),self.tick))
            self.stores[len(self.structures)-1]=Counter()
            self._emit('work_granary_completed',cell=list(key),contributors=len(project['contributors']),hub=list(hub))
            del self.collective_projects[key]

    def planning_metrics(self):
        return {'collective_projects':len(self.collective_projects),
                'work_deliveries':self.planning_stats['work_deliver'],
                'work_gathers':self.planning_stats['work_gather'],
                'work_components':self.planning_stats['work_component'],
                'work_granaries':self.planning_stats['work_granary_completed']}

    def _record_planning(self):
        row={'tick':self.tick,**self.planning_metrics()}
        self.planning_history.append(row)
        if self.history and self.history[-1]['tick']==self.tick:self.history[-1].update(row)

    def step(self):
        super().step()
        if self.cfg.enable_collective_planning:
            for key,members in sorted(self._groups().items()):self._project_step(key,members)
        self._record_planning()
