"""v2.1: epistemically bounded, goal-driven compositional production.
Only an agent's acquired knowledge can be used to plan production.
Physics is authoritative; this module does not expose successful recipes to planners.
"""
from collections import Counter
from dataclasses import dataclass
from .discovery_world import DiscoveryWorld, DiscoveryConfig
from .open_discovery import Experiment

@dataclass
class CumulativeConfig(DiscoveryConfig):
    enable_goal_planning: bool = True
    enable_artifact_effects: bool = True
    planning_interval: int = 3
    planning_chance: float = 0.35
    personal_grain_spoilage: float = 0.012
    storage_spoilage_multiplier: float = 0.2
    max_plan_depth: int = 5

class KnowledgePlanner:
    """Search only verified, locally known recipes; returns the first feasible step.

    If a goal cannot be derived from known recipes, return None. This is not
    omniscient discovery and does not inspect the Physics evaluator.
    """
    @staticmethod
    def next_step(goal, inventory, knowledge, max_depth=5):
        recipes = [(record['experiment'], record['outcome'].product)
                   for record in knowledge.values()
                   if record['outcome'].success and record['outcome'].product]
        # Experiments are not orderable; sort by stable signature instead.
        recipes.sort(key=lambda pair: pair[0].signature)
        def solve(target, stock, visited, depth):
            if stock[target] > 0:
                stock[target] -= 1
                return [], stock
            if depth <= 0 or target in visited:
                return None
            for exp, product in recipes:
                if product != target:
                    continue
                available = stock.copy()
                chain = []
                valid = True
                for item in exp.inputs:
                    result = solve(item, available, visited | {target}, depth - 1)
                    if result is None:
                        valid = False
                        break
                    subchain, available = result
                    chain.extend(subchain)
                if valid:
                    chain.append(exp)
                    return chain, available
            return None
        # Important: goal is a new unit, not an already held one.
        stock = Counter(inventory)
        stock[goal] = 0
        result = solve(goal, stock, set(), max_depth)
        if result is None or not result[0]:
            return None
        return result[0][0]

class CumulativeWorld(DiscoveryWorld):
    def __init__(self, config=None):
        super().__init__(config or CumulativeConfig())
        self.cumulative_events = []
        self.cumulative_stats = Counter()

    def _goal(self, i):
        inv = self.inventory[i]
        # Basic needs, not a hard-coded path to a specific technology era.
        if inv['grain'] >= 2 and inv['artifact:storage'] == 0:
            return 'artifact:storage'
        if inv['artifact:cutting_tool'] == 0:
            return 'artifact:cutting_tool'
        if inv['artifact:workbench'] == 0:
            return 'artifact:workbench'
        return None

    def plan_for(self, i, goal):
        if i not in self.agents:
            return None
        return KnowledgePlanner.next_step(goal, self.inventory[i],
                                          self.discovery.minds[i].knowledge,
                                          self.cfg.max_plan_depth)

    def _planning_step(self):
        if not self.cfg.enable_goal_planning:
            return
        for i in sorted(self.agents):
            if self.agents[i].energy <= 4 or self.rng.random() >= self.cfg.planning_chance:
                continue
            goal = self._goal(i)
            if goal is None:
                continue
            exp = self.plan_for(i, goal)
            if exp is None:
                self.cumulative_stats['unresolved_goals'] += 1
                continue
            if self._attempt(i, exp):
                self.cumulative_stats['planned_crafts'] += 1
                self.cumulative_events.append({'tick':self.tick, 'kind':'planned_craft',
                                               'agent':i, 'goal':goal, 'step':exp.signature})

    def _personal_spoilage(self):
        if not self.cfg.enable_artifact_effects:
            return
        for i in sorted(self.agents):
            stock = self.inventory[i]
            n = max(0, int(stock['grain']))
            if not n:
                continue
            rate = self.cfg.personal_grain_spoilage
            if stock['artifact:storage'] > 0:
                rate *= self.cfg.storage_spoilage_multiplier
            lost = sum(self.rng.random() < rate for _ in range(n))
            if lost:
                stock['grain'] -= lost
                self.cumulative_stats['grain_spoiled'] += lost
                self.cumulative_events.append({'tick':self.tick,'kind':'grain_spoiled',
                                               'agent':i,'amount':lost})

    def cumulative_metrics(self):
        return {'planned_discovery_crafts':self.cumulative_stats['planned_crafts'],
                'unresolved_technology_goals':self.cumulative_stats['unresolved_goals'],
                'personal_grain_spoiled':self.cumulative_stats['grain_spoiled'],
                'storage_owners':sum(self.inventory[i]['artifact:storage']>0 for i in self.agents),
                'cutting_tool_owners':sum(self.inventory[i]['artifact:cutting_tool']>0 for i in self.agents)}

    def step(self):
        super().step()
        self._sync_minds()
        if self.tick % self.cfg.planning_interval == 0:
            self._planning_step()
        self._personal_spoilage()
