"""v2.7: arbitrate the base action against newer cognitive overlays.

Scope: one primary action per agent/tick across base foraging/moving/resting/
sharing/signalling and goal/need/hypothesis overlays. Legacy economic,
ecological and teaching background hooks remain outside this budget.
"""
from collections import Counter
from dataclasses import dataclass
from .cognitive_scheduler import CognitiveWorld, CognitiveConfig

@dataclass
class ActionBudgetConfig(CognitiveConfig):
    enable_primary_action_budget: bool = True
    # A single coherent budget cannot allow the older automatic random discovery
    # overlay to spend materials after a different primary action.
    discovery_chance: float = 0.0
    primary_cognition_probability: float = 0.25
    primary_min_survival_energy: float = 9.0

class ActionBudgetWorld(CognitiveWorld):
    def __init__(self, config=None):
        super().__init__(config or ActionBudgetConfig())
        self.primary_decisions = {}
        self.primary_counts = Counter()
        self.primary_executions = Counter()
        self.primary_conflicts = 0
        self.primary_events = []

    def decide(self, agent, neighbors):
        state, base_action = super().decide(agent, neighbors)
        if not self.cfg.enable_primary_action_budget:
            return state, base_action
        # Core.step increments tick before calling decide. Decisions for all
        # agents are gathered before base actions are executed.
        if agent.id in self.primary_decisions and self.primary_decisions[agent.id][0] == self.tick:
            chosen = self.primary_decisions[agent.id][1]
            return state, base_action if chosen == 'base' else 'rest'
        cognitive_available = (self.cfg.enable_cognitive_scheduler and
            agent.energy >= self.cfg.primary_min_survival_energy and
            self.rng.random() < self.cfg.primary_cognition_probability)
        choice = 'base'
        if cognitive_available:
            proposed = self._choice(agent.id)
            eligible = ((proposed == 'goal' and self.cfg.enable_goal_execution and self.tick % max(1,self.cfg.goal_action_interval) == 0) or
                        (proposed == 'need' and self.cfg.enable_need_guidance and self.tick % max(1,self.cfg.need_research_interval) == 0) or
                        (proposed == 'hypothesis' and self.cfg.enable_hypotheses and self.tick % max(1,self.cfg.hypothesis_interval) == 0))
            if eligible: choice = proposed
        self.primary_decisions[agent.id] = (self.tick, choice)
        self.primary_counts[choice] += 1
        self.primary_events.append({'tick':self.tick,'agent':agent.id,'primary':choice,'base_action':base_action})
        # Placeholder is intercepted by act and does not grant a free rest.
        return state, base_action if choice == 'base' else 'rest'

    def act(self, agent, action, neighbors):
        reserved = self.primary_decisions.get(agent.id)
        if self.cfg.enable_primary_action_budget and reserved and reserved[0] == self.tick and reserved[1] != 'base':
            return 0.0
        if self.cfg.enable_primary_action_budget:
            self.primary_executions['base'] += 1
        return super().act(agent,action,neighbors)

    def _permit(self, aid, action):
        if self.cfg.enable_primary_action_budget:
            decision = self.primary_decisions.get(aid)
            if not decision or decision != (self.tick, action):
                return False
            if aid in self._cognitive_executed:
                self.primary_conflicts += 1
                return False
            self._cognitive_executed.add(aid)
            self.primary_executions[action] += 1
            return True
        return super()._permit(aid,action)

    def primary_metrics(self):
        return {'primary_'+k:self.primary_counts[k] for k in ('base','goal','need','hypothesis')} | {
            'executed_'+k:self.primary_executions[k] for k in ('base','goal','need','hypothesis')} | {
            'primary_conflicts':self.primary_conflicts}
