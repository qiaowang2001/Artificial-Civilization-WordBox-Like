"""v1.5 persistent settlement identity, bounded local labour and material-conserving trade.
These are explicit rules, not emergent political institutions.
"""
from collections import Counter
from dataclasses import dataclass
from .planning import PlanningWorld, PlanningConfig
from .society import JOBS

@dataclass
class SettlementConfig(PlanningConfig):
    enable_settlement_governance: bool = True
    enable_job_adaptation: bool = True
    enable_intersettlement_trade: bool = True
    settlement_min_residents: int = 3
    trade_range: int = 22
    trade_interval: int = 12
    job_interval: int = 15

class SettlementWorld(PlanningWorld):
    def __init__(self, config=None):
        super().__init__(config or SettlementConfig())
        self.settlement_registry = {}
        self.next_settlement_id = 1
        self.settlement_events = []
        self.settlement_stats = Counter()
        self.trade_routes = {}
        self.settlement_history = []
        self._update_settlements()
        self._record_settlements()

    def _settlement_event(self, kind, **details):
        self.settlement_stats[kind] += 1
        self.settlement_events.append({'tick': self.tick, 'kind': kind, **details})

    def _update_settlements(self):
        groups = {}
        for i in sorted(self.agents):
            x, y = self.homes.get(i, (self.agents[i].x, self.agents[i].y))
            groups.setdefault((x // 5, y // 5), []).append(i)
        for key, members in sorted(groups.items()):
            if len(members) < self.cfg.settlement_min_residents:
                continue
            if key not in self.settlement_registry:
                sid = self.next_settlement_id
                self.next_settlement_id += 1
                self.settlement_registry[key] = {'id': sid, 'founded': self.tick, 'peak': 0}
                self._settlement_event('settlement_founded', settlement=sid, cell=list(key))
            self.settlement_registry[key]['peak'] = max(self.settlement_registry[key]['peak'], len(members))
        self._groups_now = groups

    def persistent_settlements(self):
        result = []
        for key, record in sorted(self.settlement_registry.items(), key=lambda kv: kv[1]['id']):
            members = self._groups_now.get(key, [])
            hub = self._hub(key)
            nearby = [(j,s) for j,s in enumerate(self.structures) if abs(s.x-hub[0])+abs(s.y-hub[1]) <= self.cfg.village_radius]
            granaries = [j for j,s in nearby if s.kind == 'granary']
            grain = sum(self.stores.get(j,Counter())['grain'] for j in granaries)
            status = 'abandoned' if not members else ('village' if len(members)>=5 and granaries else 'camp')
            result.append({'id':record['id'],'founded':record['founded'],'x':hub[0],'y':hub[1],
                           'residents':len(members),'members':list(members),'peak':record['peak'],
                           'status':status,'buildings':len(nearby),'granaries':len(granaries),
                           'grain':grain,'jobs':dict(Counter(self.jobs.get(i,'forager') for i in members))})
        return result

    def _adapt_jobs(self):
        for key,members in sorted(self._groups_now.items()):
            if len(members)<self.cfg.settlement_min_residents:continue
            hub=self._hub(key)
            granary=any(s.kind=='granary' and abs(s.x-hub[0])+abs(s.y-hub[1])<=self.cfg.village_radius for s in self.structures)
            project=key in self.collective_projects
            counts=Counter(self.jobs.get(i,'forager') for i in members)
            # Food collection first; builders only when a project exists.
            desired={'forager':max(1,len(members)//3), 'builder':min(2,len(members)//4) if project else 0,
                     'courier':1 if granary and len(members)>=5 else 0}
            for job in ('forager','builder','courier'):
                while counts[job]<desired[job]:
                    candidates=[i for i in members if self.jobs.get(i,'forager')=='artisan' and self.agents[i].energy>5]
                    if not candidates:break
                    i=min(candidates);self.jobs[i]=job;counts[job]+=1;counts['artisan']-=1
                    self._settlement_event('job_changed',agent=i,job=job,settlement=self.settlement_registry[key]['id'])
            # Return excess builders to artisan work once construction ends.
            if not project:
                for i in members:
                    if self.jobs.get(i)=='builder':
                        self.jobs[i]='artisan';self._settlement_event('job_changed',agent=i,job='artisan',settlement=self.settlement_registry[key]['id'])

    def _trade_between(self):
        """One-for-one barter only between agents actually within exchange distance.
        No instant transfers between remote village inventories.
        """
        live=[(k,m) for k,m in sorted(self._groups_now.items()) if len(m)>=self.cfg.settlement_min_residents]
        for ix,(ka,ma) in enumerate(live):
            for kb,mb in live[ix+1:]:
                ha,hb=self._hub(ka),self._hub(kb)
                if abs(ha[0]-hb[0])+abs(ha[1]-hb[1])>self.cfg.trade_range:continue
                candidates=[]
                for i in ma:
                    for j in mb:
                        ai,aj=self.agents[i],self.agents[j]
                        if abs(ai.x-aj.x)+abs(ai.y-aj.y)<=self.cfg.exchange_radius:
                            candidates.append((i,j))
                for i,j in candidates:
                    inv_a,inv_b=self.inventory[i],self.inventory[j]
                    give=next((r for r in sorted(inv_a) if inv_a[r]>=3 and inv_b[r]<2),None)
                    take=next((r for r in sorted(inv_b) if inv_b[r]>=3 and inv_a[r]<2 and r!=give),None)
                    if give is None or take is None:continue
                    inv_a[give]-=1;inv_b[give]+=1;inv_b[take]-=1;inv_a[take]+=1
                    route=tuple(sorted((self.settlement_registry[ka]['id'],self.settlement_registry[kb]['id'])))
                    self.trade_routes[route]=self.trade_routes.get(route,0)+1
                    self._settlement_event('intersettlement_barter',route=list(route),agents=[i,j],give=give,take=take)
                    break

    def settlement_metrics(self):
        entries=self.persistent_settlements()
        return {'persistent_settlements':len(entries),'active_settlements':sum(e['residents']>=self.cfg.settlement_min_residents for e in entries),
                'abandoned_settlements':sum(e['status']=='abandoned' for e in entries),
                'settlement_villages':sum(e['status']=='village' for e in entries),
                'settlement_trades':self.settlement_stats['intersettlement_barter'],
                'job_changes':self.settlement_stats['job_changed']}

    def _record_settlements(self):
        row={'tick':self.tick,**self.settlement_metrics()}
        self.settlement_history.append(row)
        if self.history and self.history[-1]['tick']==self.tick:self.history[-1].update(row)

    def step(self):
        super().step()
        if self.cfg.enable_settlement_governance:
            self._update_settlements()
            if self.cfg.enable_job_adaptation and self.tick%self.cfg.job_interval==0:self._adapt_jobs()
            if self.cfg.enable_intersettlement_trade and self.tick%self.cfg.trade_interval==0:self._trade_between()
        self._record_settlements()
