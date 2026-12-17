"""Parameterized production skills: observed demonstrations, bounded execution, cultural transmission.
No hidden recipes are revealed; all plans use the agent's known experiment outcomes.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from .planning_learning import PlanningWorld, PlanningConfig

@dataclass(frozen=True)
class ProductionSkill:
    target: str
    demonstrations: int = 1
    successes: int = 1
    origin: int = -1

@dataclass
class SkillConfig(PlanningConfig):
    enable_skill_culture: bool = True
    skill_teaching_interval: int = 7
    skill_teaching_probability: float = 0.35
    skill_min_demonstrations: int = 1

class SkillWorld(PlanningWorld):
    def __init__(self,config=None):
        self.production_skills=defaultdict(dict)
        self.skill_events=[]
        self.skill_stats=Counter()
        self._goal_event_cursor=0
        super().__init__(config or SkillConfig())

    def _record_skill(self,agent_id,target,origin=None):
        if agent_id not in self.agents:return False
        existing=self.production_skills[agent_id].get(target)
        if existing:
            self.production_skills[agent_id][target]=ProductionSkill(target,existing.demonstrations+1,existing.successes+1,existing.origin)
            return False
        self.production_skills[agent_id][target]=ProductionSkill(target,1,1,agent_id if origin is None else origin)
        self.skill_stats['new_skills']+=1
        self.skill_events.append({'tick':self.tick,'kind':'skill_acquired','agent':agent_id,'target':target,'origin':agent_id if origin is None else origin})
        return True

    def _goal(self,agent_id):
        # Prefer a personally demonstrated and still-needed product, but only if
        # its recipes remain in the agent's own knowledge store.
        inv=self.inventory[agent_id]
        for target,skill in sorted(self.production_skills[agent_id].items(),key=lambda x:(-x[1].demonstrations,x[0])):
            if inv[target]<=0 and self._requirements(agent_id,target)!=(None,None):
                return target
        return super()._goal(agent_id)

    def _attempt(self,agent_id,experiment):
        success=super()._attempt(agent_id,experiment)
        if success:
            product=self.discovery.physics.evaluate(experiment).product
            if product and product.startswith("artifact:"):
                self._record_skill(agent_id,product)
                self.skill_stats["demonstrated_crafts"]+=1
        return success

    def _observe_completed_crafts(self):
        # Only successful production in the real world becomes a demonstrated skill.
        new=self.goal_events[self._goal_event_cursor:]
        self._goal_event_cursor=len(self.goal_events)
        for e in new:
            if e.get('kind')=='goal_craft' and e.get('agent') in self.agents:
                self._record_skill(e['agent'],e['product'])
                self.skill_stats['demonstrated_crafts']+=1

    def teach_skill(self,teacher_id,learner_id,target):
        if not self.cfg.enable_skill_culture:return False
        if teacher_id not in self.agents or learner_id not in self.agents:return False
        if target not in self.production_skills[teacher_id]:return False
        if target in self.production_skills[learner_id]:return False
        teacher=self.agents[teacher_id]; learner=self.agents[learner_id]
        if abs(teacher.x-learner.x)+abs(teacher.y-learner.y)>2:return False
        # Teaching a procedure also requires transmitting its actual known recipes.
        known=self.discovery.minds[teacher_id].knowledge
        relevant={sig:data for sig,data in known.items() if data['outcome'].success}
        if not any(data['outcome'].product==target for data in relevant.values()):return False
        student=self.discovery.minds[learner_id].knowledge
        for sig,data in relevant.items():
            if sig not in student:
                student[sig]={**data,'source':'skill_teaching','tick':self.tick,'teacher':teacher_id}
        self.production_skills[learner_id][target]=ProductionSkill(target,1,0,teacher_id)
        self.skill_stats['skill_teachings']+=1
        self.skill_events.append({'tick':self.tick,'kind':'skill_taught','agent':learner_id,'teacher':teacher_id,'target':target})
        return True

    def step(self):
        super().step()
        if not self.cfg.enable_skill_culture or self.tick%max(1,self.cfg.skill_teaching_interval):return
        for teacher_id in sorted(self.agents):
            if not self.production_skills[teacher_id] or self.rng.random()>self.cfg.skill_teaching_probability:continue
            a=self.agents[teacher_id]
            recipients=sorted((b.id for b in self.nearby(a) if b.id!=teacher_id and b.id in self.agents))
            for target in sorted(self.production_skills[teacher_id]):
                if any(self.teach_skill(teacher_id,j,target) for j in recipients):break

    def skill_metrics(self):
        return {'demonstrated_crafts':self.skill_stats['demonstrated_crafts'],
                'new_skills':self.skill_stats['new_skills'],
                'skill_teachings':self.skill_stats['skill_teachings'],
                'living_skill_holders':sum(bool(self.production_skills[i]) for i in self.agents)}
