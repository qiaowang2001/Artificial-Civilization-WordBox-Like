"""v3.3: one bounded plan step per permitted goal action.

Uses only the actor's verified recipes; no free inventory creation. This is an
optional executor overlay on the legacy cognitive action budget, not a fully
unified economy/ecology scheduler.
"""
from collections import Counter
from dataclasses import dataclass
from .compositional_skills import CompositionalWorld, CompositionalConfig

@dataclass
class ExecutionConfig(CompositionalConfig):
    enable_skill_execution: bool = True
    execution_replan_interval: int = 1

class ExecutionWorld(CompositionalWorld):
    def __init__(self, config=None):
        self.execution_events=[]
        self.execution_counts=Counter()
        self._execution_tick={}
        super().__init__(config or ExecutionConfig())

    def _log_execution(self,agent,kind,**data):
        self.execution_counts[kind]+=1
        self.execution_events.append({'tick':self.tick,'agent':agent,'kind':kind,**data})

    def _execute_goal(self,agent_id):
        if not self.cfg.enable_skill_execution:
            return super()._execute_goal(agent_id)
        if self._execution_tick.get(agent_id)==self.tick:
            return
        self._execution_tick[agent_id]=self.tick
        agent=self.agents.get(agent_id)
        if agent is None or agent.energy<5:
            self._log_execution(agent_id,'blocked_energy')
            return
        state=self.goal_states.get(agent_id)
        if state is None or self.tick-state['created']>self.cfg.goal_timeout:
            target=self._goal(agent_id)
            if target is None:
                self._log_execution(agent_id,'blocked_no_goal')
                return
            state={'target':target,'created':self.tick}
            self.goal_states[agent_id]=state
            self._event_goal('goal_started',agent_id,target=target)
        target=state['target']
        if self.inventory[agent_id][target]>0:
            self._event_goal('goal_completed',agent_id,target=target)
            self.goal_states.pop(agent_id,None)
            self._log_execution(agent_id,'completed',target=target)
            return
        plan=self.propose_plan(agent_id,target)
        if not plan or not plan.feasible or not plan.steps:
            self._log_execution(agent_id,'blocked_knowledge',target=target)
            return
        step=plan.steps[0]
        if step.kind=='acquire':
            if step.item not in self.resource_maps:
                self._log_execution(agent_id,'blocked_material',item=step.item)
                return
            pos=self._resource_target(agent,step.item)
            if pos is None:
                self._log_execution(agent_id,'blocked_visibility',item=step.item)
                return
            if pos!=(agent.x,agent.y):
                if self.travel_one(agent_id,pos):
                    self._event_goal('goal_travel',agent_id,resource=step.item)
                    self._log_execution(agent_id,'travel',item=step.item)
                else:self._log_execution(agent_id,'blocked_route',item=step.item)
                return
            if self.resource_maps[step.item][agent.y][agent.x]<1:
                self._log_execution(agent_id,'blocked_depleted',item=step.item)
                return
            self.resource_maps[step.item][agent.y][agent.x]-=1
            self.inventory[agent_id][step.item]+=1
            agent.energy-=.12
            self._event_goal('goal_gather',agent_id,resource=step.item)
            self._log_execution(agent_id,'gather',item=step.item)
            return
        if step.kind=='craft':
            known=self.discovery.minds[agent_id].knowledge
            data=known.get(step.signature)
            if not data or not data['outcome'].success or data['outcome'].product!=step.item:
                self._log_execution(agent_id,'blocked_knowledge',target=step.item)
                return
            experiment=data['experiment']
            needed=Counter(experiment.inputs)
            if any(self.inventory[agent_id][k]<v for k,v in needed.items()):
                self._log_execution(agent_id,'blocked_inventory',target=step.item)
                return
            if self._attempt(agent_id,experiment):
                self._event_goal('goal_craft',agent_id,product=step.item)
                self._log_execution(agent_id,'craft',product=step.item)
            else:self._log_execution(agent_id,'failed_craft',product=step.item)

    def execution_metrics(self):
        return dict(self.execution_counts)
