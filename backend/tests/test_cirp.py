import unittest
from backend.models.cirp import calculate_theoretical_forward, calculate_forward_points, analyze_forward_mispricing

class TestCIRP(unittest.TestCase):
    def test_theoretical_forward(self):
        # Base test: Spot=83.50, US=4%, INR=7%, 1 year
        spot = 83.50
        r_usd = 0.04
        r_inr = 0.07
        days = 365
        
        expected_fwd = spot * (1.0 + r_inr) / (1.0 + r_usd)
        calc_fwd = calculate_theoretical_forward(spot, r_usd, r_inr, days)
        self.assertAlmostEqual(expected_fwd, calc_fwd, places=6)
        
    def test_forward_points(self):
        spot = 83.0
        fwd = 84.5
        expected_points = 150.0  # (84.5 - 83.0) * 100
        self.assertEqual(calculate_forward_points(spot, fwd), expected_points)
        
    def test_mispricing(self):
        spot = 83.50
        r_usd = 0.04
        r_inr = 0.07
        days = 365
        # Theoretical forward is 83.50 * 1.07 / 1.04 = 85.90865
        # Let's say market is 86.50
        analysis = analyze_forward_mispricing(spot, r_usd, r_inr, days, 86.50)
        self.assertTrue(analysis["is_arbitrage_viable"])
        self.assertGreater(analysis["arbitrage_spread_bps"], 0)

if __name__ == "__main__":
    unittest.main()
