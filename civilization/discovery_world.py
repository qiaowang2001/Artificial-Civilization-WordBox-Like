"""v2.0: connect property-validated discoveries to the live civilization.
The physics model is deliberately abstract. It does not simulate real chemistry.
"""
from collections import Counter
from dataclasses import dataclass
from .supply import SupplyWorld, SupplyConfig
from .open_discovery import Mind, DiscoverySociety, Experiment

@dataclass
class DiscoveryConfig(SupplyConfig):
    enable_discovery: bool = True
    enable_discovery_teaching: bool = True
    enable_discovery_inheritance: bool = True
    discovery_interval: int = 5
    discovery_chance: float = 0.16
    teaching_chance: float = 0.15
    discovery_energy_cost: float = 0.35

class DiscoveryWorld(SupplyWorld):
    def __init__(self, config=None):
        super().__init__(config or DiscoveryConfig())
        self.discovery = DiscoverySociety(seed=self.cfg.seed+12037,
             enable_teaching=self.cfg.enable_discovery_teaching,
             enable_inheritance=self.cfg.enable_discovery_inheritance)
        self.discovery_stats = Counter()
        self.discovery_events = []
        self._sync_minds()

    def _sync_minds(self):
        # Keep dead minds for provenance, but never let them act or teach.
        for i, a in sorted(self.agents.items()):
            if i in self.discovery.minds:
                continue
            parent = a.parent
            if parent in self.discovery.minds and self.cfg.enable_discovery_inheritance:
                inherited = self.discovery.birth(parent)
                # World IDs and sandbox IDs are independent: remap and preserve provenance.
                self.discovery.minds.pop(inherited.agent_id)
                inherited.agent_id = i
                self.discovery.minds[i] = inherited
                self.discovery.next_id = max(self.discovery.next_id, i+1)
            else:
                self.discovery.minds[i] = Mind(i, parents=(parent,) if parent >= 0 else ())
                self.discovery.next_id = max(self.discovery.next_id, i+1)

    def _attempt(self, i, exp):
        a = self.agents[i]
        inv = self.inventory[i]
        needed = Counter(exp.inputs)
        if any(inv[k] < v for k,v in needed.items()):
            return False
        # Physics outcome is calculated before consuming real materials.
        outcome = self.discovery.physics.evaluate(exp)
        for k,v in needed.items():
            inv[k] -= v
        mind = self.discovery.minds[i]
        mind.experience[exp.signature] = mind.experience.get(exp.signature, 0) + (1 if outcome.success else -0.25)
        a.energy = max(0, a.energy-self.cfg.discovery_energy_cost)
        self.discovery_stats['attempts'] += 1
        if outcome.success:
            inv[outcome.product] += 1
            self.discovery_stats['successful_attempts'] += 1
            if exp.signature not in mind.knowledge:
                mind.knowledge[exp.signature] = {
                    'experiment':exp, 'outcome':outcome, 'source':'experiment', 'tick':self.tick}
                self.discovery_stats['discoveries'] += 1
                self.discovery_events.append({'tick':self.tick,'kind':'discovery',
                    'agent':i,'signature':exp.signature,'product':outcome.product})
        return outcome.success

    def _discovery_step(self):
        self._sync_minds()
        if not self.cfg.enable_discovery:
            return
        self.discovery.tick = self.tick
        for i in sorted(self.agents):
            a=self.agents[i]
            if a.energy < 4 or self.rng.random() >= self.cfg.discovery_chance:
                continue
            # Only consider inputs actually held in the shared civilization inventory.
            mind=self.discovery.minds[i]
            mind.inventory=Counter({k:v for k,v in self.inventory[i].items() if v>0})
            exp=self.discovery.propose(i)
            if exp is not None:
                self._attempt(i,exp)
        if self.cfg.enable_discovery_teaching:
            for i in sorted(self.agents):
                mind=self.discovery.minds[i]
                if not mind.knowledge or self.rng.random() >= self.cfg.teaching_chance:
                    continue
                a=self.agents[i]
                recipients=sorted((b for b in self.nearby(a) if b.id in self.agents),key=lambda b:b.id)
                for b in recipients:
                    unknown=sorted(set(mind.knowledge)-set(self.discovery.minds[b.id].knowledge))
                    if unknown:
                        signature=unknown[0]
                        if self.discovery.teach(i,b.id,signature):
                            self.discovery_stats['teaching']+=1
                            self.discovery_events.append({'tick':self.tick,'kind':'teaching',
                                'source':i,'target':b.id,'signature':signature})
                        break

    def discovery_metrics(self):
        active=[self.discovery.minds[i] for i in self.agents if i in self.discovery.minds]
        return {'discovery_attempts':self.discovery_stats['attempts'],
                'discovery_successes':self.discovery_stats['successful_attempts'],
                'new_discoveries':self.discovery_stats['discoveries'],
                'discovery_teaching':self.discovery_stats['teaching'],
                'tool_uses':self.discovery_stats['tool_uses'],
                'known_experiments':len(set().union(*(set(m.knowledge) for m in active))),
                'mean_known_experiments':round(sum(len(m.knowledge) for m in active)/max(1,len(active)),3)}

    def act(self, a, action, neighbors):
        # A validated cutting tool improves harvesting without creating resources.
        # Bonus comes out of the same finite food cell, not from thin air.
        result = super().act(a, action, neighbors)
        if action == 'forage' and self.inventory[a.id]['artifact:cutting_tool'] > 0:
            extra = min(0.4, self.food[a.y][a.x])
            self.food[a.y][a.x] -= extra
            a.energy = min(32, a.energy + 1.6 * extra)
            self.discovery_stats['tool_uses'] += 1
        return result

    def step(self):
        super().step()
        self._sync_minds()
        if self.tick % self.cfg.discovery_interval == 0:
            self._discovery_step()
