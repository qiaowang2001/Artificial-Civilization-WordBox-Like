"""v2.8: primary-action intents with inline execution and auditable outcomes.

Only the core survival action and goal/need/hypothesis cognitive actions are
arbitrated. Legacy background ecology, teaching and economy remain independent.
"""
from collections import Counter
from dataclasses import dataclass
from .action_budget import ActionBudgetWorld, ActionBudgetConfig
from .goal_actions import GoalWorld
from .needs_discovery import NeedsWorld
from .hypothesis import HypothesisWorld

@dataclass(frozen=True)
class ActionIntent:
    tick: int
    agent_id: int
    kind: str
    base_action: str
    energy_before: float

@dataclass
class IntentConfig(ActionBudgetConfig):
    primary_cognition_probability: float = 0.45
    intent_min_energy: float = 9.0

class IntentWorld(ActionBudgetWorld):
    def __init__(self, config=None):
        super().__init__(config or IntentConfig())
        self.intents = {}
        self.intent_events = []
        self.intent_counts = Counter()
        self._inline_execution = False

    def decide(self, agent, neighbors):
        # Bypass v2.7's separate eligibility gating: select only actions that
        # can actually execute in this tick, and reserve the primary slot.
        from .cognitive_scheduler import CognitiveWorld
        state, base_action = CognitiveWorld.decide(self, agent, neighbors)
        kind = 'base'
        if (self.cfg.enable_primary_action_budget and
                agent.energy >= self.cfg.intent_min_energy and
                self.rng.random() < self.cfg.primary_cognition_probability):
            proposal = self._choice(agent.id)
            eligible = {'goal':self.cfg.enable_goal_execution,
                        'need':self.cfg.enable_need_guidance,
                        'hypothesis':self.cfg.enable_hypotheses}
            if eligible.get(proposal, False):
                kind = proposal
        intent = ActionIntent(self.tick,agent.id,kind,base_action,agent.energy)
        self.intents[agent.id] = intent
        self.primary_decisions[agent.id] = (self.tick,kind)
        self.primary_counts[kind] += 1
        self.intent_counts['selected_'+kind] += 1
        return state, base_action if kind == 'base' else 'rest'

    def act(self, agent, action, neighbors):
        intent = self.intents.get(agent.id)
        if not self.cfg.enable_primary_action_budget or intent is None or intent.tick != self.tick:
            return super().act(agent,action,neighbors)
        if intent.kind == 'base':
            from .core import World
            reward = World.act(self,agent,action,neighbors)
            self.primary_executions['base'] += 1
            self._record(intent, 'executed', reward)
            return reward
        # Execute the cognitive action in the reserved slot immediately, rather
        # than relying on legacy periodic post-step loops that may skip it.
        before = agent.energy
        self._inline_execution = True
        try:
            if intent.kind == 'goal':
                GoalWorld._execute_goal(self,agent.id)
            elif intent.kind == 'need':
                NeedsWorld._need_research(self,agent.id)
            elif intent.kind == 'hypothesis':
                HypothesisWorld._try_hypothesis(self,agent.id)
        finally:
            self._inline_execution = False
        # Cognitive actions consume the primary opportunity even if blocked.
        # Charge a modest time/energy cost on no-op actions.
        agent.energy = max(0.0,agent.energy-0.12)
        reward = agent.energy-before
        self.primary_executions[intent.kind] += 1
        self._record(intent,'executed',reward)
        return reward

    def _record(self,intent,status,reward):
        self.intent_counts['executed_'+intent.kind] += 1
        self.intent_events.append({'tick':intent.tick,'agent':intent.agent_id,
            'kind':intent.kind,'status':status,'energy_delta':round(reward,4)})

    def _permit(self, aid, action):
        # Legacy overlay loops must never execute an additional primary action.
        return False

    def intent_metrics(self):
        return {'intent_'+k:int(v) for k,v in sorted(self.intent_counts.items())}
