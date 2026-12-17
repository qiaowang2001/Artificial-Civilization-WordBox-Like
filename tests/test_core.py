import unittest
from civilization import Config,World

class SimulationTests(unittest.TestCase):
    def test_determinism(self):
        c=Config(width=12,height=12,initial_agents=12,seed=8,log_every=5)
        a=World(c);b=World(c)
        self.assertEqual(a.run(30),b.run(30))
    def test_world_bounds(self):
        w=World(Config(width=10,height=10,initial_agents=8))
        w.run(80)
        self.assertTrue(all(0<=a.x<10 and 0<=a.y<10 for a in w.agents.values()))
        self.assertTrue(all(0<=v<=5 for row in w.food for v in row))
    def test_ablations(self):
        w=World(Config(width=8,height=8,initial_agents=20,enable_communication=False,enable_cooperation=False))
        w.run(60)
        self.assertEqual(w.stats['signals'],0)
        self.assertEqual(w.stats['shares'],0)

if __name__=='__main__':unittest.main()
