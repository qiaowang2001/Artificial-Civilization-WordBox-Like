"""v3.0 empirical lookahead and skill learning integrated with v2.9 intents.
Limited to primary actions; legacy background actions remain outside the budget.
"""
from dataclasses import dataclass
from collections import defaultdict,Counter
from .learning_intents import LearningWorld,LearningConfig
from .action_intents import ActionIntent
from .world_model import ExperienceModel,Outcome

@dataclass
class PlanningConfig(LearningConfig):
    enable_planning: bool = True
    planning_exploration: float = 0.10
    planning_discount: float = 0.65
    planning_prior_weight: float = 0.4
    min_skill_demonstrations: int = 2

class PlanningWorld(LearningWorld):
    def __init__(self,config=None):
        self.models=defaultdict(ExperienceModel)
        self.outcomes=[]
        self.skill_usage=Counter()
        self.pending_skill={}
        super().__init__(config or PlanningConfig())

    def decide(self,agent,neighbors):
        if not self.cfg.enable_planning:
            return super().decide(agent,neighbors)
        from .cognitive_scheduler import CognitiveWorld
        _,base_action=CognitiveWorld.decide(self,agent,neighbors)
        context=self._context(agent)
        options=self._available(agent)
        model=self.models[agent.id]
        # Commit to second action only if it remains eligible, otherwise replan.
        queued=self.pending_skill.pop(agent.id,None)
        if queued in options:
            kind=queued
            self.skill_usage['continued']+=1
        elif self.rng.random()<self.cfg.planning_exploration:
            kind=self.rng.choice(options)
        else:
            prior={'base':self.cfg.action_prior_base,'goal':self.cfg.action_prior_goal,'need':self.cfg.action_prior_need,'hypothesis':self.cfg.action_prior_hypothesis}
            def score(action):
                estimate,n=model.predict(context,action,prior[action])
                estimate=(n*estimate+self.cfg.planning_prior_weight*prior[action])/(n+self.cfg.planning_prior_weight)
                # Short horizon, empirical continuation value, not a simulator rollout.
                future=max((model.predict(context,k,prior[k])[0] for k in options),default=0)
                return estimate+self.cfg.planning_discount*future
            skill=model.best_skill(context,options,self.cfg.min_skill_demonstrations)
            if skill and skill.mean_return>score(skill.actions[0]):
                kind=skill.actions[0]
                self.pending_skill[agent.id]=skill.actions[1]
                self.skill_usage['started']+=1
            else:kind=max(options,key=lambda k:(score(k),-options.index(k)))
        intent=ActionIntent(self.tick,agent.id,kind,base_action,agent.energy)
        self.intents[agent.id]=intent
        self.primary_decisions[agent.id]=(self.tick,kind)
        self.primary_counts[kind]+=1
        self.intent_counts['selected_'+kind]+=1
        return self.state(agent,neighbors),base_action if kind=='base' else 'rest'

    def act(self,agent,action,neighbors):
        intent=self.intents.get(agent.id)
        before=len(self.learning_events)
        reward=super().act(agent,action,neighbors)
        if intent and intent.tick==self.tick and len(self.learning_events)>before:
            event=self.learning_events[-1]
            result=Outcome(self.tick,agent.id,tuple(event['context']),intent.kind,event['status'],event['reason'],event['energy_delta'],event['learning_reward'])
            self.models[agent.id].record(result)
            self.outcomes.append(result)
            if result.status=='blocked':self.pending_skill.pop(agent.id,None)
        return reward

    def planning_metrics(self):
        return {'observed_outcomes':len(self.outcomes),'learned_skill_sequences':sum(len(m.skills) for m in self.models.values()),'skill_starts':self.skill_usage['started'],'skill_continuations':self.skill_usage['continued']}
