"""v3.2: epistemically bounded, conditional multi-step skill plans.

A plan is a *proposal*, never a world mutation. Recipes are read exclusively
from the agent's verified knowledge. World execution remains authoritative.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from .parameterized_skills import SkillWorld, SkillConfig

@dataclass(frozen=True)
class SkillStep:
    kind: str  # acquire | craft
    item: str
    quantity: int = 1
    signature: str = ''

@dataclass(frozen=True)
class SkillPlan:
    target: str
    steps: tuple
    feasible: bool
    reason: str = ''

class ConditionalSkillPlanner:
    @staticmethod
    def build(target, inventory, knowledge, max_depth=6):
        recipes = sorted(((v['experiment'],v['outcome'].product)
                          for v in knowledge.values()
                          if v['outcome'].success and v['outcome'].product),
                         key=lambda x:x[0].signature)
        by_product=defaultdict(list)
        for exp,product in recipes:by_product[product].append(exp)
        stock=Counter(inventory)
        stock[target]=0  # make one additional unit
        steps=[]
        def visit(item,depth,seen):
            if stock[item]>0:
                stock[item]-=1
                return True
            if depth<=0 or item in seen:return False
            if item not in by_product:
                if item.startswith('artifact:'):
                    return False
                steps.append(SkillStep('acquire',item))
                return True
            # Deterministic first known recipe; never query hidden physics.
            exp=by_product[item][0]
            for material in exp.inputs:
                if not visit(material,depth-1,seen|{item}):return False
            steps.append(SkillStep('craft',item,signature=exp.signature))
            return True
        ok=visit(target,max_depth,set())
        return SkillPlan(target,tuple(steps) if ok else (),ok,
                         '' if ok else 'cycle_or_depth_limit')

@dataclass
class CompositionalConfig(SkillConfig):
    enable_compositional_planning: bool = True
    plan_interval: int = 5
    max_skill_depth: int = 6

class CompositionalWorld(SkillWorld):
    def __init__(self,config=None):
        self.compositional_events=[]
        self.compositional_stats=Counter()
        self.plan_cache={}
        super().__init__(config or CompositionalConfig())

    def propose_plan(self,agent_id,target):
        if agent_id not in self.agents:return None
        return ConditionalSkillPlanner.build(target,self.inventory[agent_id],
            self.discovery.minds[agent_id].knowledge,self.cfg.max_skill_depth)

    def _record_plans(self):
        for agent_id in sorted(self.agents):
            if not self.production_skills[agent_id]:continue
            # Prefer locally demonstrated skills, rather than omniscient goals.
            target=sorted(self.production_skills[agent_id],
                key=lambda t:(-self.production_skills[agent_id][t].demonstrations,t))[0]
            plan=self.propose_plan(agent_id,target)
            if plan is None:continue
            self.plan_cache[agent_id]=plan
            self.compositional_stats['plans']+=1
            self.compositional_stats['feasible_plans']+=int(plan.feasible)
            self.compositional_stats['acquisition_steps']+=sum(s.kind=='acquire' for s in plan.steps)
            self.compositional_stats['craft_steps']+=sum(s.kind=='craft' for s in plan.steps)
            self.compositional_events.append({'tick':self.tick,'agent':agent_id,'target':target,
                'feasible':plan.feasible,'reason':plan.reason,
                'steps':[vars(s) for s in plan.steps]})

    def step(self):
        super().step()
        self._observe_completed_crafts()
        if self.cfg.enable_compositional_planning and self.tick%max(1,self.cfg.plan_interval)==0:
            self._record_plans()

    def compositional_metrics(self):
        return dict(self.compositional_stats)
