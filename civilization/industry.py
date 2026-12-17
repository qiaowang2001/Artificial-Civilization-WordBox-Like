"""v1.6: bounded technology progression, physical caravans, infrastructure and town tiers.
These are explicit simulation rules, NOT independently invented technologies.
"""
from collections import Counter
from dataclasses import dataclass
from .settlements import SettlementWorld, SettlementConfig

TECH_TREE = {
    'agriculture': ((), 4),
    'masonry': (('agriculture',), 8),
    'roads': (('masonry',), 10),
    'mechanization': (('roads',), 18),
    'electricity': (('mechanization',), 24),
    'motor_transport': (('mechanization',), 20),
}
TIER_ORDER = ('camp', 'village', 'town', 'city', 'metropolis')

@dataclass
class IndustryConfig(SettlementConfig):
    width: int = 128
    height: int = 128
    max_agents: int = 400
    enable_research: bool = True
    enable_caravans: bool = True
    enable_industry: bool = True
    research_interval: int = 10
    caravan_interval: int = 20
    city_population: int = 35
    town_population: int = 14
    metropolis_population: int = 100
    clustered_start: bool = True

class IndustryWorld(SettlementWorld):
    def __init__(self, config=None):
        super().__init__(config or IndustryConfig())
        self.technology = {}  # settlement id -> set of known technologies
        self.research = Counter()  # (settlement id, technology) -> progress
        self.infrastructure = {}  # settlement id -> Counter
        self.power = Counter()
        self.caravans = []
        self.next_caravan_id = 1
        self.industry_events = []
        self.industry_stats = Counter()
        if self.cfg.clustered_start:
            # Seed proto-camps, not pre-existing cities: all advanced structures still require inputs.
            hubs=[self._nearest_land(self.cfg.width//4,self.cfg.height//3),
                  self._nearest_land(self.cfg.width*3//4,self.cfg.height//3),
                  self._nearest_land(self.cfg.width//2,self.cfg.height*2//3)]
            for n,i in enumerate(sorted(self.agents)):
                hub=hubs[n%len(hubs)];a=self.agents[i]
                a.x,a.y=hub;self.homes[i]=hub
            self.settlement_registry.clear();self.next_settlement_id=1
            self._update_settlements()
        self._initialize_settlements()

    def _initialize_settlements(self):
        for s in self.persistent_settlements():
            sid=s['id']
            self.technology.setdefault(sid, set())
            self.infrastructure.setdefault(sid, Counter())

    def _emit(self, kind, **data):
        self.industry_stats[kind] += 1
        self.industry_events.append({'tick':self.tick,'kind':kind,**data})

    def grant_technology(self, sid, tech):
        """Explicit test/editor intervention; never silently bypass prerequisites."""
        if tech not in TECH_TREE: raise ValueError('unknown technology')
        self._initialize_settlements()
        if sid not in self.technology: raise ValueError('unknown settlement')
        if not set(TECH_TREE[tech][0]).issubset(self.technology[sid]): return False
        if tech not in self.technology[sid]:
            self.technology[sid].add(tech)
            self._emit('technology_unlocked',settlement=sid,technology=tech)
        return True

    def _research_step(self):
        for s in self.persistent_settlements():
            if s['residents'] < self.cfg.settlement_min_residents: continue
            sid=s['id']; known=self.technology[sid]
            choices=[name for name,(requires,_) in TECH_TREE.items() if name not in known and set(requires).issubset(known)]
            if not choices: continue
            tech=choices[0]
            artisans=s['jobs'].get('artisan',0)
            # Slow shared learning: experience accumulates; no knowledge created by declaration.
            self.research[(sid,tech)] += max(1,artisans)
            if self.research[(sid,tech)] >= TECH_TREE[tech][1]: self.grant_technology(sid,tech)

    def build_infrastructure(self, sid, kind):
        """Consume actual local inventories from living residents; atomic transaction."""
        costs={'road':({'stone':3,'wood':2},'roads'),
               'factory':({'stone':6,'ore':5,'wood':4},'mechanization'),
               'power_plant':({'stone':8,'ore':8,'wood':5},'electricity'),
               'station':({'stone':5,'wood':5},'motor_transport')}
        if kind not in costs: raise ValueError('unknown infrastructure')
        self._initialize_settlements()
        if sid not in self.technology: return False
        needed,tech=costs[kind]
        if tech not in self.technology[sid]: return False
        settlement=next((s for s in self.persistent_settlements() if s['id']==sid),None)
        if not settlement or not settlement['members']: return False
        members=settlement['members']
        if any(sum(self.inventory[i][resource] for i in members)<count for resource,count in needed.items()):return False
        for resource,count in needed.items():
            remaining=count
            for i in sorted(members):
                taken=min(remaining,self.inventory[i][resource]);self.inventory[i][resource]-=taken;remaining-=taken
                if remaining==0:break
        self.infrastructure[sid][kind]+=1
        self._emit('infrastructure_built',settlement=sid,building=kind)
        return True

    def _infrastructure_planning(self):
        for s in self.persistent_settlements():
            if s['residents']<self.cfg.settlement_min_residents:continue
            sid=s['id']; known=self.technology[sid]; infra=self.infrastructure[sid]
            targets=[('road','roads',1),('factory','mechanization',1),
                     ('power_plant','electricity',1),('station','motor_transport',1)]
            for kind,tech,minimum in targets:
                if tech in known and infra[kind]<minimum:
                    if self.build_infrastructure(sid,kind):break

    def _automatic_caravans(self):
        settlements=[s for s in self.persistent_settlements() if s['members']]
        if len(settlements)<2:return
        for origin in settlements:
            if 'roads' not in self.technology[origin['id']]:continue
            for destination in settlements:
                if destination['id']==origin['id']:continue
                for resource in ('wood','stone','ore','grain'):
                    stock_a=sum(self.inventory[i][resource] for i in origin['members'])
                    stock_b=sum(self.inventory[i][resource] for i in destination['members'])
                    if stock_a>=8 and stock_b<=2:
                        if self.dispatch_caravan(origin['id'],destination['id'],resource,3):return

    def _industry_step(self):
        for s in self.persistent_settlements():
            sid=s['id']; members=s['members']; infra=self.infrastructure[sid]
            if not members: self.power[sid]=0;continue
            # Power requires fuel: ore is a simplified proxy for extractive fuel in v1.6.
            plants=infra['power_plant']
            fuel_user=next((i for i in sorted(members) if self.inventory[i]['ore']>0),None)
            if plants and fuel_user is not None:
                self.inventory[fuel_user]['ore']-=1
                self.power[sid]=plants*10
                self._emit('power_generated',settlement=sid,units=self.power[sid])
            else:self.power[sid]=0
            if infra['factory'] and self.power[sid]>0:
                # Factory converts wood to processed planks using actual inputs.
                producer=next((i for i in sorted(members) if self.inventory[i]['wood']>=2),None)
                if producer is not None:
                    self.inventory[producer]['wood']-=2
                    self.inventory[producer]['plank']+=2
                    self._emit('factory_production',settlement=sid,units=2)

    def dispatch_caravan(self, origin, destination, resource='wood', quantity=3):
        """Goods are escrowed at departure; delivered only after physical travel ticks."""
        self._initialize_settlements()
        settlements={s['id']:s for s in self.persistent_settlements()}
        if origin==destination or origin not in settlements or destination not in settlements:return False
        a,b=settlements[origin],settlements[destination]
        if not a['members'] or not b['members'] or quantity<=0:return False
        if 'roads' not in self.technology[origin]:return False
        donors=[i for i in sorted(a['members']) if self.inventory[i][resource]>=quantity]
        if not donors:return False
        path=self.route((a['x'],a['y']),(b['x'],b['y']),max_nodes=self.cfg.width*self.cfg.height)
        if not path:return False
        donor=donors[0];self.inventory[donor][resource]-=quantity
        x,y=a['x'],a['y']
        self.caravans.append({'id':self.next_caravan_id,'origin':origin,'destination':destination,
                              'resource':resource,'quantity':quantity,'x':x,'y':y,'target_x':b['x'],'target_y':b['y'],
                              'progress':0,'status':'moving','path':path})
        self.next_caravan_id+=1
        self._emit('caravan_dispatched',origin=origin,destination=destination,resource=resource,quantity=quantity)
        return True

    def _move_caravans(self):
        for c in list(self.caravans):
            c['progress']+=1
            if c['progress']<len(c['path']):c['x'],c['y']=c['path'][c['progress']]
            if (c['x'],c['y'])==(c['target_x'],c['target_y']):
                s=next((s for s in self.persistent_settlements() if s['id']==c['destination']),None)
                if s and s['members']:
                    self.inventory[min(s['members'])][c['resource']]+=c['quantity']
                    self._emit('caravan_delivered',origin=c['origin'],destination=c['destination'],quantity=c['quantity'])
                else:
                    self._emit('caravan_lost',caravan=c['id'])
                self.caravans.remove(c)

    def _tier(self,s):
        sid=s['id']; n=s['residents']; tech=self.technology.get(sid,set()); infra=self.infrastructure.get(sid,Counter())
        if n>=self.cfg.metropolis_population and infra['factory']>=2 and infra['power_plant'] and 'motor_transport' in tech:return 'metropolis'
        if n>=self.cfg.city_population and infra['factory'] and self.power[sid]>0:return 'city'
        if n>=self.cfg.town_population and infra['road'] and 'masonry' in tech:return 'town'
        if n>=5 and (s['granaries'] or infra['road']):return 'village'
        return 'camp' if n else 'abandoned'

    def persistent_settlements(self):
        base=super().persistent_settlements()
        for s in base:
            sid=s['id'];s['tier']=self._tier(s) if hasattr(self,'technology') else s['status']
            s['technologies']=sorted(self.technology.get(sid,set())) if hasattr(self,'technology') else []
            s['infrastructure']=dict(self.infrastructure.get(sid,{})) if hasattr(self,'infrastructure') else {}
            s['power']=self.power[sid] if hasattr(self,'power') else 0
        return base

    def industry_metrics(self):
        settlements=self.persistent_settlements()
        return {'towns':sum(s['tier']=='town' for s in settlements),
                'cities':sum(s['tier']=='city' for s in settlements),
                'metropolises':sum(s['tier']=='metropolis' for s in settlements),
                'technology_unlocks':self.industry_stats['technology_unlocked'],
                'caravans_in_transit':len(self.caravans),
                'caravan_deliveries':self.industry_stats['caravan_delivered'],
                'power_events':self.industry_stats['power_generated'],
                'factory_events':self.industry_stats['factory_production']}

    def step(self):
        super().step()
        self._initialize_settlements()
        if self.cfg.enable_research and self.tick%self.cfg.research_interval==0:self._research_step()
        if self.cfg.enable_industry:
            if self.tick%self.cfg.research_interval==0:self._infrastructure_planning()
            self._industry_step()
        if self.cfg.enable_caravans and self.tick%self.cfg.caravan_interval==0:self._automatic_caravans()
        if self.cfg.enable_caravans:self._move_caravans()
