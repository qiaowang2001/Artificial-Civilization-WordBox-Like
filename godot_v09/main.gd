extends Control

const CELL := 11.0
const MAP_ORIGIN := Vector2(20, 54)
var socket := WebSocketPeer.new()
var world: Dictionary = {}
var selected_id := -1
var mode := "inspect"
var playing := false
var replay := false
var zoom := 0.55
var camera_offset := Vector2.ZERO
var last_drag := Vector2.ZERO
var dragging := false
var status := "Connecting..."
var info: Label
var metrics: Label
var history_slider: HSlider
var replay_label: Label
var legend: Label
var layer_button: Button
var layer_index := 0
var terrain_mode := true
var paint_biome := "forest"
const BIOME_COLORS := {"ocean":Color("285a8c"),"coast":Color("c4b17b"),"grassland":Color("78a65b"),"forest":Color("346e48"),"mountain":Color("81878a"),"desert":Color("d5b36c"),"river":Color("4094c2")}
const BIOME_NAMES := ["forest","grassland","river","mountain","desert","coast","ocean"]
const LAYERS := ["food", "wood", "stone", "fiber", "clay", "ore", "water", "grain", "reeds", "herbs", "coal", "pollution"]
const JOB_COLORS := {"forager":Color("6cbcff"),"artisan":Color("f6d05d"),"builder":Color("b58cff"),"courier":Color("ff9b69")}
const BUILDING_COLORS := {"hut":Color("d99b57"),"granary":Color("e6c26c"),"wall":Color("aaaaaa"),"well":Color("53c9dc"),"workshop":Color("c47de0") }

func _ready() -> void:
    _make_ui()
    var err := socket.connect_to_url("ws://127.0.0.1:8765")
    if err != OK:
        status = "Cannot connect to Python server"
    set_process(true)

func _make_ui() -> void:
    var top := HBoxContainer.new()
    top.position = Vector2(16, 8)
    top.add_theme_constant_override("separation", 8)
    add_child(top)
    _button(top, "Play", func(): replay=false; playing=true; send({"cmd":"resume"}))
    _button(top, "Pause", func(): playing=false; send({"cmd":"pause"}))
    _button(top, "Step", func(): send({"cmd":"step"}))
    _button(top, "1x", func(): send({"cmd":"speed","value":1}))
    _button(top, "5x", func(): send({"cmd":"speed","value":5}))
    _button(top, "20x", func(): send({"cmd":"speed","value":20}))
    _button(top, "Inspect", func(): mode="inspect")
    _button(top, "+NPC", func(): mode="spawn")
    _button(top, "+Food", func(): mode="food")
    _button(top, "Terrain/Heat", func(): terrain_mode=not terrain_mode)
    _button(top, "Paint", func(): mode="terrain"; paint_biome=BIOME_NAMES[(BIOME_NAMES.find(paint_biome)+1)%BIOME_NAMES.size()])
    _button(top, "Layer", func(): layer_index=(layer_index+1)%LAYERS.size(); send({"cmd":"layer","value":LAYERS[layer_index]}))
    _button(top, "Reset", func(): replay=false; selected_id=-1; send({"cmd":"reset"}))
    _button(top, "Export", func(): send({"cmd":"save"}))
    info = Label.new(); info.position=Vector2(765, 75);info.size=Vector2(480,340);info.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;add_child(info)
    metrics=Label.new();metrics.position=Vector2(765,420);metrics.size=Vector2(480,170);add_child(metrics)
    replay_label=Label.new();replay_label.position=Vector2(765,610);add_child(replay_label)
    history_slider=HSlider.new();history_slider.position=Vector2(765,642);history_slider.size=Vector2(470,24);history_slider.min_value=0;history_slider.max_value=1;history_slider.step=1;add_child(history_slider)
    history_slider.value_changed.connect(func(v): replay=true;send({"cmd":"history","index":int(v)}))
    _button_at("Latest", Vector2(765,680), func(): replay=false;send({"cmd":"latest"}))
    legend=Label.new();legend.position=Vector2(765,715);legend.size=Vector2(490,72);add_child(legend)

func _button(parent: HBoxContainer, caption: String, callback: Callable) -> void:
    var b:=Button.new();b.text=caption;parent.add_child(b);b.pressed.connect(callback)

func _button_at(caption: String, pos: Vector2, callback: Callable) -> void:
    var b:=Button.new();b.text=caption;b.position=pos;add_child(b);b.pressed.connect(callback)

func send(payload: Dictionary) -> void:
    if socket.get_ready_state()==WebSocketPeer.STATE_OPEN:
        socket.send_text(JSON.stringify(payload))

func _process(_delta: float) -> void:
    socket.poll()
    if socket.get_ready_state()==WebSocketPeer.STATE_OPEN:
        status="Connected"
        while socket.get_available_packet_count()>0:
            var data=JSON.parse_string(socket.get_packet().get_string_from_utf8())
            if data is Dictionary:
                if data.get("type")=="history":
                    if replay: world=data.get("state",{})
                    replay_label.text="History %s / %s" % [data.get("index",0),data.get("total",0)]
                    history_slider.set_value_no_signal(clampi(int(data.get("index",0)),0,int(data.get("total",1))-1))
                elif data.get("type")=="state" and not replay:
                    world=data
                    history_slider.max_value=maxf(1.0, float(data.get("history_total",1))-1.0)
                    history_slider.set_value_no_signal(history_slider.max_value)
                elif data.get("type")=="error": status=str(data.get("message"))
    elif socket.get_ready_state()==WebSocketPeer.STATE_CLOSED:
        status="Disconnected: run python server_v34.py"
    _update_labels()
    queue_redraw()

func _update_labels() -> void:
    info.text="Artificial Civilization v3.4\n%s\nTick: %s | Population: %s\nMode: %s | Paint: %s\n\n" % [status,world.get("tick","-"),world.get("population","-"),mode,paint_biome]
    var found=false
    for a in world.get("agents",[]):
        if int(a.get("id",-1))==selected_id:
            info.text+="SELECTED NPC #%s\nJob: %s | Gen: %s\nAge: %s | Energy: %s\nParent: %s | Sociality: %s\nKnown technologies: %s\nHome: %s" % [a.get("id"),a.get("job"),a.get("generation"),a.get("age"),a.get("energy"),a.get("parent"),a.get("sociality"),a.get("known_technologies"),str(a.get("home"))]
            info.text+="\nGoal: %s | Last: %s (tick %s)\nDetail: %s\nKnowledge: %s | Products: %s\nPlan: %s" % [a.get("goal",""),a.get("last_action",""),a.get("last_action_tick",-1),a.get("last_action_detail",""),a.get("knowledge_count",0),str(a.get("knowledge_products",[])),str(a.get("current_plan",[]))]
            found=true
            break
    if selected_id>=0 and not found: info.text+="Selected NPC not alive in this snapshot"
    if legend != null:
        legend.text="Terrain: blue water | green forest/grass | gray mountain | tan desert/coast\nMAP: %s (dark = low, bright = high)\nNPC: Blue forager | Yellow artisan | Purple builder | Orange courier\nCream prey | Red predator | Buildings: orange / gold / gray / cyan / purple" % world.get("layer","food")
    var m:Dictionary=world.get("metrics",{})
    metrics.text="SEASON: %s | FARMS: %s | HARVEST: %s\nSOCIAL ECONOMY\nTrades: %s\nPublic structures: %s\nHome clusters: %s\nLargest home cluster: %s\nActive projects: %s" % [world.get("season","-"),m.get("farms",0),m.get("harvested_grain",0),m.get("barters",0),m.get("public_structures",0),m.get("home_clusters",0),m.get("largest_home_cluster",0),m.get("active_projects",0)]
    metrics.text += "\nCOLLECTIVE BUILD: %s | Delivered: %s | Built: %s" % [m.get("collective_projects",0),m.get("work_deliveries",0),m.get("work_granaries",0)]
    metrics.text += "\nTOWNS: %s | CITIES: %s | TECH: %s | CARAVANS: %s" % [m.get("towns",0),m.get("cities",0),m.get("technology_unlocks",0),m.get("caravans_in_transit",0)]
    metrics.text += "\nSETTLEMENTS: %s | Villages: %s | Trades: %s | Job changes: %s" % [m.get("active_settlements",0),m.get("settlement_villages",0),m.get("settlement_trades",0),m.get("job_changes",0)]

func _draw() -> void:
    var width=int(world.get("width",0));var height=int(world.get("height",0))
    if width==0:return
    draw_set_transform(MAP_ORIGIN+camera_offset,0,Vector2.ONE*zoom)
    var food:Array=world.get("resource_layer",world.get("food",[]))
    var layer_name: String=str(world.get("layer","food"))
    var terrain:Array=world.get("terrain",[])
    for y in range(mini(height,food.size())):
        var row:Array=food[y]
        for x in range(mini(width,row.size())):
            var v=clampf(float(row[x])/4.0,0.0,1.0)
            var tile_color=Color(0.16+v*.15,0.26+v*.34,0.20+v*.08)
            if layer_name=="pollution": tile_color=Color(0.15+v*.55,0.14+v*.15,0.16+v*.07)
            elif layer_name=="coal": tile_color=Color(0.13+v*.25,0.14+v*.25,0.16+v*.25)
            elif layer_name=="water": tile_color=Color(0.10+v*.06,0.19+v*.20,0.28+v*.43)
            elif layer_name=="stone" or layer_name=="ore": tile_color=Color(0.18+v*.43,0.19+v*.37,0.21+v*.29)
            elif layer_name=="clay": tile_color=Color(0.25+v*.45,0.17+v*.27,0.13+v*.15)
            elif layer_name=="wood": tile_color=Color(0.12+v*.12,0.20+v*.43,0.12+v*.13)
            elif layer_name=="grain": tile_color=Color(0.25+v*.55,0.25+v*.45,0.12+v*.12)
            elif layer_name!="food": tile_color=Color(0.17+v*.25,0.22+v*.40,0.17+v*.26)
            if terrain_mode and y<terrain.size() and x<terrain[y].size():
                tile_color=BIOME_COLORS.get(str(terrain[y][x]),Color("78a65b"))
            draw_rect(Rect2(x*CELL,y*CELL,CELL,CELL),tile_color)
    # Persistent settlement markers: ring = inhabited, gray = abandoned.
    for settlement in world.get("settlements",[]):
        var center=(Vector2(float(settlement.get("x",0)),float(settlement.get("y",0)))+Vector2(.5,.5))*CELL
        var status=str(settlement.get("status","camp"))
        var tier=str(settlement.get("tier",status))
        var tint=Color("e0a1ef") if tier=="metropolis" else (Color("ef8d7c") if tier=="city" else (Color("ffcb65") if tier=="town" else (Color("d9c16e") if tier=="village" else (Color("818b91") if status=="abandoned" else Color("8ad1b0")))))
        draw_arc(center,28,0,TAU,48,tint,2.0)
    # Trade routes only appear after actual cross-settlement barter.
    var hubs:Dictionary={}
    for settlement in world.get("settlements",[]):
        hubs[int(settlement.get("id",0))]=(Vector2(float(settlement.get("x",0)),float(settlement.get("y",0)))+Vector2(.5,.5))*CELL
    for route in world.get("trade_routes",[]):
        var from_id=int(route.get("from",-1));var to_id=int(route.get("to",-1))
        if hubs.has(from_id) and hubs.has(to_id):
            draw_line(hubs[from_id],hubs[to_id],Color("e7a866",0.7),minf(4.0,1.0+float(route.get("count",1))*.25))
    for caravan in world.get("caravans",[]):
        var cp=(Vector2(float(caravan.get("x",0)),float(caravan.get("y",0)))+Vector2(.5,.5))*CELL
        draw_rect(Rect2(cp-Vector2(3,3),Vector2(6,6)),Color("ffdf70"))
    for farm in world.get("farms",[]):
        var fp=Vector2(float(farm["x"]),float(farm["y"]))*CELL
        draw_rect(Rect2(fp+Vector2(2,2),Vector2(CELL-4,CELL-4)),Color("c6ad4e"))
    for s in world.get("structures",[]):
        var p=Vector2(float(s["x"]),float(s["y"]))*CELL
        draw_rect(Rect2(p,Vector2(CELL,CELL)),BUILDING_COLORS.get(str(s.get("kind","")),Color("edaa4a")))
    for p in world.get("prey",[]):
        draw_circle((Vector2(float(p["x"]),float(p["y"]))+Vector2(.5,.5))*CELL,3,Color(0.91,0.88,0.64))
    for p in world.get("predators",[]):
        draw_circle((Vector2(float(p["x"]),float(p["y"]))+Vector2(.5,.5))*CELL,4,Color(0.88,0.28,0.28))
    for a in world.get("agents",[]):
        var pos=(Vector2(float(a["x"]),float(a["y"]))+Vector2(.5,.5))*CELL
        var color:Color=JOB_COLORS.get(str(a.get("job","forager")),Color.WHITE)
        draw_circle(pos,3.5,color)
        if int(a["id"])==selected_id:draw_arc(pos,7,0,TAU,24,Color.WHITE,1.5)
    # Show selected agent movement across stored snapshots in the current replay window.
    draw_set_transform(Vector2.ZERO)

func _gui_input(event: InputEvent) -> void:
    if event is InputEventMouseButton:
        if event.button_index==MOUSE_BUTTON_WHEEL_UP and event.pressed:zoom=minf(3,zoom*1.12)
        elif event.button_index==MOUSE_BUTTON_WHEEL_DOWN and event.pressed:zoom=maxf(.4,zoom/1.12)
        elif event.button_index==MOUSE_BUTTON_MIDDLE:dragging=event.pressed;last_drag=event.position
        elif event.button_index==MOUSE_BUTTON_LEFT and event.pressed and event.position.x<750:
            var p=(event.position-MAP_ORIGIN-camera_offset)/zoom/CELL
            var x=int(floor(p.x));var y=int(floor(p.y))
            if x<0 or y<0 or x>=int(world.get("width",0)) or y>=int(world.get("height",0)):return
            if mode=="terrain":send({"cmd":"terrain","x":x,"y":y,"biome":paint_biome})
            elif mode=="spawn" or mode=="food":send({"cmd":mode,"x":x,"y":y})
            else:
                selected_id=-1
                var best=1e9
                for a in world.get("agents",[]):
                    var d=abs(float(a["x"])-x)+abs(float(a["y"])-y)
                    if d<best and d<=2:best=d;selected_id=int(a["id"])
    elif event is InputEventMouseMotion and dragging:
        camera_offset+=event.position-last_drag;last_drag=event.position
    metrics.text += "\nENERGY Coal: %s | Steel: %s | Grid: %s | Shortage: %s | Pollution: %s" % [m.get("coal_burned",0),m.get("steel_produced",0),m.get("grid_links",0),m.get("power_shortages",0),m.get("pollution_total",0)]
