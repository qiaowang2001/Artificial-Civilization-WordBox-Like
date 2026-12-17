from civilization.geography import GeographyWorld, GeographyConfig, GROWTH

def world():
    return GeographyWorld(GeographyConfig(seed=5,width=16,height=16,initial_agents=6,predator_count=0,prey_count=0,season_length=3))

def test_path_avoids_ocean():
    w=world()
    for y in range(16):
        for x in range(16):w.edit_terrain(x,y,'grassland')
    w.edit_terrain(2,1,'ocean')
    path=w.route((1,1),(3,1))
    assert path[0]==(1,1) and path[-1]==(3,1)
    assert (2,1) not in path
    assert all(w.is_passable(*p) for p in path)

def test_farm_conserves_seed_and_grows():
    w=world();i=next(iter(w.agents));a=w.agents[i]
    w.edit_terrain(a.x,a.y,'grassland')
    w.inventory[i]['grain']=5
    assert w.plant(i)
    assert w.inventory[i]['grain']==3
    field=w.farms[(a.x,a.y)]
    field['crop']=5.
    assert w.harvest(i)==5
    assert w.inventory[i]['grain']==8

def test_season_and_site():
    w=world()
    assert w.season=='spring'
    for _ in range(3):w.step()
    assert w.season=='summer'
    assert w.site_score(0,0)!=float('inf')

def test_bridge_has_geography():
    from server_v09 import Bridge
    b=Bridge(seed=4,agents=5,predators=0,prey=0)
    state=b.live_state()
    assert 'season' in state and 'farms' in state
    assert 'farms' in state['metrics']
