"""Experimental B+C layer: material constraints, compositional discovery and cultural learning.
This is a deliberately coarse, falsifiable toy physics model, NOT a real chemistry engine.
No discoveries are declared by a language model; every outcome is validated by rules.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from copy import deepcopy
import hashlib
import random

@dataclass(frozen=True)
class Material:
    name: str
    hardness: float
    toughness: float
    heat_tolerance: float
    combustible: bool = False
    conductive: bool = False
    fibrous: bool = False
    plastic: bool = False

MATERIALS = {
    'wood': Material('wood', 2, 5, 3, combustible=True),
    'stone': Material('stone', 7, 4, 9),
    'fiber': Material('fiber', 1, 3, 2, combustible=True, fibrous=True),
    'clay': Material('clay', 2, 2, 5, plastic=True),
    'ore': Material('ore', 7, 4, 9, conductive=True),
    'reed': Material('reed', 1, 2, 2, combustible=True, fibrous=True),
    'charcoal': Material('charcoal', 2, 1, 5, combustible=True),
    'copper': Material('copper', 4, 6, 8, conductive=True),
    'ceramic': Material('ceramic', 6, 3, 8),
}

@dataclass(frozen=True)
class Experiment:
    inputs: tuple[str, ...]
    operation: str
    intensity: int = 1

    def __post_init__(self):
        object.__setattr__(self, 'inputs', tuple(sorted(self.inputs)))

    @property
    def signature(self):
        return '|'.join((*self.inputs, self.operation, str(self.intensity)))

@dataclass(frozen=True)
class Outcome:
    success: bool
    product: str | None
    properties: dict
    explanation: str

class Physics:
    """Property-based toy rules with finite transformations and compositional assemblies."""
    operations = ('cut', 'bind', 'fire', 'char', 'hammer', 'assemble', 'conduct')

    def evaluate(self, experiment: Experiment) -> Outcome:
        items = experiment.inputs
        if not items or any(x not in MATERIALS and not x.startswith('artifact:') for x in items):
            return Outcome(False, None, {}, 'unknown input')
        op, level = experiment.operation, experiment.intensity
        if not 1 <= level <= 5:
            return Outcome(False, None, {}, 'invalid intensity')
        props = [MATERIALS[x] for x in items if x in MATERIALS]
        if op == 'char' and len(items) == 1 and props and props[0].combustible and level >= 2:
            return Outcome(True, 'charcoal', {'fuel': 6}, 'oxygen-limited heating proxy')
        if op == 'fire' and len(items) == 1 and items[0] == 'clay' and level >= 3:
            return Outcome(True, 'ceramic', {'storage': 5}, 'firing clay proxy')
        if op == 'cut' and len(items) == 2 and 'wood' in items and any(p.hardness >= 6 for p in props):
            return Outcome(True, 'artifact:cutting_tool', {'cutting': 4}, 'hard edge attached to handle proxy')
        if op == 'bind' and len(items) == 2 and any(p.fibrous for p in props) and 'wood' in items:
            return Outcome(True, 'artifact:frame', {'structure': 4}, 'fibrous binding')
        if op == 'hammer' and items == ('charcoal', 'ore') and level >= 4:
            return Outcome(True, 'copper', {'conductivity': 7}, 'abstract reductive smelting; not mineral-specific chemistry')
        if op == 'assemble' and 'artifact:frame' in items and 'ceramic' in items:
            return Outcome(True, 'artifact:storage', {'storage': 10}, 'composed storage facility')
        if op == 'assemble' and 'artifact:frame' in items and 'artifact:cutting_tool' in items:
            return Outcome(True, 'artifact:workbench', {'crafting': 6}, 'composed workshop')
        if op == 'conduct' and 'copper' in items and 'artifact:workbench' in items:
            return Outcome(True, 'artifact:conductor', {'conductivity': 8}, 'conductive assembly, not electricity generation')
        return Outcome(False, None, {}, 'no validated transformation under these conditions')

@dataclass
class Mind:
    agent_id: int
    inventory: Counter = field(default_factory=Counter)
    knowledge: dict = field(default_factory=dict)
    experience: dict = field(default_factory=dict)
    parents: tuple[int, ...] = ()
    lineage: list = field(default_factory=list)

class DiscoverySociety:
    """Separate optional sandbox, intentionally not replacing existing IndustryWorld tech tree."""
    def __init__(self, seed=42, minds=None, enable_teaching=True, enable_inheritance=True):
        self.rng = random.Random(seed)
        self.physics = Physics()
        self.minds = {m.agent_id: deepcopy(m) for m in (minds or [])}
        self.enable_teaching = enable_teaching
        self.enable_inheritance = enable_inheritance
        self.tick = 0
        self.events = []
        self.next_id = max(self.minds, default=0) + 1

    def attempt(self, agent_id, exp):
        mind = self.minds[agent_id]
        needed = Counter(exp.inputs)
        if any(mind.inventory[k] < v for k, v in needed.items()):
            return Outcome(False, None, {}, 'insufficient materials')
        result = self.physics.evaluate(exp)
        for key, count in needed.items():
            mind.inventory[key] -= count
        if result.success:
            mind.inventory[result.product] += 1
            if exp.signature not in mind.knowledge:
                mind.knowledge[exp.signature] = {'experiment': exp, 'outcome': result, 'source': 'experiment', 'tick': self.tick}
                self.events.append({'tick': self.tick, 'type': 'discovery', 'agent': agent_id, 'tech': exp.signature})
        mind.experience[exp.signature] = mind.experience.get(exp.signature, 0) + (1 if result.success else -0.25)
        self.events.append({'tick': self.tick, 'type': 'experiment', 'agent': agent_id, 'success': result.success, 'signature': exp.signature})
        return result

    def propose(self, agent_id, goal=None):
        """Experience-guided finite candidate search; does not read hidden recipe list."""
        mind = self.minds[agent_id]
        available = sorted(k for k,v in mind.inventory.items() if v > 0)
        candidates = []
        for a in available:
            candidates.append(Experiment((a,), 'fire', 3))
            candidates.append(Experiment((a,), 'char', 2))
            for b in available:
                if a <= b and mind.inventory[a] >= (2 if a == b else 1):
                    for op in self.physics.operations:
                        candidates.append(Experiment((a,b), op, 4 if op=='hammer' else 2))
        if not candidates: return None
        # Prefer previously successful trials, but give untried experiments an exploration bonus.
        scored=[]
        for exp in candidates:
            e = mind.experience.get(exp.signature)
            score = (0.65 if e is None else e) + self.rng.random() * 0.8
            if goal and exp.signature in mind.knowledge and mind.knowledge[exp.signature]['outcome'].product == goal:
                score += 3
            scored.append((score, exp))
        return max(scored, key=lambda x:x[0])[1]

    def teach(self, teacher_id, student_id, signature):
        if not self.enable_teaching: return False
        a,b = self.minds[teacher_id],self.minds[student_id]
        if signature not in a.knowledge or signature in b.knowledge:return False
        b.knowledge[signature] = deepcopy(a.knowledge[signature])
        b.knowledge[signature]['source'] = f'taught:{teacher_id}'
        b.knowledge[signature]['tick'] = self.tick
        b.lineage.append((signature, teacher_id, 'teaching'))
        self.events.append({'tick':self.tick,'type':'teaching','from':teacher_id,'to':student_id,'tech':signature})
        return True

    def birth(self, parent_id):
        parent = self.minds[parent_id]
        child = Mind(self.next_id, parents=(parent_id,))
        self.next_id += 1
        if self.enable_inheritance:
            for signature, data in parent.knowledge.items():
                if self.rng.random() < 0.65:
                    child.knowledge[signature] = deepcopy(data)
                    child.knowledge[signature]['source'] = f'inherited:{parent_id}'
                    child.lineage.append((signature,parent_id,'inheritance'))
        self.minds[child.agent_id] = child
        self.events.append({'tick':self.tick,'type':'birth','parent':parent_id,'child':child.agent_id})
        return child

    def step(self):
        self.tick += 1
        for agent_id in sorted(self.minds):
            exp=self.propose(agent_id)
            if exp is not None:self.attempt(agent_id,exp)

    def snapshot(self):
        return deepcopy({'tick':self.tick,'minds':self.minds,'events':self.events,
                         'rng_state':self.rng.getstate(),'next_id':self.next_id,
                         'teaching':self.enable_teaching,'inheritance':self.enable_inheritance})

    @classmethod
    def fork(cls, state, intervention=None):
        world=cls(seed=0, enable_teaching=state['teaching'],enable_inheritance=state['inheritance'])
        world.tick=state['tick'];world.minds=deepcopy(state['minds']);world.events=deepcopy(state['events'])
        world.next_id=state['next_id'];world.rng.setstate(state['rng_state'])
        if intervention:intervention(world)
        return world

    def digest(self):
        return hashlib.sha256(repr((self.tick,[(i,dict(m.inventory),sorted(m.knowledge)) for i,m in sorted(self.minds.items())],self.events)).encode()).hexdigest()

    def metrics(self):
        return {'tick':self.tick,'individuals':len(self.minds),
                'distinct_techniques':len(set().union(*(set(m.knowledge) for m in self.minds.values()))),
                'discovery_events':sum(e['type']=='discovery' for e in self.events),
                'teaching_events':sum(e['type']=='teaching' for e in self.events),
                'average_knowledge':sum(len(m.knowledge) for m in self.minds.values())/max(1,len(self.minds))}
