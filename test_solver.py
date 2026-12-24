import random
import unittest
from solver import Rules, analyze, match_value, outcomes, score_roll

class SolverTests(unittest.TestCase):
    def test_scoring(self):
        for f in range(1,7):
            base=100 if f==1 else f*10
            for n,mul in ((3,1),(4,2),(5,10)):
                self.assertEqual(score_roll([f]*n),(base*mul,[f]*n,5))
        self.assertEqual(score_roll([1,2,3,4,5]),(125,[1,2,3,4,5],5))
        self.assertEqual(score_roll([2,3,4,5,6]),(250,[2,3,4,5,6],5))
        self.assertEqual(score_roll([1,3,3,3,5]),(45,[1,3,3,3,5],5))
        self.assertEqual(score_roll([1,5,2]),(15,[1,5],1))
        self.assertEqual(score_roll([2,2,3,4,6])[0],0)
    def test_probabilities(self):
        for n,bust in enumerate([2/3,4/9,5/18,17/108,25/324],1):
            o=outcomes(n)
            self.assertAlmostEqual(sum(p for _,_,p in o),1)
            self.assertAlmostEqual(sum(p for s,_,p in o if s==0),bust)
    def test_constraints(self):
        self.assertIsNone(analyze(0,100,45,2)["bank"])
        self.assertIsNone(analyze(200,100,95,2)["bank"])
        self.assertIsNotNone(analyze(200,100,100,2)["bank"])
        self.assertIsNone(analyze(400,200,100,5)["bank"])
        self.assertEqual(analyze(950,200,50,2)["bank"],1)
        self.assertEqual(analyze(950,200,55,2,Rules(exact=True))["action"],"BUST")
        self.assertIsNotNone(analyze(0,100,5,2,Rules("basic"))["bank"])
    def test_bellman(self):
        rng=random.Random(44)
        for mode in ("core","basic"):
            cases=[(0,0),(995,995),(0,995),(995,0),(200,300),(450,780)]
            cases += [(rng.randrange(200)*5,rng.randrange(200)*5) for _ in range(25)]
            for a,b in cases:
                self.assertAlmostEqual(analyze(a,b,0,5,Rules(mode))["value"],match_value(a,b,mode),places=6)
    def test_penalty_variant(self):
        base=analyze(500,530,50,1,Rules())
        extra=analyze(500,530,50,1,Rules(overtake=True))
        self.assertGreater(extra["bank"],base["bank"])
        reset=analyze(500,530,55,1,Rules(reset555=True))
        self.assertLess(reset["bank"],base["bank"])
        self.assertFalse(reset["exact_model"])

if __name__=="__main__":unittest.main()
