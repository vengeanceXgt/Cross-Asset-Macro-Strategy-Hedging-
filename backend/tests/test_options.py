import unittest
from backend.models.options import calculate_garman_kohlhagen

class TestOptions(unittest.TestCase):
    def test_intrinsic_value_at_maturity(self):
        # Call at maturity (T=0)
        call_itm = calculate_garman_kohlhagen(spot=85.0, strike=83.0, r_usd=0.04, r_inr=0.07, volatility=0.06, time_to_maturity=0, option_type="call")
        self.assertEqual(call_itm["price"], 2.0)
        self.assertEqual(call_itm["delta"], 1.0)
        
        call_otm = calculate_garman_kohlhagen(spot=82.0, strike=83.0, r_usd=0.04, r_inr=0.07, volatility=0.06, time_to_maturity=0, option_type="call")
        self.assertEqual(call_otm["price"], 0.0)
        self.assertEqual(call_otm["delta"], 0.0)
        
        # Put at maturity (T=0)
        put_itm = calculate_garman_kohlhagen(spot=82.0, strike=83.0, r_usd=0.04, r_inr=0.07, volatility=0.06, time_to_maturity=0, option_type="put")
        self.assertEqual(put_itm["price"], 1.0)
        self.assertEqual(put_itm["delta"], -1.0)
        
    def test_greeks_signs(self):
        # Standard option price
        spot = 83.50
        strike = 84.00
        r_usd = 0.04
        r_inr = 0.07
        vol = 0.06
        t = 0.5
        
        call = calculate_garman_kohlhagen(spot, strike, r_usd, r_inr, vol, t, "call")
        put = calculate_garman_kohlhagen(spot, strike, r_usd, r_inr, vol, t, "put")
        
        # Prices must be positive
        self.assertGreater(call["price"], 0)
        self.assertGreater(put["price"], 0)
        
        # Delta sign
        self.assertGreater(call["delta"], 0)
        self.assertLess(put["delta"], 0)
        
        # Gamma and Vega are positive for standard vanilla options
        self.assertGreater(call["gamma"], 0)
        self.assertGreater(put["gamma"], 0)
        self.assertEqual(call["gamma"], put["gamma"])  # Gamma must be equal for call/put
        
        self.assertGreater(call["vega"], 0)
        self.assertGreater(put["vega"], 0)
        self.assertEqual(call["vega"], put["vega"])  # Vega must be equal for call/put
        
        # Theta is typically negative (time decay)
        self.assertLess(call["theta"], 0)
        self.assertLess(put["theta"], 0)

if __name__ == "__main__":
    unittest.main()
        
