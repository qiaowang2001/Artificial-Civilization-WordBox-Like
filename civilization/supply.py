"""v1.8: inventory-aware freight, public reserves and pollution exposure.
Simplified agent-based simulation, not an industrial engineering model.
"""
from collections import Counter
from dataclasses import dataclass
from .energy import EnergyWorld, EnergyConfig

@dataclass
class SupplyConfig(EnergyConfig):
    target_coal: int = 5
    target_ore: int = 6
    target_wood: int = 8
    target_grain: int = 8
    reserve_margin: int = 3
    shipment_size: int = 3
    pollution_exposure_threshold: float = 2.0
    pollution_energy_cost: float = 0.15
    enable_supply_chain: bool = True
    enable_pollution_health: bool = True

class SupplyWorld(EnergyWorld):
    def __init__(self, config=None):
        super().__init__(config or SupplyConfig())
        self.supply_stats = Counter()
        self.supply_events = []

    def _supply_event(self, kind, **details):
        self.supply_stats[kind] += 1
        self.supply_events.append({'tick':self.tick,'kind':kind,**details})

    def settlement_stock(self, sid, resource):
        s = next((s for s in self.persistent_settlements() if s['id']==sid), None)
        return sum(self.inventory[i][resource] for i in s['members']) if s else 0

    def _incoming(self, sid, resource):
        return sum(c['quantity'] for c in self.caravans if c['destination']==sid and c['resource']==resource)

    def _targets(self, s):
        infra=self.infrastructure[s['id']]
        targets={'grain':self.cfg.target_grain,'wood':self.cfg.target_wood}
        if infra['power_plant'] or infra['steel_mill']:
            targets['coal']=self.cfg.target_coal
        if infra['steel_mill']:
            targets['ore']=self.cfg.target_ore
        return targets

    def _automatic_caravans(self):
        if not self.cfg.enable_supply_chain:
            return super()._automatic_caravans()
        settlements=sorted((s for s in self.persistent_settlements() if s['members']),key=lambda s:s['id'])
        # Prioritize explicit shortages; exclude goods already in transit to prevent overshipping.
        for dest in settlements:
            dsid=dest['id']
            for resource,target in self._targets(dest).items():
                missing=target-self.settlement_stock(dsid,resource)-self._incoming(dsid,resource)
                if missing<=0:continue
                donors=[]
                for origin in settlements:
                    sid=origin['id']
                    if sid==dsid or 'roads' not in self.technology.get(sid,set()):continue
                    donor_stock=self.settlement_stock(sid,resource)
                    reserve=self._targets(origin).get(resource,0)+self.cfg.reserve_margin
                    surplus=donor_stock-reserve
                    if surplus<=0:continue
                    dist=abs(origin['x']-dest['x'])+abs(origin['y']-dest['y'])
                    donors.append((dist,sid,surplus))
                for _,sid,surplus in sorted(donors):
                    amount=min(self.cfg.shipment_size,missing,surplus)
                    # Existing caravan API requires one member to own entire dispatched quantity.
                    origin=next(s for s in settlements if s['id']==sid)
                    max_individual=max(self.inventory[i][resource] for i in origin['members'])
                    amount=min(amount,max_individual)
                    if amount>0 and self.dispatch_caravan(sid,dsid,resource,amount):
                        self._supply_event('shipment_requested',origin=sid,destination=dsid,
                                           resource=resource,quantity=amount)
                        return

    def _pollution_health_step(self):
        if not self.cfg.enable_pollution_health:return
        for agent in self.agents.values():
            exposure=self.pollution[agent.y][agent.x]
            if exposure>self.cfg.pollution_exposure_threshold:
                loss=self.cfg.pollution_energy_cost*(exposure-self.cfg.pollution_exposure_threshold)
                agent.energy=max(0.0,agent.energy-loss)
                self._supply_event('pollution_exposure',agent=agent.id,loss=round(loss,4))

    def supply_metrics(self):
        settlements=[s for s in self.persistent_settlements() if s['members']]
        shortage=0
        for s in settlements:
            shortage+=sum(max(0,target-self.settlement_stock(s['id'],resource)-self._incoming(s['id'],resource))
                          for resource,target in self._targets(s).items())
        return {'supply_requests':self.supply_stats['shipment_requested'],
                'supply_shortage_units':shortage,
                'pollution_exposure_events':self.supply_stats['pollution_exposure'],
                'active_freight':len(self.caravans),
                'stored_coal':sum(self.settlement_stock(s['id'],'coal') for s in settlements),
                'stored_steel':sum(self.settlement_stock(s['id'],'steel') for s in settlements)}

    def step(self):
        super().step()
        self._pollution_health_step()
