"""Optional v0.5 experimental innovation layer built on the v0.4 world."""
from collections import Counter
from dataclasses import dataclass
from .core import World, Config
from .innovation import MATERIALS, OPERATIONS, Recipe, Knowledge, evaluate, parse

@dataclass
class InnovationConfig(Config):
    enable_innovation: bool = True
    enable_technology_teaching: bool = True
    enable_technology_inheritance: bool = True
    experiment_probability: float = .12
    teaching_probability: float = .10
    experiment_cost: float = .45
    teaching_cost: float = .10

class InnovationWorld(World):
    def __init__(self, config=None):
        super().__init__(config or InnovationConfig())
        self.knowledge = {i: Knowledge() for i in self.agents}
        self.innovation_events = []
        self.innovation_stats = Counter()
        self._sync_knowledge()
        self.history[0].update(self.innovation_metrics())

    def _sync_knowledge(self):
        for i, a in self.agents.items():
            if i not in self.knowledge:
                k = Knowledge()
                if a.parent in self.knowledge and self.cfg.enable_technology_inheritance:
                    parent = self.knowledge[a.parent]
                    for key, effect in parent.recipes.items():
                        if k.acquire(key, effect, {'kind':'inheritance','source':a.parent,'tick':self.tick}):
                            self._event('inheritance', a.parent, i, key, effect)
                self.knowledge[i] = k

    def _event(self, kind, source, target, recipe, effect):
        self.innovation_events.append(dict(tick=self.tick, kind=kind, source=source, target=target, recipe=recipe, effect=effect))
        self.innovation_stats[kind] += 1

    def step(self):
        # Resolve ordinary world actions first; innovation is a distinct bounded experimental phase.
        super().step()
        self._sync_knowledge()
        if not self.cfg.enable_innovation:
            return
        ids = sorted(self.agents)
        for i in ids:
            a = self.agents.get(i)
            if a is None or a.energy <= self.cfg.experiment_cost + 2:
                continue
            if self.rng.random() < self.cfg.experiment_probability:
                recipe = Recipe(self.rng.choice(MATERIALS), self.rng.choice(MATERIALS), self.rng.choice(OPERATIONS))
                a.energy -= self.cfg.experiment_cost
                effect, purpose = evaluate(recipe)
                self.innovation_stats['experiments'] += 1
                if effect > 0 and self.knowledge[i].acquire(recipe.key, effect, {'kind':'discovery','source':i,'tick':self.tick}):
                    self._event('discovery', i, i, recipe.key, effect)
            if self.cfg.enable_technology_teaching and self.knowledge[i].recipes and self.rng.random() < self.cfg.teaching_probability:
                neighbors = [b for b in self.nearby(a) if b.id in self.knowledge]
                if neighbors:
                    b = self.rng.choice(neighbors)
                    key = self.rng.choice(sorted(self.knowledge[i].recipes))
                    effect = self.knowledge[i].recipes[key]
                    a.energy -= self.cfg.teaching_cost
                    if self.knowledge[b.id].acquire(key, effect, {'kind':'teaching','source':i,'tick':self.tick}):
                        self._event('teaching', i, b.id, key, effect)
        # Apply functional bonuses only on subsequent steps through act override.
        if self.history and self.history[-1]['tick'] == self.tick:
            self.history[-1].update(self.innovation_metrics())

    def act(self, a, action, neighbors):
        # Harvesting tools extract additional food from the *same finite cell*.
        before = a.energy
        super().act(a, action, neighbors)
        if action == 'forage' and a.id in self.knowledge:
            tool = self.knowledge[a.id].best('harvesting')
            if tool > 1.0:
                extra = min(self.food[a.y][a.x], .35 * (tool - 1.0))
                self.food[a.y][a.x] -= extra
                a.energy = min(32, a.energy + 1.6 * extra)
        return a.energy - before

    def innovation_metrics(self):
        active = [self.knowledge[i] for i in self.agents if i in self.knowledge]
        return {
            'experiments': self.innovation_stats['experiments'],
            'discoveries': self.innovation_stats['discovery'],
            'technology_teaching': self.innovation_stats['teaching'],
            'technology_inheritance': self.innovation_stats['inheritance'],
            'distinct_technologies': len({key for k in active for key in k.recipes}),
            'mean_technologies_per_agent': round(sum(len(k.recipes) for k in active)/max(1,len(active)),3),
        }

    def record(self):
        row = super().record()
        if hasattr(self, 'knowledge'):
            row.update(self.innovation_metrics())
        return row

    def save_innovation(self, out):
        import json
        from pathlib import Path
        out=Path(out);out.mkdir(parents=True,exist_ok=True)
        (out/'innovation_events.json').write_text(json.dumps(self.innovation_events,indent=2),encoding='utf-8')
        (out/'knowledge.json').write_text(json.dumps({str(i):{'recipes':k.recipes,'provenance':k.provenance} for i,k in self.knowledge.items()},indent=2),encoding='utf-8')
