"""v2.9: per-agent contextual action-value learning over v2.8 intents.

This is a bounded contextual bandit, not a full world model or globally
unified scheduler. A selected action may fail; all results are logged.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from .action_intents import IntentWorld, IntentConfig, ActionIntent
from .cognitive_scheduler import CognitiveWorld
from .core import World
from .goal_actions import GoalWorld
from .needs_discovery import NeedsWorld
from .hypothesis import HypothesisWorld

@dataclass
class LearningConfig(IntentConfig):
    enable_action_learning: bool = True
    action_learning_rate: float = 0.18
    action_exploration: float = 0.12
    action_prior_base: float = 0.65
    action_prior_goal: float = 0.30
    action_prior_need: float = 0.25
    action_prior_hypothesis: float = 0.15
    action_min_energy: float = 9.0

class LearningWorld(IntentWorld):
    def __init__(self, config=None):
        super().__init__(config or LearningConfig())
        self.action_values = defaultdict(dict)  # agent id -> (context, kind) -> estimate
        self.action_visits = Counter()
        self.action_outcomes = Counter()
        self.learning_events = []

    def _context(self, agent):
        return ('critical' if agent.energy < 9 else 'low' if agent.energy < 17 else 'healthy',
                bool(self.goal_states.get(agent.id)), bool(self._need(agent.id)))

    def _available(self, agent):
        actions=['base']
        if agent.energy >= self.cfg.action_min_energy:
            if self.cfg.enable_goal_execution: actions.append('goal')
            if self.cfg.enable_need_guidance and self._need(agent.id): actions.append('need')
            if self.cfg.enable_hypotheses: actions.append('hypothesis')
        return actions

    def decide(self, agent, neighbors):
        # Read the base survival policy, without v2.8's random cognition gate.
        state, base_action = CognitiveWorld.decide(self,agent,neighbors)
        context=self._context(agent)
        options=self._available(agent)
        priors={'base':self.cfg.action_prior_base,'goal':self.cfg.action_prior_goal,
                'need':self.cfg.action_prior_need,'hypothesis':self.cfg.action_prior_hypothesis}
        if not self.cfg.enable_action_learning:
            kind='base' if self.rng.random() >= self.cfg.primary_cognition_probability else self.rng.choice(options)
        elif self.rng.random() < self.cfg.action_exploration:
            kind=self.rng.choice(options)
        else:
            kind=max(options,key=lambda k:(self.action_values[agent.id].get((context,k),priors[k]),-options.index(k)))
        intent=ActionIntent(self.tick,agent.id,kind,base_action,agent.energy)
        self.intents[agent.id]=intent
        self.primary_decisions[agent.id]=(self.tick,kind)
        self.primary_counts[kind]+=1
        self.intent_counts['selected_'+kind]+=1
        return state,base_action if kind=='base' else 'rest'

    def act(self,agent,action,neighbors):
        intent=self.intents.get(agent.id)
        if intent is None or intent.tick!=self.tick:
            return super().act(agent,action,neighbors)
        context=self._context(agent)
        before=agent.energy
        event_lists={'goal':self.goal_events,'need':self.need_events,'hypothesis':self.hypothesis_events}
        source=event_lists.get(intent.kind)
        n_before=len(source) if source is not None else 0
        if intent.kind=='base':
            reward=World.act(self,agent,action,neighbors)
            status='success' if reward>0 else 'completed'
            reason='energy_gain' if reward>0 else 'base_action'
        else:
            self._inline_execution=True
            try:
                if intent.kind=='goal': GoalWorld._execute_goal(self,agent.id)
                elif intent.kind=='need': NeedsWorld._need_research(self,agent.id)
                elif intent.kind=='hypothesis': HypothesisWorld._try_hypothesis(self,agent.id)
            finally:
                self._inline_execution=False
            agent.energy=max(0.,agent.energy-.12)
            reward=agent.energy-before
            events=source[n_before:] if source is not None else []
            if events:
                reason=events[-1].get('kind','event')
                status='success' if any(('success' in e.get('kind','') or 'completed' in e.get('kind','') or 'crafted' in e.get('kind','') or 'discovered' in e.get('kind','')) for e in events) else 'progress'
            else:
                reason='no_progress';status='blocked'
        # Progress is valued, but energy loss and unsuccessful actions are costly.
        signal=max(-3.,min(3.,reward))
        if status=='success': signal+=1.5
        elif status=='progress': signal+=0.25
        elif status=='blocked': signal-=0.7
        if agent.energy<6: signal-=0.6
        key=(context,intent.kind)
        if self.cfg.enable_action_learning:
            prior={'base':self.cfg.action_prior_base,'goal':self.cfg.action_prior_goal,
                   'need':self.cfg.action_prior_need,'hypothesis':self.cfg.action_prior_hypothesis}[intent.kind]
            old=self.action_values[agent.id].get(key,prior)
            self.action_values[agent.id][key]=old+self.cfg.action_learning_rate*(signal-old)
        self.action_visits[(context,intent.kind)]+=1
        self.action_outcomes[(intent.kind,status)]+=1
        self.primary_executions[intent.kind]+=1
        self._record(intent,status,reward)
        self.learning_events.append({'tick':self.tick,'agent':agent.id,'context':list(context),
            'kind':intent.kind,'status':status,'reason':reason,'energy_delta':round(reward,4),
            'learning_reward':round(signal,4),
            'estimated_value':round(self.action_values.get(agent.id,{}).get(key,0),4)})
        return reward

    def learning_metrics(self):
        return {'action_'+kind+'_'+status:n for (kind,status),n in sorted(self.action_outcomes.items())}
