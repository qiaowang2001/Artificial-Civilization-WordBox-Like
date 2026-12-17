"""v2.6 bounded autonomous cognitive action arbitration.

Agents select among goal execution, need-guided research, hypothesis research and
rest. Physics and action effects remain controlled by the world. This schedules
only the newer cognitive overlays; legacy survival/ecology actions still run in
base world.step() and are not yet mutually exclusive.
"""
from collections import Counter
from dataclasses import dataclass
from .adaptive_research import AdaptiveWorld, AdaptiveConfig

@dataclass
class CognitiveConfig(AdaptiveConfig):
    enable_cognitive_scheduler: bool = True
    cognitive_min_energy: float = 9.0
    cognitive_goal_weight: float = 2.2
    cognitive_research_weight: float = 1.0
    cognitive_hypothesis_weight: float = 0.65
    cognitive_exploration: float = 0.08

class CognitiveWorld(AdaptiveWorld):
    def __init__(self, config=None):
        super().__init__(config or CognitiveConfig())
        self.cognitive_choices = Counter()
        self.cognitive_events = []
        self._cognitive_cache_tick = -1
        self._cognitive_choices_by_agent = {}
        self._cognitive_executed = set()

    def _choice(self, aid):
        if self._cognitive_cache_tick != self.tick:
            self._cognitive_cache_tick = self.tick
            self._cognitive_choices_by_agent.clear()
            self._cognitive_executed.clear()
        if aid in self._cognitive_choices_by_agent:
            return self._cognitive_choices_by_agent[aid]
        agent = self.agents.get(aid)
        if agent is None or agent.energy < self.cfg.cognitive_min_energy:
            choice = 'rest'
        else:
            need = self._need(aid)
            goal = self.goal_states.get(aid)
            scores = {
                'goal': self.cfg.cognitive_goal_weight * (1.0 if goal else 0.35),
                'need': self.cfg.cognitive_research_weight * (1.0 if need else 0.0),
                'hypothesis': self.cfg.cognitive_hypothesis_weight,
                'rest': 0.15 + 3.0 / max(1.0, agent.energy),
            }
            if not self.cfg.enable_goal_execution: scores['goal'] = -1
            if not self.cfg.enable_need_guidance or need is None: scores['need'] = -1
            if not self.cfg.enable_hypotheses: scores['hypothesis'] = -1
            allowed, _ = self._research_permission(aid)
            if not allowed:
                scores['need'] = -1
                scores['hypothesis'] = -1
            if self.rng.random() < self.cfg.cognitive_exploration:
                choices = [k for k, v in scores.items() if v >= 0]
                choice = self.rng.choice(choices)
            else:
                choice = max(scores, key=lambda k: (scores[k], k))
        self._cognitive_choices_by_agent[aid] = choice
        self.cognitive_choices[choice] += 1
        self.cognitive_events.append({'tick': self.tick, 'agent': aid, 'choice': choice})
        return choice

    def _permit(self, aid, action):
        if not self.cfg.enable_cognitive_scheduler:
            return True
        if aid in self._cognitive_executed:
            return False
        if self._choice(aid) != action:
            return False
        self._cognitive_executed.add(aid)
        return True

    def _execute_goal(self, aid):
        if self._permit(aid, 'goal'):
            return super()._execute_goal(aid)

    def _try_hypothesis(self, aid):
        if self._permit(aid, 'hypothesis'):
            before = self.hypothesis_metrics()['hypothesis_attempts']
            result = super()._try_hypothesis(aid)
            if self.hypothesis_metrics()['hypothesis_attempts'] > before:
                self.research_ledger.setdefault(aid, []).append(self.tick)
            return result

    def _need_research(self, aid):
        if self._permit(aid, 'need'):
            return super()._need_research(aid)

    def cognitive_metrics(self):
        return {f'choice_{k}': self.cognitive_choices[k]
                for k in ('goal','need','hypothesis','rest')}
