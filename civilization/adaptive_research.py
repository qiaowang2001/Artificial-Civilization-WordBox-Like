"""v2.5 adaptive research: survival-aware scheduling and provenance inspection.
This is a toy research policy; it does not access hidden physical outcomes.
"""
from dataclasses import dataclass
from collections import Counter
from .needs_discovery import NeedsWorld, NeedsConfig

@dataclass
class AdaptiveConfig(NeedsConfig):
    enable_adaptive_budget: bool = True
    minimum_research_energy: float = 12.0
    research_energy_reserve: float = 6.0
    maximum_research_share: float = 0.25
    research_window: int = 20
    enable_experiment_retries: bool = False

class AdaptiveWorld(NeedsWorld):
    def __init__(self, config=None):
        super().__init__(config or AdaptiveConfig())
        self.research_ledger = {}
        self.adaptive_counts = Counter()
        self.research_decisions = []

    def _research_permission(self, i):
        agent=self.agents.get(i)
        if agent is None:return False,'missing'
        if not self.cfg.enable_adaptive_budget:return True,'unrestricted'
        if agent.energy < max(self.cfg.minimum_research_energy,self.cfg.research_energy_reserve+self.cfg.discovery_energy_cost):
            return False,'energy_reserve'
        # Sliding window of executed research attempts; no permanent ID penalty.
        recent=[t for t in self.research_ledger.get(i,[]) if self.tick-t < self.cfg.research_window]
        self.research_ledger[i]=recent
        cap=max(1,int(self.cfg.research_window*self.cfg.maximum_research_share))
        if len(recent)>=cap:return False,'action_budget'
        return True,'allowed'

    def _need_research(self,i):
        allowed,reason=self._research_permission(i)
        if not allowed:
            self.adaptive_counts[reason]+=1
            return
        previous=self.need_metrics()['need_experiments']
        super()._need_research(i)
        if self.need_metrics()['need_experiments']>previous:
            self.research_ledger.setdefault(i,[]).append(self.tick)
            self.adaptive_counts['research_executed']+=1

    def adaptive_metrics(self):
        return {'adaptive_research_executed':self.adaptive_counts['research_executed'],
            'research_skipped_energy':self.adaptive_counts['energy_reserve'],
            'research_skipped_budget':self.adaptive_counts['action_budget'],
            'research_attempt_success_rate':round(self.need_counts['experiment_success']/max(1,self.need_metrics()['need_experiments']),4)}

    def knowledge_network(self):
        """Provenance edges for currently living learners; source strings are claims, not proof of original invention."""
        nodes=[];edges=[]
        for aid in sorted(self.agents):
            mind=self.discovery.minds.get(aid)
            if mind is None:continue
            nodes.append({'agent':aid,'generation':self.agents[aid].generation if hasattr(self.agents[aid],'generation') else None,
                          'known_count':len(mind.knowledge)})
            for sig,data in sorted(mind.knowledge.items()):
                source=str(data.get('source','unknown'))
                edges.append({'agent':aid,'signature':sig,'source':source,'tick':data.get('tick')})
        return {'nodes':nodes,'knowledge_edges':edges}
