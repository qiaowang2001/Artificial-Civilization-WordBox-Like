"""Empirical, bounded world model and reusable two-step options.
Predictions are learned from *observed* outcomes, never granted access to hidden
physical recipes. This is not a neural world model.
"""
from collections import defaultdict, deque
from dataclasses import dataclass, field

@dataclass(frozen=True)
class Outcome:
    tick: int
    agent_id: int
    context: tuple
    action: str
    status: str
    reason: str
    energy_delta: float
    reward: float
    elapsed: int = 1

@dataclass
class Estimate:
    count: int = 0
    mean_reward: float = 0.0
    successes: int = 0
    def observe(self, outcome):
        self.count += 1
        self.mean_reward += (outcome.reward-self.mean_reward)/self.count
        self.successes += outcome.status == 'success'
    @property
    def success_rate(self):
        return self.successes/self.count if self.count else 0.0

@dataclass(frozen=True)
class Skill:
    actions: tuple
    demonstrations: int
    mean_return: float

class ExperienceModel:
    def __init__(self, max_history=128):
        self.estimates = defaultdict(Estimate)
        self.history = deque(maxlen=max_history)
        self.skills = {}
    def record(self, outcome):
        self.estimates[(outcome.context,outcome.action)].observe(outcome)
        self.history.append(outcome)
        if len(self.history)<2:return
        a,b=self.history[-2],self.history[-1]
        if a.agent_id!=b.agent_id or b.tick!=a.tick+1 or a.context!=b.context:return
        if a.status=='blocked' or b.status=='blocked':return
        seq=(a.action,b.action)
        # A learned option is a repeated *observed* sequence, not an invented action.
        key=(a.context,seq)
        old=self.skills.get(key)
        ret=a.reward+b.reward
        n=1 if old is None else old.demonstrations+1
        mean=ret if old is None else old.mean_return+(ret-old.mean_return)/n
        self.skills[key]=Skill(seq,n,mean)
    def predict(self,context,action,prior=0.0):
        est=self.estimates.get((context,action))
        if not est:return prior,0
        return est.mean_reward,est.count
    def best_skill(self,context,available,min_demos=2):
        options=[s for (ctx,_),s in self.skills.items() if ctx==context and s.demonstrations>=min_demos and all(a in available for a in s.actions)]
        return max(options,key=lambda s:s.mean_return,default=None)
    def export(self):
        return {'estimates':[{'context':list(c),'action':a,'count':e.count,'mean_reward':round(e.mean_reward,4),'success_rate':round(e.success_rate,4)} for (c,a),e in self.estimates.items()],
                'skills':[{'context':list(c),'actions':list(s.actions),'demonstrations':s.demonstrations,'mean_return':round(s.mean_return,4)} for (c,_),s in self.skills.items()]}
