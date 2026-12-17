"""v1.7: material-conserving coal, electric grid, pollution and rail freight.
A bounded simulation, not a claim of autonomous invention or real engineering fidelity.
"""
from collections import Counter
from dataclasses import dataclass
from .industry import IndustryWorld, IndustryConfig, TECH_TREE

TECH_TREE.update({
    'coal_mining': (('mechanization',), 14),
    'metallurgy': (('coal_mining',), 20),
    'railways': (('metallurgy','motor_transport'), 24),
})

@dataclass
class EnergyConfig(IndustryConfig):
    coal_regrowth: float = 0.0
    coal_mine_interval: int = 5
    grid_radius: int = 32
    rail_speed: int = 3
    pollution_decay: float = 0.985
    pollution_diffusion: float = 0.02
    industrial_interval: int = 5

class EnergyWorld(IndustryWorld):
    def __init__(self, config=None):
        super().__init__(config or EnergyConfig())
        self.coal = [[max(0.0, self.resource_maps['ore'][y][x]*0.65) if self.terrain[y][x]=='mountain' else 0.0
                      for x in range(self.cfg.width)] for y in range(self.cfg.height)]
        self.pollution = [[0.0 for _ in range(self.cfg.width)] for _ in range(self.cfg.height)]
        self.grid_edges = set()
        self.electricity_supply = Counter()
        self.electricity_demand = Counter()
        self.freight_delivered = Counter()
        self.energy_stats = Counter()
        self.energy_events = []

    def _energy_event(self, kind, **details):
        self.energy_stats[kind]+=1
        self.energy_events.append({'tick':self.tick,'kind':kind,**details})

    def mine_coal(self, sid, amount=1):
        if amount <= 0 or 'coal_mining' not in self.technology.get(sid,set()): return 0
        settlement=next((s for s in self.persistent_settlements() if s['id']==sid),None)
        if not settlement or not settlement['members']:return 0
        x,y=settlement['x'],settlement['y']
        sites=[]
        for dy in range(-5,6):
            for dx in range(-5,6):
                nx=(x+dx)%self.cfg.width;ny=(y+dy)%self.cfg.height
                if self.coal[ny][nx]>=1:sites.append((abs(dx)+abs(dy),ny,nx))
        if not sites:return 0
        _,cy,cx=min(sites)
        extracted=min(int(self.coal[cy][cx]),amount)
        self.coal[cy][cx]-=extracted
        self.inventory[min(settlement['members'])]['coal']+=extracted
        self._energy_event('coal_mined',settlement=sid,quantity=extracted,x=cx,y=cy)
        return extracted

    def connect_grid(self, a, b):
        if a==b:return False
        settlements={s['id']:s for s in self.persistent_settlements()}
        if a not in settlements or b not in settlements:return False
        sa,sb=settlements[a],settlements[b]
        if not sa['members'] or not sb['members']:return False
        if 'electricity' not in self.technology.get(a,set()) or 'electricity' not in self.technology.get(b,set()):return False
        if abs(sa['x']-sb['x'])+abs(sa['y']-sb['y'])>self.cfg.grid_radius:return False
        # Building transmission lines consumes real materials from the source settlement.
        donor=next((i for i in sorted(sa['members']) if self.inventory[i]['ore']>=2 and self.inventory[i]['wood']>=2),None)
        if donor is None:return False
        self.inventory[donor]['ore']-=2;self.inventory[donor]['wood']-=2
        self.grid_edges.add(tuple(sorted((a,b))))
        self._energy_event('grid_connected',source=a,destination=b)
        return True

    def _grid_components(self):
        ids={s['id'] for s in self.persistent_settlements() if s['members']}
        adj={i:set() for i in ids}
        for a,b in self.grid_edges:
            if a in ids and b in ids:adj[a].add(b);adj[b].add(a)
        seen=set()
        for i in sorted(ids):
            if i in seen:continue
            component=set();stack=[i];seen.add(i)
            while stack:
                v=stack.pop();component.add(v)
                for n in adj[v]-seen:seen.add(n);stack.append(n)
            yield component

    def _industry_step(self):
        # Replace v1.6 ore-as-fuel behavior with physically stocked coal.
        settlements=self.persistent_settlements()
        self.electricity_supply.clear();self.electricity_demand.clear()
        for s in settlements:
            sid=s['id'];members=s['members'];infra=self.infrastructure[sid]
            self.power[sid]=0
            if not members:continue
            plants=infra['power_plant']
            for _ in range(plants):
                fuel_user=next((i for i in sorted(members) if self.inventory[i]['coal']>=1),None)
                if fuel_user is None:break
                self.inventory[fuel_user]['coal']-=1
                self.electricity_supply[sid]+=10
                self.pollution[s['y']][s['x']]+=2.0
                self._energy_event('coal_burned',settlement=sid,quantity=1)
            self.electricity_demand[sid]=infra['factory']*4+infra['steel_mill']*6
        # Pool energy across connected settlements; allocate deterministically by settlement ID.
        for component in self._grid_components():
            remaining=sum(self.electricity_supply[i] for i in component)
            for sid in sorted(component):
                used=min(remaining,self.electricity_demand[sid]);self.power[sid]=used;remaining-=used
        for s in settlements:
            sid=s['id'];members=s['members'];infra=self.infrastructure[sid]
            if not members:continue
            demand=infra['factory']*4+infra['steel_mill']*6
            if demand and self.power[sid]<demand:
                self._energy_event('power_shortage',settlement=sid,demand=demand,supplied=self.power[sid])
            remaining=self.power[sid]
            for _ in range(infra['factory']):
                if remaining<4:break
                producer=next((i for i in sorted(members) if self.inventory[i]['wood']>=2),None)
                if producer is None:break
                self.inventory[producer]['wood']-=2;self.inventory[producer]['plank']+=2
                remaining-=4;self._energy_event('factory_production',settlement=sid,units=2)
            for _ in range(infra['steel_mill']):
                if remaining<6:break
                producer=next((i for i in sorted(members) if self.inventory[i]['ore']>=2 and self.inventory[i]['coal']>=1),None)
                if producer is None:break
                self.inventory[producer]['ore']-=2;self.inventory[producer]['coal']-=1
                self.inventory[producer]['steel']+=1
                self.pollution[s['y']][s['x']]+=1.0
                remaining-=6;self._energy_event('steel_produced',settlement=sid,units=1)

    def build_infrastructure(self,sid,kind):
        if kind not in ('steel_mill','rail_terminal'):return super().build_infrastructure(sid,kind)
        costs={'steel_mill':({'stone':5,'ore':4,'wood':3},'metallurgy'),
               'rail_terminal':({'steel':3,'wood':3},'railways')}
        needed,tech=costs[kind]
        s=next((s for s in self.persistent_settlements() if s['id']==sid),None)
        if not s or not s['members'] or tech not in self.technology.get(sid,set()):return False
        if any(sum(self.inventory[i][r] for i in s['members'])<n for r,n in needed.items()):return False
        for r,n in needed.items():
            for i in sorted(s['members']):
                q=min(n,self.inventory[i][r]);self.inventory[i][r]-=q;n-=q
                if not n:break
        self.infrastructure[sid][kind]+=1
        self._energy_event('infrastructure_built',settlement=sid,building=kind)
        return True

    def _move_caravans(self):
        for c in list(self.caravans):
            a,b=c['origin'],c['destination']
            rail=(self.infrastructure[a]['rail_terminal']>0 and self.infrastructure[b]['rail_terminal']>0
                  and 'railways' in self.technology.get(a,set()) and 'railways' in self.technology.get(b,set()))
            speed=self.cfg.rail_speed if rail else 1
            c['progress']=min(len(c['path'])-1,c['progress']+speed)
            c['x'],c['y']=c['path'][c['progress']]
            if (c['x'],c['y'])==(c['target_x'],c['target_y']):
                s=next((s for s in self.persistent_settlements() if s['id']==b),None)
                if s and s['members']:
                    self.inventory[min(s['members'])][c['resource']]+=c['quantity']
                    self.freight_delivered[c['resource']]+=c['quantity']
                    self._emit('caravan_delivered',origin=a,destination=b,quantity=c['quantity'])
                    self._energy_event('freight_delivered',origin=a,destination=b,resource=c['resource'],quantity=c['quantity'],rail=rail)
                else:self._emit('caravan_lost',caravan=c['id'])
                self.caravans.remove(c)

    def _pollution_step(self):
        # Sparse local diffusion, mass-conserving before decay.
        h,w=self.cfg.height,self.cfg.width
        nxt=[[0.0]*w for _ in range(h)]
        rate=self.cfg.pollution_diffusion
        for y,row in enumerate(self.pollution):
            for x,p in enumerate(row):
                if p<=1e-8:continue
                nxt[y][x]+=p*(1-rate)*self.cfg.pollution_decay
                q=p*rate*self.cfg.pollution_decay/4
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    nxt[(y+dy)%h][(x+dx)%w]+=q
        self.pollution=nxt

    def energy_metrics(self):
        return {'coal_mined':self.energy_stats['coal_mined'],
                'coal_burned':self.energy_stats['coal_burned'],
                'steel_produced':self.energy_stats['steel_produced'],
                'grid_links':len(self.grid_edges),
                'power_shortages':self.energy_stats['power_shortage'],
                'freight_units':sum(self.freight_delivered.values()),
                'pollution_total':round(sum(map(sum,self.pollution)),3)}

    def step(self):
        super().step()
        if self.tick%self.cfg.coal_mine_interval==0:
            for s in self.persistent_settlements():self.mine_coal(s['id'])
        self._pollution_step()
