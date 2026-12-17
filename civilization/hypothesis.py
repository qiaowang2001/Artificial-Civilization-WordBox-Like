"""v2.3: goal-directed, non-omniscient hypothesis testing and observational learning.
The candidate generator does not call Physics.evaluate; only attempts can validate.
"""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations_with_replacement
from .goal_actions import GoalWorld, GoalConfig
from .open_discovery import Experiment

@dataclass
class HypothesisConfig(GoalConfig):
    enable_hypotheses: bool = True
    enable_observation: bool = True
    hypothesis_interval: int = 5
    hypothesis_agents_per_tick: int = 10
    hypothesis_search_radius: int = 5
    observation_radius: int = 2
    observation_chance: float = 0.65
    experiment_budget_per_agent: int = 30

class HypothesisWorld(GoalWorld):
    def __init__(self, config=None):
        super().__init__(config or HypothesisConfig())
        self.hypothesis_counts = Counter()
        self.hypothesis_events = []
        self.hypothesis_trials = Counter()
        self._observed_event_index = 0

    def _log_h(self, kind, agent, **data):
        self.hypothesis_counts[kind] += 1
        self.hypothesis_events.append(dict(tick=self.tick, kind=kind, agent=agent, **data))

    def _candidates(self, i):
        """Generate testable possibilities from held materials, not from hidden recipes."""
        stock=self.inventory[i]
        materials=sorted(k for k,v in stock.items() if v>0)
        candidates=[]
        for item in materials:
            for op,intensity in [('fire',3),('char',2)]:
                candidates.append(Experiment((item,),op,intensity))
        for a,b in combinations_with_replacement(materials,2):
            if a==b and stock[a]<2:continue
            for op in self.discovery.physics.operations:
                candidates.append(Experiment((a,b),op,4 if op=='hammer' else 2))
        mind=self.discovery.minds[i]
        # Try untested experiments before repeating failed trials. No physics oracle.
        candidates.sort(key=lambda e:(self.hypothesis_trials[(i,e.signature)],
            -mind.experience.get(e.signature,0),e.signature))
        return candidates

    def _try_hypothesis(self,i):
        if i not in self.agents or self.agents[i].energy<5:return
        if sum(n for (aid,_),n in self.hypothesis_trials.items() if aid==i)>=self.cfg.experiment_budget_per_agent:return
        candidates=self._candidates(i)
        if not candidates:
            # Search for a primitive material that could broaden the experiment space.
            agent=self.agents[i]
            for resource in ('stone','wood','fiber','clay','ore'):
                if self.inventory[i][resource]>0:continue
                pos=self._resource_target(agent,resource)
                if pos is None:continue
                if pos==(agent.x,agent.y):
                    self.resource_maps[resource][agent.y][agent.x]-=1
                    self.inventory[i][resource]+=1
                    agent.energy=max(0,agent.energy-0.12)
                    self._log_h('research_gather',i,resource=resource)
                elif self.travel_one(i,pos):
                    self._log_h('research_travel',i,resource=resource)
                return
            self._log_h('no_testable_material',i)
            return
        exp=candidates[0]
        self.hypothesis_trials[(i,exp.signature)]+=1
        success=self._attempt(i,exp)
        self._log_h('hypothesis_success' if success else 'hypothesis_failure',i,signature=exp.signature)

    def _observe_successes(self):
        """A nearby witness can learn a successful demonstrated experiment.
        No remote/global learning; no transmission of unvalidated claims.
        """
        events=self.discovery_events[self._observed_event_index:]
        self._observed_event_index=len(self.discovery_events)
        if not self.cfg.enable_observation:return
        for event in events:
            if event.get('kind')!='discovery':continue
            teacher=event['agent']
            if teacher not in self.agents:continue
            source=self.agents[teacher]
            signature=event['signature']
            for student in sorted(self.agents):
                if student==teacher:continue
                a=self.agents[student]
                dx=min(abs(a.x-source.x),self.cfg.width-abs(a.x-source.x))
                dy=min(abs(a.y-source.y),self.cfg.height-abs(a.y-source.y))
                if dx+dy>self.cfg.observation_radius:continue
                if self.rng.random()>=self.cfg.observation_chance:continue
                if signature in self.discovery.minds[student].knowledge:continue
                if self.discovery.teach(teacher,student,signature):
                    self.discovery.minds[student].knowledge[signature]['source']=f'observed:{teacher}'
                    self._log_h('observed_learning',student,teacher=teacher,signature=signature)

    def hypothesis_metrics(self):
        return dict(hypothesis_attempts=self.hypothesis_counts['hypothesis_success']+self.hypothesis_counts['hypothesis_failure'],
            hypothesis_successes=self.hypothesis_counts['hypothesis_success'],
            research_gathers=self.hypothesis_counts['research_gather'],
            observed_learning=self.hypothesis_counts['observed_learning'])

    def step(self):
        super().step()
        self._observe_successes()
        if not self.cfg.enable_hypotheses or self.tick%max(1,self.cfg.hypothesis_interval):return
        ids=sorted(self.agents)
        if not ids:return
        start=(self.tick//max(1,self.cfg.hypothesis_interval))%len(ids)
        ids=(ids[start:]+ids[:start])[:self.cfg.hypothesis_agents_per_tick]
        for i in ids:self._try_hypothesis(i)
        self._observe_successes()
