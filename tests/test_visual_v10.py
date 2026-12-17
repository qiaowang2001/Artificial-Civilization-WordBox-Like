from server_v09 import Bridge

def test_layer_switch_and_legend_data():
    bridge = Bridge(seed=4, agents=5, predators=1, prey=2)
    original = bridge.live_state()
    assert original["layer"] == "food"
    assert len(original["resource_layer"]) == original["height"]
    changed = bridge.command({"cmd":"layer", "value":"water"})
    assert changed["layer"] == "water"
    assert changed["resource_layer"] == [[round(v,1) for v in row] for row in bridge.world.resource_maps["water"]]
    bridge.command({"cmd":"layer", "value":"invalid"})
    assert bridge.layer == "water"
    assert bridge.command({"cmd":"latest"})["type"] == "state"

def test_job_and_building_metadata():
    bridge = Bridge(seed=2, agents=8, predators=0, prey=0)
    state = bridge.snapshot()
    assert {a["job"] for a in state["agents"]} == {"forager","artisan","builder","courier"}
    assert all("inventory" in a for a in state["agents"])
