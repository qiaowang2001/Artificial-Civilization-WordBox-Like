from civilization.adaptive_research import AdaptiveWorld,AdaptiveConfig

def test_low_energy_research_blocked():
 w=AdaptiveWorld(AdaptiveConfig(initial_agents=3,minimum_research_energy=999))
 i=next(iter(w.agents));w._need_research(i)
 assert w.adaptive_counts['energy_reserve']==1
 assert w.need_metrics()['need_experiments']==0

def test_budget_blocks_repeated_research():
 w=AdaptiveWorld(AdaptiveConfig(initial_agents=3,research_window=20,maximum_research_share=.05,minimum_research_energy=0))
 i=next(iter(w.agents));w.research_ledger[i]=[w.tick]
 assert w._research_permission(i)==(False,'action_budget')

def test_ablation_allows_low_energy():
 w=AdaptiveWorld(AdaptiveConfig(initial_agents=3,enable_adaptive_budget=False))
 i=next(iter(w.agents));w.agents[i].energy=0
 assert w._research_permission(i)[0]

def test_provenance_graph_has_live_agents():
 w=AdaptiveWorld(AdaptiveConfig(initial_agents=3))
 g=w.knowledge_network()
 assert len(g['nodes'])==len(w.agents)
 assert all('source' in edge for edge in g['knowledge_edges'])
