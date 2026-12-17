import pytest
from civilization.terrain import TerrainWorld,generate_terrain,BIOMES
from civilization.society import SocietyConfig

def make():return TerrainWorld(SocietyConfig(width=20,height=20,initial_agents=8,predator_count=2,prey_count=3,seed=5))

def test_deterministic():assert generate_terrain(20,20,7)==generate_terrain(20,20,7)
def test_valid_biomes():assert set(sum(generate_terrain(20,20,7),[]))<=set(BIOMES)
def test_agents_land():
 w=make();assert all(w.is_passable(a.x,a.y) for a in w.agents.values())
def test_edit_relocates():
 w=make();a=next(iter(w.agents.values()));x,y=a.x,a.y;w.edit_terrain(x,y,'ocean');assert w.terrain[y][x]=='ocean';assert all(w.is_passable(a.x,a.y) for a in w.agents.values())
def test_step_land():
 w=make()
 for _ in range(8):w.step()
 assert all(w.is_passable(a.x,a.y) for a in w.agents.values())
def test_invalid_edit():
 w=make()
 with pytest.raises(ValueError):w.edit_terrain(-1,0,'forest')
 with pytest.raises(ValueError):w.edit_terrain(1,1,'volcano')
def test_bridge_terrain():
 from server_v09 import Bridge
 b=Bridge(seed=3,agents=4,predators=1,prey=2)
 state=b.command({'cmd':'terrain','x':2,'y':2,'biome':'forest'})
 assert state['terrain'][2][2]=='forest'
 assert 'terrain_colors' in state
