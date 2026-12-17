"""Bounded historical snapshots and interaction graph for the civilization observatory."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path

@dataclass
class Snapshot:
    tick: int
    food: list
    agents: list
    metrics: dict
    edges: list

class Timeline:
    def __init__(self, interval=10, max_frames=2000):
        if interval < 1 or max_frames < 2:
            raise ValueError('interval must be >=1 and max_frames >=2')
        self.interval = interval
        self.max_frames = max_frames
        self.frames = []
        self.edges = Counter()
        self.agent_history = defaultdict(list)
        self.event_cursor = 0
        self.events = []
        self.last_birth_ids = set()
        self.lineage_events = []
        self.lineage_cursor = 0

    def capture(self, world, force=False):
        if not force and world.tick % self.interval != 0:
            return
        if self.frames and self.frames[-1].tick == world.tick:
            return
        for event in world.events[self.event_cursor:]:
            item = dict(event)
            self.events.append(item)
            if item.get('kind') == 'share':
                u, v = sorted((item['actor'], item['target']))
                self.edges[(u, v, 'share')] += 1
        self.event_cursor = len(world.events)
        self.lineage_events.extend(dict(e) for e in world.lineage_events[self.lineage_cursor:])
        self.lineage_cursor=len(world.lineage_events)
        agents = []
        for a in sorted(world.agents.values(), key=lambda a: a.id):
            row = dict(id=a.id, x=a.x, y=a.y, energy=round(a.energy, 3), age=a.age,
                       generation=a.generation, parent=a.parent, sociality=round(a.sociality, 3),
                       exploration=round(a.exploration, 3), experience=a.experience,
                       lexicon=dict(a.lexicon), q_entries=len(a.q),
                       trust={str(k):v for k,v in a.trust.items()}, learned_from={str(k):v for k,v in a.learned_from.items()})
            agents.append(row)
            self.agent_history[a.id].append((world.tick, row['x'], row['y'], row['energy']))
        metrics = dict(world.record() if not world.history or world.history[-1]['tick'] != world.tick else world.history[-1])
        frame = Snapshot(world.tick, [row[:] for row in world.food], agents, metrics,
                         [[u,v,k,n] for (u,v,k),n in self.edges.items()])
        self.frames.append(frame)
        if len(self.frames) > self.max_frames:
            self.frames.pop(0)
        return frame

    def frame(self, index):
        return self.frames[max(0,min(len(self.frames)-1,index))]

    def agent_at(self, frame, agent_id):
        return next((a for a in frame.agents if a['id'] == agent_id), None)

    def export(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        with (folder/'timeline.jsonl').open('w', encoding='utf-8') as f:
            for s in self.frames:
                f.write(json.dumps(vars(s), separators=(',', ':'))+'\n')
        (folder/'cultural_transmissions.json').write_text(json.dumps(self.lineage_events,indent=2),encoding='utf-8')
        (folder/'interactions.json').write_text(json.dumps(self.events, indent=2), encoding='utf-8')
        return folder

    @classmethod
    def load(cls, folder):
        result = cls()
        with (Path(folder)/'timeline.jsonl').open(encoding='utf-8') as f:
            for line in f:
                data=json.loads(line)
                result.frames.append(Snapshot(**data))
        if not result.frames:
            raise ValueError('Timeline file has no frames')
        result.max_frames=max(result.max_frames,len(result.frames))
        for frame in result.frames:
            for a in frame.agents:
                result.agent_history[a['id']].append((frame.tick,a['x'],a['y'],a['energy']))
        events_path=Path(folder)/'interactions.json'
        if events_path.exists():
            result.events=json.loads(events_path.read_text(encoding='utf-8'))
        lineage_path=Path(folder)/'cultural_transmissions.json'
        if lineage_path.exists():result.lineage_events=json.loads(lineage_path.read_text(encoding='utf-8'))
        return result
