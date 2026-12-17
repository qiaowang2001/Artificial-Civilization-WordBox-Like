"""v1.2: traversable paths, seasonal growth, cultivated fields and site scoring.

Rules are explicit and intentionally bounded; no claims of historical realism.
"""
from __future__ import annotations
from collections import Counter, deque
from dataclasses import dataclass
from .terrain import TerrainWorld, FERTILITY
from .society import SocietyConfig

SEASONS = ('spring', 'summer', 'autumn', 'winter')
COST = {'coast':1.3, 'grassland':1., 'forest':1.6, 'mountain':3.5, 'desert':2.4, 'river':2.0}
GROWTH = {'spring':1.4, 'summer':1.0, 'autumn':.65, 'winter':.08}

@dataclass
class GeographyConfig(SocietyConfig):
    season_length: int = 40
    enable_seasons: bool = True
    enable_farming: bool = True
    enable_navigation: bool = True
    farm_cost_grain: int = 2
    farm_growth: float = .18
    farm_capacity: float = 12.
    max_farms: int = 120

class GeographyWorld(TerrainWorld):
    def __init__(self, config=None):
        super().__init__(config or GeographyConfig())
        self.farms = {}  # (x,y) -> {owner, crop, fertility}; seeded from actual grain inventory
        self.geography_events = []
        self.geography_stats = Counter()
        self._initial_food = [row[:] for row in self.food]
        self._previous_food = [row[:] for row in self.food]

    @property
    def season(self):
        if not self.cfg.enable_seasons:return 'summer'
        return SEASONS[(self.tick // max(1,self.cfg.season_length)) % 4]

    def route(self, start, goal, max_nodes=4096):
        """Weighted 4-neighbour Dijkstra; world wraps, ocean blocks; no teleporting."""
        import heapq
        start=tuple(start);goal=tuple(goal)
        if start==goal:return [start]
        if not self.is_passable(*goal):return []
        q=[(0.,start)];dist={start:0.};prev={};count=0
        while q and count<max_nodes:
            d,pos=heapq.heappop(q)
            if d!=dist.get(pos):continue
            count+=1
            if pos==goal:
                path=[goal]
                while path[-1]!=start:path.append(prev[path[-1]])
                return path[::-1]
            x,y=pos
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nxt=((x+dx)%self.cfg.width,(y+dy)%self.cfg.height)
                if not self.is_passable(*nxt):continue
                nd=d+COST[self.terrain[nxt[1]][nxt[0]]]
                if nd<dist.get(nxt,float('inf')):
                    dist[nxt]=nd;prev[nxt]=pos;heapq.heappush(q,(nd,nxt))
        return []

    def travel_one(self, agent_id, target):
        a=self.agents[agent_id]
        path=self.route((a.x,a.y),target)
        if len(path)<2:return False
        a.x,a.y=path[1]
        a.energy-=.025*COST[self.terrain[a.y][a.x]]
        return True

    def site_score(self,x,y):
        if not self.is_passable(x,y):return float('-inf')
        biome=self.terrain[y][x]
        if biome in ('mountain','desert'):base=-3.
        else:base=FERTILITY[biome]*2
        # Site preference is a model hypothesis, not an empirical history estimate.
        for dx,dy in ((0,0),(1,0),(-1,0),(0,1),(0,-1)):
            xx=(x+dx)%self.cfg.width; yy=(y+dy)%self.cfg.height
            base+=min(2.,self.resource_maps['water'][yy][xx])*.2
            base+=min(2.,self.resource_maps['wood'][yy][xx])*.08
        return base

    def best_site(self,center,radius=5):
        cx,cy=center
        choices=[((cx+dx)%self.cfg.width,(cy+dy)%self.cfg.height)
                 for dy in range(-radius,radius+1) for dx in range(-radius,radius+1)]
        return max(choices,key=lambda p:(self.site_score(*p),-abs(p[0]-cx)-abs(p[1]-cy)))

    def plant(self,agent_id):
        if not self.cfg.enable_farming or agent_id not in self.agents:return False
        a=self.agents[agent_id];pos=(a.x,a.y)
        if pos in self.farms or len(self.farms)>=self.cfg.max_farms:return False
        if self.terrain[a.y][a.x] not in ('grassland','river','coast'):return False
        inv=self.inventory[agent_id]
        if inv['grain']<self.cfg.farm_cost_grain:return False
        inv['grain']-=self.cfg.farm_cost_grain
        self.farms[pos]={'owner':agent_id,'crop':0.,'fertility':FERTILITY[self.terrain[a.y][a.x]]}
        self.geography_stats['plant']+=1
        self.geography_events.append({'tick':self.tick,'kind':'plant','agent':agent_id,'x':a.x,'y':a.y})
        return True

    def harvest(self,agent_id):
        if agent_id not in self.agents:return 0
        a=self.agents[agent_id];field=self.farms.get((a.x,a.y))
        if not field:return 0
        amount=min(5,int(field['crop']))
        if amount<=0:return 0
        field['crop']-=amount
        self.inventory[agent_id]['grain']+=amount
        self.geography_stats['harvest']+=amount
        self.geography_events.append({'tick':self.tick,'kind':'harvest','agent':agent_id,'quantity':amount})
        return amount

    def _settle(self,i):
        if not self.cfg.enable_navigation:
            return super()._settle(i)
        a=self.agents[i];home=self.homes[i]
        if not self.is_passable(*home):home=self._nearest_land(*home);self.homes[i]=home
        distance=abs(a.x-home[0])+abs(a.y-home[1])
        if distance>self.cfg.home_radius:
            if self.travel_one(i,home):self._social_event('homeward_move',i)
            return
        # Rare, local, need-driven relocation to a better site; no instant move.
        if self.cfg.enable_settlement and self.tick%40==0 and self.rng.random()<.08:
            site=self.best_site(home,4)
            if self.site_score(*site)>self.site_score(*home)+.7:
                self.homes[i]=site
                self.geography_events.append({'tick':self.tick,'kind':'home_relocation','agent':i,'target':list(site)})

    def _plan_action(self,i):
        if self.cfg.enable_navigation:
            goal=self._goal(i)
            req=self.next_requirement(goal,self.inventory[i])
            if req and req[0] in self.resource_maps:
                name=req[0];a=self.agents[i]
                if self.resource_maps[name][a.y][a.x]<1:
                    choices=[]
                    for dy in range(-5,6):
                        for dx in range(-5,6):
                            x=(a.x+dx)%self.cfg.width;y=(a.y+dy)%self.cfg.height
                            if self.resource_maps[name][y][x]>=1 and self.is_passable(x,y):
                                choices.append((abs(dx)+abs(dy),x,y))
                    for _,x,y in sorted(choices)[:12]:
                        if self.travel_one(i,(x,y)):
                            self.geography_stats['resource_travel']+=1
                            return
        return super()._plan_action(i)

    def step(self):
        old_season=self.season
        super().step()
        if self.season!=old_season:
            self.geography_events.append({'tick':self.tick,'kind':'season','season':self.season})
        if self.cfg.enable_seasons:
            # Existing core regenerates food each tick; adjust only its positive increment.
            # This cannot remove food already gathered or consumed by agents.
            factor=GROWTH[self.season]
            for y in range(self.cfg.height):
                for x in range(self.cfg.width):
                    if not self.is_passable(x,y):continue
                    previous=self._previous_food[y][x] if hasattr(self,'_previous_food') else self.food[y][x]
                    if self.food[y][x]>previous:
                        self.food[y][x]=previous+(self.food[y][x]-previous)*factor
        if self.cfg.enable_farming:
            for (x,y),f in self.farms.items():
                if self.is_passable(x,y):
                    f['crop']=min(self.cfg.farm_capacity,f['crop']+self.cfg.farm_growth*f['fertility']*GROWTH[self.season])
            for i,a in sorted(self.agents.items()):
                if self.inventory[i]['grain']>=self.cfg.farm_cost_grain+2 and self.rng.random()<.012:
                    self.plant(i)
                if (a.x,a.y) in self.farms and self.rng.random()<.6:self.harvest(i)
        self._previous_food=[row[:] for row in self.food]
        if self.history and self.history[-1]['tick']==self.tick:
            self.history[-1].update(self.geography_metrics())

    def geography_metrics(self):
        return {'season':self.season,'farms':len(self.farms),
                'planted':self.geography_stats['plant'], 'harvested_grain':self.geography_stats['harvest'],
                'resource_travel':self.geography_stats['resource_travel']}

    def edit_terrain(self,x,y,biome):
        old=super().edit_terrain(x,y,biome)
        if (x,y) in self.farms and biome not in ('grassland','river','coast'):
            del self.farms[(x,y)]
        return old
