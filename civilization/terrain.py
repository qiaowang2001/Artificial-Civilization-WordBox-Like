"""Deterministic, editable biome map and terrain-aware SocietyWorld adapter."""
from __future__ import annotations
from dataclasses import dataclass
import math, random
from .society import SocietyWorld, SocietyConfig
from .core import DIRECTIONS

BIOMES = ('ocean','coast','grassland','forest','mountain','desert','river')
COLORS = {'ocean':'#285a8c','coast':'#c4b17b','grassland':'#78a65b','forest':'#346e48','mountain':'#81878a','desert':'#d5b36c','river':'#4094c2'}
PASSABLE = {'coast','grassland','forest','mountain','desert','river'}
FERTILITY = {'ocean':0.,'coast':.5,'grassland':1.,'forest':.65,'mountain':.12,'desert':.08,'river':1.2}
RESOURCE_MULTIPLIERS = {
 'wood':{'forest':3.,'grassland':.7,'mountain':.2},
 'stone':{'mountain':3.,'coast':1.2},'ore':{'mountain':3.5},
 'grain':{'grassland':2.5,'river':2.8,'coast':.7},
 'water':{'river':4.,'coast':2.,'grassland':.7},
 'reeds':{'river':3.5,'coast':2.},
 'clay':{'river':2.4,'coast':1.6},
 'fiber':{'grassland':2.5,'forest':1.5},
 'herbs':{'forest':2.5,'grassland':1.2},
}

def generate_terrain(width:int,height:int,seed:int):
    rng=random.Random(seed+9137)
    # Smooth trigonometric fields + deterministic low-amplitude noise; no dependencies.
    grid=[]
    for y in range(height):
        row=[]
        for x in range(width):
            elevation=(.52+.23*math.sin(x*.12+seed*.03)*math.cos(y*.09)+.19*math.sin(y*.14-x*.055)+rng.uniform(-.055,.055))
            moisture=.5+.3*math.sin(x*.085+y*.12+seed*.07)
            if elevation<.30: biome='ocean'
            elif elevation<.35: biome='coast'
            elif elevation>.77: biome='mountain'
            elif abs(math.sin(x*.095+y*.04+seed*.13))<.075 and elevation<.68: biome='river'
            elif moisture<.27: biome='desert'
            elif moisture>.57: biome='forest'
            else: biome='grassland'
            row.append(biome)
        grid.append(row)
    return grid

class TerrainWorld(SocietyWorld):
    def __init__(self,config=None):
        super().__init__(config or SocietyConfig())
        self.terrain=generate_terrain(self.cfg.width,self.cfg.height,self.cfg.seed)
        self.terrain_edits=[]
        self._apply_biome_resources()
        self._relocate_blocked()

    def _apply_biome_resources(self):
        for y,row in enumerate(self.terrain):
            for x,biome in enumerate(row):
                self.food[y][x]*=FERTILITY[biome]
                for name,grid in self.resource_maps.items():
                    grid[y][x]*=RESOURCE_MULTIPLIERS.get(name,{}).get(biome,.4 if biome!='ocean' else 0.)

    def is_passable(self,x,y):
        return self.terrain[y%self.cfg.height][x%self.cfg.width] in PASSABLE

    def _nearest_land(self,x,y):
        if self.is_passable(x,y):return x,y
        for radius in range(1,max(self.cfg.width,self.cfg.height)+1):
            for dx in range(-radius,radius+1):
                for dy in (-radius,radius):
                    nx=(x+dx)%self.cfg.width;ny=(y+dy)%self.cfg.height
                    if self.is_passable(nx,ny):return nx,ny
            for dy in range(-radius+1,radius):
                for dx in (-radius,radius):
                    nx=(x+dx)%self.cfg.width;ny=(y+dy)%self.cfg.height
                    if self.is_passable(nx,ny):return nx,ny
        return x,y

    def _relocate_blocked(self):
        for i,a in self.agents.items():
            a.x,a.y=self._nearest_land(a.x,a.y)
            if hasattr(self,'homes'):self.homes[i]=(a.x,a.y) if not self.is_passable(*self.homes.get(i,(a.x,a.y))) else self.homes[i]
        for population in (self.prey,self.predators):
            for a in population:a.x,a.y=self._nearest_land(a.x,a.y)

    def spawn(self,x,y,parent=None):
        if hasattr(self,'terrain'):x,y=self._nearest_land(x,y)
        return super().spawn(x,y,parent)

    def best_direction(self,a):
        values=[]
        for k,(dx,dy) in enumerate(DIRECTIONS):
            nx=(a.x+dx)%self.cfg.width;ny=(a.y+dy)%self.cfg.height
            if self.is_passable(nx,ny):values.append((self.food[ny][nx],k))
        if not values:return 0
        high=max(v for v,_ in values)
        return self.rng.choice([k for v,k in values if v==high])

    def act(self,a,action,neighbors):
        x,y=a.x,a.y
        reward=super().act(a,action,neighbors)
        if action=='move' and not self.is_passable(a.x,a.y):
            a.x,a.y=x,y
        return reward

    def _settle(self,i):
        a=self.agents[i];old=(a.x,a.y)
        super()._settle(i)
        if not self.is_passable(a.x,a.y):a.x,a.y=old

    def step(self):
        super().step()
        self._relocate_blocked()
        # Prevent ocean resource regeneration from turning sea into farmland.
        for y,row in enumerate(self.terrain):
            for x,b in enumerate(row):
                if b=='ocean':
                    self.food[y][x]=0.
                    for grid in self.resource_maps.values():grid[y][x]=0.

    def edit_terrain(self,x,y,biome):
        if biome not in BIOMES:raise ValueError('Unknown biome: '+str(biome))
        if not (0<=x<self.cfg.width and 0<=y<self.cfg.height):raise ValueError('Coordinates outside map')
        old=self.terrain[y][x]
        self.terrain[y][x]=biome
        if biome=='ocean':
            self.food[y][x]=0.
            for grid in self.resource_maps.values():grid[y][x]=0.
        elif old=='ocean':
            self.food[y][x]=1.5*FERTILITY[biome]
        self._relocate_blocked()
        self.terrain_edits.append({'tick':self.tick,'x':x,'y':y,'from':old,'to':biome})
        return old
