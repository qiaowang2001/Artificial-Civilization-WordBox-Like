"""v2.2: persistent bounded goal execution. Known recipes only; local resource sensing.
This is an abstract simulation, not an unrestricted invention engine.
"""
from collections import Counter
from dataclasses import dataclass
from .cumulative import CumulativeWorld, CumulativeConfig
from .ecosystem import RESOURCES

@dataclass
class GoalConfig(CumulativeConfig):
    enable_goal_execution: bool = True
    goal_action_interval: int = 3
    goal_search_radius: int = 5
    goal_timeout: int = 90
    goal_max_agents_per_tick: int = 12

class GoalWorld(CumulativeWorld):
    def __init__(self, config=None):
        super().__init__(config or GoalConfig())
        self.goal_states = {}
        self.goal_events = []
        self.goal_counts = Counter()

    def _event_goal(self, kind, i, **extra):
        self.goal_counts[kind] += 1
        self.goal_events.append(dict(tick=self.tick, kind=kind, agent=i, **extra))

    def _recipes(self, i):
        mind = self.discovery.minds[i]
        recipes = []
        for data in mind.knowledge.values():
            exp, outcome = data['experiment'], data['outcome']
            if outcome.success and outcome.product:
                recipes.append((exp.signature, exp, outcome.product))
        return [(e,p) for _,e,p in sorted(recipes)]

    def _requirements(self, i, target):
        """Return (first known craft, missing primitive material) or (None,None).
        Counter reservation prevents treating the same stock unit as available twice.
        """
        recipes = self._recipes(i)
        stock = Counter(self.inventory[i])
        stock[target] = 0  # require an additional target item
        def expand(item, depth, active):
            if stock[item] >= 1:
                stock[item] -= 1
                return [], []
            if item in RESOURCES or item in ('charcoal','ceramic','copper') and not any(p==item for _,p in recipes):
                return [], [item]
            if depth <= 0 or item in active:
                return None
            for exp, product in recipes:
                if product != item:
                    continue
                saved=stock.copy(); chain=[]; missing=[]; valid=True
                for ingredient in exp.inputs:
                    result=expand(ingredient,depth-1,active|{item})
                    if result is None:
                        valid=False;break
                    chain.extend(result[0]);missing.extend(result[1])
                if valid:
                    chain.append(exp)
                    return chain,missing
                stock.clear();stock.update(saved)
            return None
        result=expand(target,self.cfg.max_plan_depth,set())
        if result is None:return None,None
        chain,missing=result
        if missing:
            return None,missing[0]
        return (chain[0] if chain else None),None

    def _resource_target(self, a, resource):
        radius=self.cfg.goal_search_radius
        candidates=[]
        for dy in range(-radius,radius+1):
            for dx in range(-radius,radius+1):
                x=(a.x+dx)%self.cfg.width; y=(a.y+dy)%self.cfg.height
                if self.resource_maps[resource][y][x] < 1 or not self.is_passable(x,y):continue
                candidates.append((abs(dx)+abs(dy),y,x))
        for _,y,x in sorted(candidates):
            if (x,y)==(a.x,a.y):return x,y
            # Bounded route: avoid expensive whole-map searches for unreachable targets.
            if self.route((a.x,a.y),(x,y),max_nodes=256):return x,y
        return None

    def _execute_goal(self,i):
        a=self.agents.get(i)
        if a is None or a.energy < 5:return
        state=self.goal_states.get(i)
        if state is None or self.tick-state['created']>self.cfg.goal_timeout:
            target=self._goal(i)
            if target is None:return
            state=dict(target=target,created=self.tick)
            self.goal_states[i]=state
            self._event_goal('goal_started',i,target=target)
        target=state['target']
        if self.inventory[i][target]>0:
            self._event_goal('goal_completed',i,target=target)
            self.goal_states.pop(i,None)
            return
        craft,missing=self._requirements(i,target)
        if missing is not None:
            if missing not in self.resource_maps:
                self.goal_counts['blocked_unknown_material']+=1
                return
            pos=self._resource_target(a,missing)
            if pos is None:
                self.goal_counts['resource_not_visible']+=1
                return
            if pos != (a.x,a.y):
                if self.travel_one(i,pos):
                    self._event_goal('goal_travel',i,resource=missing)
                return
            self.resource_maps[missing][a.y][a.x]-=1
            self.inventory[i][missing]+=1
            a.energy-=.12
            self._event_goal('goal_gather',i,resource=missing)
            return
        if craft is None:
            self.goal_counts['blocked_unknown_recipe']+=1
            return
        if self._attempt(i,craft):
            self._event_goal('goal_craft',i,product=self.discovery.physics.evaluate(craft).product)

    def goal_metrics(self):
        return dict(active_goals=len(self.goal_states),
            goals_started=self.goal_counts['goal_started'],
            goals_completed=self.goal_counts['goal_completed'],
            goal_gathers=self.goal_counts['goal_gather'],
            goal_travels=self.goal_counts['goal_travel'],
            goal_crafts=self.goal_counts['goal_craft'],
            blocked_unknown_recipes=self.goal_counts['blocked_unknown_recipe'])

    def step(self):
        super().step()
        self._sync_minds()
        for i in list(self.goal_states):
            if i not in self.agents:self.goal_states.pop(i,None)
        if not self.cfg.enable_goal_execution or self.tick%max(1,self.cfg.goal_action_interval):return
        # Rotate eligible agents to avoid repeatedly privileging low IDs.
        ids=sorted(self.agents)
        if not ids:return
        offset=(self.tick//max(1,self.cfg.goal_action_interval))%len(ids)
        ids=(ids[offset:]+ids[:offset])[:self.cfg.goal_max_agents_per_tick]
        for i in ids:self._execute_goal(i)
