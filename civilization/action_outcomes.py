"""v3.5: audited skill-execution outcomes (not a global action scheduler)."""
from dataclasses import dataclass
from collections import Counter, defaultdict
from .skill_execution import ExecutionWorld, ExecutionConfig

@dataclass
class OutcomeConfig(ExecutionConfig):
    outcome_history_limit: int = 20000

STATUS = {
    'completed':'success', 'craft':'success', 'gather':'success',
    'travel':'progress',
    'failed_craft':'failed',
}

class OutcomeWorld(ExecutionWorld):
    def __init__(self, config=None):
        self.audited_outcomes=[]
        self.action_outcome_counts=Counter()
        self.primary_audit=[]
        self._audit_history_limit=20000
        super().__init__(config or OutcomeConfig())

    def _execute_goal(self, agent_id):
        actor=self.agents.get(agent_id)
        if actor is None:
            return super()._execute_goal(agent_id)
        before_pos=(actor.x,actor.y)
        before_energy=float(actor.energy)
        before_inventory=Counter(self.inventory.get(agent_id,{}))
        start=len(self.execution_events)
        result=super()._execute_goal(agent_id)
        new_events=self.execution_events[start:]
        for event in new_events:
            actor_after=self.agents.get(agent_id)
            after_inventory=Counter(self.inventory.get(agent_id,{}))
            delta={k:after_inventory[k]-before_inventory[k] for k in sorted(set(before_inventory)|set(after_inventory)) if after_inventory[k]!=before_inventory[k]}
            kind=event['kind']
            status=STATUS.get(kind,'blocked' if kind.startswith('blocked_') else 'failed')
            record={
                'tick':self.tick,'agent':agent_id,'action':kind,'status':status,
                'reason':kind if status in ('blocked','failed') else '',
                'goal':event.get('target',event.get('product',event.get('item',''))),
                'position_before':list(before_pos),
                'position_after':list((actor_after.x,actor_after.y)) if actor_after else None,
                'energy_delta':round(float(actor_after.energy)-before_energy,5) if actor_after else None,
                'inventory_delta':delta,
                'source':'skill_executor',
            }
            self.audited_outcomes.append(record)
            self.action_outcome_counts[status]+=1
        limit=max(100,self.cfg.outcome_history_limit)
        if len(self.audited_outcomes)>limit:
            del self.audited_outcomes[:len(self.audited_outcomes)-limit]
        return result

    def act(self, agent, action, neighbors):
        """Audit the selected primary action (base/goal/need/hypothesis).

        Existing skill-executor events remain separately audited. Legacy world
        subsystems may still run outside this path; do not call this global audit.
        """
        intent = self.intents.get(agent.id)
        before_energy = float(agent.energy)
        before_pos = (agent.x, agent.y)
        before_inv = Counter(self.inventory.get(agent.id, {}))
        start = len(self.learning_events)
        reward = super().act(agent, action, neighbors)
        new = self.learning_events[start:]
        event = next((e for e in reversed(new) if e.get('agent') == agent.id and e.get('tick') == self.tick), None)
        after_inv = Counter(self.inventory.get(agent.id, {}))
        delta = {k: after_inv[k]-before_inv[k] for k in sorted(set(before_inv)|set(after_inv)) if after_inv[k]!=before_inv[k]}
        rec = {
            'tick':self.tick, 'agent':agent.id,
            'intent':intent.kind if intent is not None and intent.tick==self.tick else 'legacy',
            'base_action':action,
            'status':event['status'] if event else 'unknown',
            'reason':event['reason'] if event else 'not_in_learning_path',
            'learning_reward':event.get('learning_reward') if event else None,
            'energy_delta':round(float(agent.energy)-before_energy,5),
            'position_before':list(before_pos), 'position_after':[agent.x,agent.y],
            'inventory_delta':delta,
            'source':'primary_action',
        }
        self.primary_audit.append(rec)
        if len(self.primary_audit)>self._audit_history_limit:
            del self.primary_audit[:len(self.primary_audit)-self._audit_history_limit]
        return reward

    def primary_metrics(self):
        return dict(Counter((e['intent'],e['status']) for e in self.primary_audit))

    def primary_history(self,agent_id,limit=50):
        return [r for r in self.primary_audit if r['agent']==agent_id][-limit:]

    def outcome_metrics(self):
        return dict(self.action_outcome_counts)

    def agent_history(self,agent_id,limit=50):
        return [r for r in self.audited_outcomes if r['agent']==agent_id][-limit:]
