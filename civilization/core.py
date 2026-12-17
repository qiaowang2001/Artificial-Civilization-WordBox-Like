import csv, json, math, random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ACTIONS = ('forage','move','rest','share','signal')
DIRECTIONS = ((1,0),(-1,0),(0,1),(0,-1))

@dataclass
class Config:
    width:int=64
    height:int=64
    initial_agents:int=50
    steps:int=1000
    seed:int=42
    food_regrowth:float=.018
    max_agents:int=180
    enable_communication:bool=True
    enable_culture:bool=True
    enable_cooperation:bool=True
    log_every:int=25
    enable_trust:bool=True
    enable_peer_teaching:bool=True

@dataclass
class Agent:
    id:int
    x:int
    y:int
    energy:float
    age:int=0
    generation:int=0
    parent:int=-1
    sociality:float=.5
    exploration:float=.15
    q:dict=field(default_factory=dict)
    lexicon:dict=field(default_factory=dict)  # symbol -> direction; learned from social feedback
    signal_preferences:dict=field(default_factory=dict) # direction -> preferred symbol
    experience:int=0
    last_signal:tuple|None=None
    trust:dict=field(default_factory=dict)
    learned_from:dict=field(default_factory=dict)

class World:
    def __init__(self, config:Config):
        self.cfg=config
        self.rng=random.Random(config.seed)
        self.tick=0
        self.next_id=0
        self.food=[[self.rng.uniform(0,3) for _ in range(config.width)] for _ in range(config.height)]
        self.agents={}
        self.stats=Counter()
        self.events=[]
        self.history=[]
        self.lineage_events=[]
        for _ in range(config.initial_agents):
            self.spawn(self.rng.randrange(config.width),self.rng.randrange(config.height))
        self.record()

    def spawn(self,x,y,parent=None):
        i=self.next_id; self.next_id+=1
        if parent:
            sociality=max(0,min(1,parent.sociality+self.rng.gauss(0,.06)))
            exploration=max(.02,min(.6,parent.exploration+self.rng.gauss(0,.03)))
            lexicon=dict(parent.lexicon) if self.cfg.enable_culture else {}
            preferences=dict(parent.signal_preferences) if self.cfg.enable_culture else {}
            generation=parent.generation+1
        else:
            sociality=self.rng.random()
            exploration=self.rng.uniform(.08,.25)
            lexicon={};preferences={};generation=0
        self.agents[i]=Agent(i,x,y,13.0 if parent else 18.0,generation=generation,
                             parent=parent.id if parent else -1,sociality=sociality,
                             exploration=exploration,lexicon=lexicon,signal_preferences=preferences)
        if parent is not None:
            for symbol, direction in lexicon.items():
                self.lineage_events.append({"tick":self.tick,"kind":"vertical","source":parent.id,"target":i,"symbol":int(symbol),"direction":int(direction)})
        self.stats['births']+=1
        return i

    def adjacent(self,a,b):
        return abs(a.x-b.x)+abs(a.y-b.y)<=2

    def nearby(self,a):
        return [b for b in self.agents.values() if b.id!=a.id and self.adjacent(a,b)]

    def best_direction(self,a):
        # Local sensory field, not global world knowledge
        values=[]
        for dx,dy in DIRECTIONS:
            nx=(a.x+dx)%self.cfg.width;ny=(a.y+dy)%self.cfg.height
            values.append(self.food[ny][nx])
        mx=max(values)
        return self.rng.choice([i for i,v in enumerate(values) if v==mx])

    def state(self,a,neighbors):
        return ('low' if a.energy<10 else 'high', bool(neighbors),
                'food' if self.food[a.y][a.x]>.8 else 'empty')

    def decide(self,a,neighbors):
        s=self.state(a,neighbors)
        if a.energy<6 and self.food[a.y][a.x]>.3:
            return s,'forage'
        if a.energy<4:
            return s,'rest'
        if self.rng.random()<a.exploration:
            return s,self.rng.choice(ACTIONS)
        # Q-learning with safe, local heuristic prior; no fixed global goal sequence
        bias={'forage':1.2 if s[2]=='food' else -.4,
              'move':.4 if s[2]=='empty' else 0,
              'rest':.3 if s[0]=='low' else -.2,
              'share':a.sociality*.5 if neighbors else -1,
              'signal':.2 if neighbors and self.cfg.enable_communication else -1}
        if not self.cfg.enable_cooperation: bias['share']=-100
        if not self.cfg.enable_communication: bias['signal']=-100
        return s,max(ACTIONS,key=lambda act:a.q.get((s,act),0)+bias[act]+self.rng.random()*.05)

    def act(self,a,action,neighbors):
        before=a.energy
        a.energy-=.17
        if action=='forage':
            amount=min(2.2,self.food[a.y][a.x]);self.food[a.y][a.x]-=amount
            a.energy+=amount*1.6
            if amount>.2:self.stats['forages']+=1
        elif action=='move':
            direction=self.best_direction(a) if self.rng.random()<.8 else self.rng.randrange(4)
            dx,dy=DIRECTIONS[direction]
            a.x=(a.x+dx)%self.cfg.width;a.y=(a.y+dy)%self.cfg.height
            a.energy-=.14
        elif action=='rest':
            a.energy+=.14
        elif action=='share' and self.cfg.enable_cooperation:
            candidates=[b for b in neighbors if b.energy<a.energy-2]
            if self.cfg.enable_trust:
                candidates.sort(key=lambda b:(-(a.trust.get(b.id,0.0)+b.trust.get(a.id,0.0)),b.energy,b.id))
            if candidates and a.energy>7:
                b=candidates[0] if self.cfg.enable_trust else min(candidates,key=lambda n:n.energy)
                a.energy-=2.0;b.energy+=1.8
                self.stats['shares']+=1
                self.events.append({'tick':self.tick,'kind':'share','actor':a.id,'target':b.id})
                if self.cfg.enable_trust:
                    b.trust[a.id]=min(1.,b.trust.get(a.id,0.)+.12)
                    a.trust[b.id]=min(1.,a.trust.get(b.id,0.)+.025)
                if self.cfg.enable_culture and self.rng.random()<.18:
                    # Observational social learning; imperfect transmission
                    b.sociality=min(1,.85*b.sociality+.15*a.sociality)
                    self.stats['social_learning']+=1
        elif action=='signal' and self.cfg.enable_communication and neighbors:
            direction=self.best_direction(a)
            # Sender chooses symbol; initial symbols random, subsequently reinforced by feedback
            symbol=a.signal_preferences.get(direction,self.rng.randrange(8))
            a.last_signal=(symbol,direction)
            self.stats['signals']+=1
            for b in neighbors:
                # Receiver sees signal, not sender's private direction. Local outcome provides feedback.
                guessed=b.lexicon.get(symbol,self.rng.randrange(4))
                if guessed==direction:
                    self.stats['signal_success']+=1
                    a.signal_preferences[direction]=symbol
                    old=b.lexicon.get(symbol)
                    b.lexicon[symbol]=direction
                    if old!=direction:
                        self.record_learning(a,b,symbol,direction,"feedback")
                    b.energy+=.12  # small cooperative benefit
                else:
                    # Feedback available when agents are nearby; convention learning is supervised here
                    if self.rng.random()<.22:
                        old=b.lexicon.get(symbol)
                        b.lexicon[symbol]=direction
                        if old!=direction:
                            self.record_learning(a,b,symbol,direction,"feedback")
                        a.signal_preferences[direction]=symbol
                self.stats['signal_receipts']+=1
                if self.cfg.enable_culture and self.cfg.enable_peer_teaching and self.rng.random()<.08 and a.lexicon:
                    sym, direction2=self.rng.choice(list(a.lexicon.items()))
                    if b.lexicon.get(sym)!=direction2:
                        b.lexicon[sym]=direction2
                        self.record_learning(a,b,sym,direction2,"peer")
        a.energy=min(a.energy,32)
        return a.energy-before

    def record_learning(self, source, target, symbol, direction, channel):
        event={"tick":self.tick,"kind":channel,"source":source.id,"target":target.id,"symbol":int(symbol),"direction":int(direction)}
        self.lineage_events.append(event)
        target.learned_from[int(symbol)]=source.id

    def step(self):
        self.tick+=1
        # Snapshot decision context: all decisions occur before actions
        order=list(self.agents);self.rng.shuffle(order)
        choices=[]
        for i in order:
            a=self.agents[i]
            neighbors=self.nearby(a)
            s,action=self.decide(a,neighbors)
            choices.append((i,s,action,[b.id for b in neighbors]))
        for i,s,action,neighbor_ids in choices:
            if i not in self.agents:continue
            a=self.agents[i]
            neighbors=[self.agents[j] for j in neighbor_ids if j in self.agents]
            reward=self.act(a,action,neighbors)
            # Immediate reward is energy delta, with exploration and cooperative bonuses
            if action=='share' and self.cfg.enable_cooperation and reward<-1:reward+=1.8*a.sociality
            old=a.q.get((s,action),0)
            next_s=self.state(a,self.nearby(a))
            future=max(a.q.get((next_s,act),0) for act in ACTIONS)
            a.q[(s,action)]=old+.12*(reward+.9*future-old)
            a.experience+=1
        for row in self.food:
            for x,v in enumerate(row):
                row[x]=min(5,v+self.cfg.food_regrowth*(1-v/5))
        for i in list(self.agents):
            a=self.agents[i];a.age+=1
            if a.energy<=0 or a.age>self.rng.randint(350,600):
                del self.agents[i];self.stats['deaths']+=1
                continue
            if a.age>45 and a.energy>24 and len(self.agents)<self.cfg.max_agents and self.rng.random()<.016:
                a.energy-=9
                self.spawn((a.x+self.rng.choice([-1,0,1]))%self.cfg.width,
                           (a.y+self.rng.choice([-1,0,1]))%self.cfg.height,parent=a)
        if self.tick%self.cfg.log_every==0:self.record()

    def record(self):
        agents=list(self.agents.values())
        n=len(agents)
        record={'tick':self.tick,'population':n,'mean_energy':round(sum(a.energy for a in agents)/n,3) if n else 0,
                'mean_sociality':round(sum(a.sociality for a in agents)/n,3) if n else 0,
                'max_generation':max((a.generation for a in agents),default=0),
                'shares':self.stats['shares'],'signals':self.stats['signals'],
                'signal_receipts':self.stats['signal_receipts'],
                'signal_success':self.stats['signal_success'],
                'signal_accuracy':round(self.stats['signal_success']/max(1,self.stats['signal_receipts']),3),
                'social_learning':self.stats['social_learning'],
                'mean_trust':round(sum(v for a in agents for v in a.trust.values())/max(1,sum(len(a.trust) for a in agents)),3),
                'peer_transmissions':sum(e['kind']=='peer' for e in self.lineage_events),
                'births':self.stats['births'],'deaths':self.stats['deaths'],
                'distinct_conventions':len({(s,d) for a in agents for s,d in a.lexicon.items()})}
        self.history.append(record)
        return record

    def run(self,steps=None):
        for _ in range(steps if steps is not None else self.cfg.steps):
            if not self.agents:break
            self.step()
        if self.history[-1]['tick']!=self.tick:self.record()
        return self.history

    def save(self,out):
        out=Path(out);out.mkdir(parents=True,exist_ok=True)
        with (out/'metrics.csv').open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=self.history[0].keys());writer.writeheader();writer.writerows(self.history)
        with (out/'events.jsonl').open('w',encoding='utf-8') as f:
            for e in self.events:f.write(json.dumps(e)+'\n')
        (out/'cultural_transmissions.json').write_text(json.dumps(self.lineage_events,indent=2),encoding='utf-8')
        (out/'config.json').write_text(json.dumps(vars(self.cfg),indent=2),encoding='utf-8')
        (out/'final_agents.json').write_text(json.dumps([
            {'id':a.id,'x':a.x,'y':a.y,'energy':a.energy,'age':a.age,
             'generation':a.generation,'parent':a.parent,'sociality':a.sociality,
             'lexicon':a.lexicon,'signal_preferences':a.signal_preferences}
            for a in self.agents.values()],indent=2),encoding='utf-8')
        return out
