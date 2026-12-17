"""v2.4: bounded, needs-biased experimentation without consulting hidden Physics outcomes."""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations_with_replacement
from .hypothesis import HypothesisWorld, HypothesisConfig
from .open_discovery import Experiment

@dataclass
class NeedsConfig(HypothesisConfig):
    enable_need_guidance: bool = True
    need_research_interval: int = 3
    need_research_agents: int = 12
    need_research_radius: int = 7
    need_experiment_budget: int = 60

# Affordance priors: materials and operations associated with a problem, not success recipes.
# They never reveal products, inputs of successful recipes, or physics evaluation.
NEED_PRIORS = {
    'cutting': {'materials': ('stone','wood','ore'), 'operations': ('cut','bind','hammer')},
    'storage': {'materials': ('clay','fiber','wood','reed'), 'operations': ('fire','bind','assemble')},
    'crafting': {'materials': ('wood','stone','fiber'), 'operations': ('cut','bind','assemble')},
}

class NeedsWorld(HypothesisWorld):
    def __init__(self, config=None):
        super().__init__(config or NeedsConfig())
        self.need_events=[]
        self.need_counts=Counter()
        self.need_trials=Counter()
        self._need_cursor=0

    def _need_event(self, kind, i, **kwargs):
        self.need_counts[kind]+=1
        self.need_events.append(dict(tick=self.tick, kind=kind, agent=i, **kwargs))

    def _need(self, i):
        inv=self.inventory[i]
        if inv['artifact:cutting_tool']<=0:return 'cutting'
        if inv['grain']>=2 and inv['artifact:storage']<=0:return 'storage'
        if inv['artifact:workbench']<=0:return 'crafting'
        return None

    def _candidate_experiments(self,i,need):
        stock=self.inventory[i]
        available=sorted(k for k,n in stock.items() if n>0 and (k in ('stone','wood','ore','clay','fiber','reed','charcoal','ceramic','copper') or k.startswith('artifact:')))
        candidates=[]
        for a in available:
            for op in ('fire','char'):
                candidates.append(Experiment((a,),op,3 if op=='fire' else 2))
        for a,b in combinations_with_replacement(available,2):
            if a==b and stock[a]<2:continue
            for op in self.discovery.physics.operations:
                candidates.append(Experiment((a,b),op,4 if op=='hammer' else 2))
        priors=NEED_PRIORS[need]
        mind=self.discovery.minds[i]
        def rank(exp):
            # Prefer novelty and relevant affordances, not a hidden physics oracle.
            novelty=self.need_trials[(i,exp.signature)]
            known=exp.signature in mind.knowledge
            relevance=sum(x in priors['materials'] for x in exp.inputs)+int(exp.operation in priors['operations'])
            return (known,novelty,-relevance,exp.signature)
        return sorted(candidates,key=rank)

    def _need_research(self,i):
        if i not in self.agents or self.agents[i].energy<5:return
        need=self._need(i)
        if need is None:return
        if sum(n for (aid,_),n in self.need_trials.items() if aid==i)>=self.cfg.need_experiment_budget:return
        options=self._candidate_experiments(i,need)
        if options:
            exp=options[0]
            self.need_trials[(i,exp.signature)]+=1
            outcome=self._attempt(i,exp)
            self._need_event('experiment_success' if outcome else 'experiment_failure',i,need=need,signature=exp.signature)
            return
        a=self.agents[i]
        # Search only local visible resources; no knowledge of hidden recipes.
        preferred=NEED_PRIORS[need]['materials']
        for material in preferred:
            if self.inventory[i][material]>0 or material not in self.resource_maps:continue
            original=self.cfg.goal_search_radius
            try:
                self.cfg.goal_search_radius=self.cfg.need_research_radius
                pos=self._resource_target(a,material)
            finally:
                self.cfg.goal_search_radius=original
            if pos is None:continue
            if pos==(a.x,a.y):
                self.resource_maps[material][a.y][a.x]-=1
                self.inventory[i][material]+=1
                a.energy=max(0,a.energy-0.12)
                self._need_event('research_gather',i,need=need,material=material)
            elif self.travel_one(i,pos):
                self._need_event('research_travel',i,need=need,material=material)
            return
        self._need_event('research_blocked',i,need=need)

    def need_metrics(self):
        return dict(need_experiments=self.need_counts['experiment_success']+self.need_counts['experiment_failure'],
            need_successes=self.need_counts['experiment_success'],
            need_gathers=self.need_counts['research_gather'],
            need_travels=self.need_counts['research_travel'])

    def step(self):
        super().step()
        if not self.cfg.enable_need_guidance or self.tick%max(1,self.cfg.need_research_interval):return
        ids=sorted(self.agents)
        if not ids:return
        offset=self._need_cursor%len(ids)
        self._need_cursor+=1
        for i in (ids[offset:]+ids[:offset])[:self.cfg.need_research_agents]:
            self._need_research(i)
        self._observe_successes()
