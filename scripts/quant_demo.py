#!/usr/bin/env python3
"""
Cross-Asset Macro Relative Value & FX Hedging Strategy
------------------------------------------------------
A standalone demonstration of the quantitative models used in this framework.
This script can be executed directly to showcase pricing and simulation models:
  1. Covered Interest Rate Parity (CIRP) Forward Points
  2. Garman-Kohlhagen Currency Options Pricing & Greeks
  3. Portfolio Value-at-Risk (VaR) Monte Carlo Simulator
"""

import sys
import os

# Append project root to path to allow importing models if running in project dir
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from backend.models.cirp import analyze_forward_mispricing
    from backend.models.options import calculate_garman_kohlhagen
    from backend.models.simulator import run_portfolio_simulation
except ImportError:
    # Inline fallback implementations if run completely standalone
    import numpy as np
    from scipy.stats import norm

    # Fallback CIRP
    def analyze_forward_mispricing(spot, r_usd, r_inr, days, market_forward):
        t = days / 365.0
        theoretical_fwd = spot * (1.0 + r_inr * t) / (1.0 + r_usd * t)
        theoretical_points = (theoretical_fwd - spot) * 100.0
        market_points = (market_forward - spot) * 100.0
        mispricing_points = market_points - theoretical_points
        arb_spread_bps = (market_forward - theoretical_fwd) / spot * 10000.0
        return {
            "theoretical_forward": theoretical_fwd,
            "theoretical_points": theoretical_points,
            "market_forward": market_forward,
            "market_points": market_points,
            "mispricing_points": mispricing_points,
            "arbitrage_spread_bps": arb_spread_bps,
            "is_arbitrage_viable": abs(arb_spread_bps) > 10.0
        }

    # Fallback Options
    def calculate_garman_kohlhagen(spot, strike, r_usd, r_inr, volatility, time_to_maturity, option_type="call"):
        r_f, r_d, S, K, sigma, T = r_usd, r_inr, spot, strike, volatility, time_to_maturity
        d1 = (np.log(S / K) + (r_d - r_f + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
        d2 = d1 - sigma * np.sqrt(T)
        if option_type.lower() == "call":
            price = S * np.exp(-r_f * T) * norm.cdf(d1) - K * np.exp(-r_d * T) * norm.cdf(d2)
            delta = np.exp(-r_f * T) * norm.cdf(d1)
        else:
            price = K * np.exp(-r_d * T) * norm.cdf(-d2) - S * np.exp(-r_f * T) * norm.cdf(-d1)
            delta = -np.exp(-r_f * T) * norm.cdf(-d1)
        gamma = (np.exp(-r_f * T) * norm.pdf(d1)) / (S * sigma * np.sqrt(T))
        vega = S * np.exp(-r_f * T) * np.sqrt(T) * norm.pdf(d1) / 100.0
        theta = (-(S * np.exp(-r_f * T) * norm.pdf(d1) * sigma) / (2.0 * np.sqrt(T)) + 
                 r_f * S * np.exp(-r_f * T) * norm.cdf(d1) - r_d * K * np.exp(-r_d * T) * norm.cdf(d2)) / 365.0
        return {"price": price, "delta": delta, "gamma": gamma, "vega": vega, "theta": theta}

    # Fallback Simulator
    def run_portfolio_simulation(spot, r_usd, r_inr, us_yield_0, inr_yield_0, days=30, **kwargs):
        # A simplified simulation for standalone run
        np.random.seed(42)
        n = 5000
        t = days / 365.0
        # Correlation matrix decomposition
        corr = np.array([[1.0, 0.4, 0.3], [0.4, 1.0, -0.2], [0.3, -0.2, 1.0]])
        L = np.linalg.cholesky(corr)
        z = np.dot(L, np.random.normal(0, 1, size=(3, n)))
        
        # 1. Yield and FX changes
        dy_inr = z[1] * 0.008 * np.sqrt(t)
        ret_fx = (r_inr - r_usd - 0.5 * 0.06**2) * t + z[2] * 0.06 * np.sqrt(t)
        
        sim_spot = spot * np.exp(ret_fx)
        bond_val_inr = 100.0 * (1.0 - 6.8 * dy_inr + 0.5 * 55.0 * (dy_inr**2) + inr_yield_0 * t)
        
        # 2. Strategies
        fwd_rate = spot * (1.0 + r_inr * t) / (1.0 + r_usd * t)
        strike = spot * 1.02
        opt_premium = 0.01 * 100.0
        
        val_unhedged = bond_val_inr / (sim_spot / spot)
        val_linear = bond_val_inr / (fwd_rate / spot)
        val_asymmetric = (bond_val_inr / (np.minimum(sim_spot, strike) / spot)) - opt_premium
        
        ret_unh = (val_unhedged / 100.0) - 1.0
        ret_lin = (val_linear / 100.0) - 1.0
        ret_asym = (val_asymmetric / 100.0) - 1.0
        
        return {
            "unhedged": {"ann_mean_return_pct": np.mean(ret_unh)/t*100, "var_95_pct": -np.percentile(ret_unh, 5)*100, "max_drawdown_pct": -np.min(ret_unh)*100},
            "linear": {"ann_mean_return_pct": np.mean(ret_lin)/t*100, "var_95_pct": -np.percentile(ret_lin, 5)*100, "max_drawdown_pct": -np.min(ret_lin)*100},
            "asymmetric": {"ann_mean_return_pct": np.mean(ret_asym)/t*100, "var_95_pct": -np.percentile(ret_asym, 5)*100, "max_drawdown_pct": -np.min(ret_asym)*100},
            "simulation_parameters": {"strike": strike, "forward_rate": fwd_rate}
        }

def print_header(title):
    print("\n" + "="*70)
    print(f" {title.upper()}")
    print("="*70)

def main():
    print_header("USDINR Cross-Asset Quant Strategy Console Demo")
    print("Default Macro Parameters:")
    print("  USDINR Spot Rate (S0): 83.50")
    print("  US 10Y Treasury Yield: 4.20%")
    print("  India 10Y G-Sec Yield: 7.00%")
    print("  USDINR Implied Vol   : 6.00%")
    
    # 1. CIRP Forward Points Analysis
    print_header("1. Covered Interest Rate Parity (CIRP) Forward Points")
    market_fwd = 85.45
    days = 365
    cirp = analyze_forward_mispricing(
        spot=83.50, r_usd=0.042, r_inr=0.07, days=days, market_forward=market_fwd
    )
    print(f"  Theoretical Forward Rate (Parity):  {cirp['theoretical_forward']:.4f}")
    print(f"  Theoretical Forward Points:         {cirp['theoretical_points']:.2f} paise")
    print(f"  Actual 12M Market Forward Rate:     {cirp['market_forward']:.4f}")
    print(f"  Actual Market Forward Points:       {cirp['market_points']:.2f} paise")
    print(f"  Mispricing Gap (Market - Parity):   {cirp['mispricing_points']:.2f} paise")
    print(f"  Arbitrage Spread (bps):             {cirp['arbitrage_spread_bps']:.2f} bps")
    print(f"  Arbitrage Strategy Viable:          {cirp['is_arbitrage_viable']}")

    # 2. Garman-Kohlhagen Option Pricing & Greeks
    print_header("2. Garman-Kohlhagen FX Options Pricing & Greeks")
    strike = 85.17  # ~2% OTM
    t_years = 180 / 365.0
    opt = calculate_garman_kohlhagen(
        spot=83.50, strike=strike, r_usd=0.042, r_inr=0.070, volatility=0.06, time_to_maturity=t_years, option_type="call"
    )
    print(f"  Call Option Strike:                 {strike:.2f} INR (~2.0% OTM)")
    print(f"  Option Expiry:                      180 Days")
    print(f"  Theoretical Call Premium:           {opt['price']:.4f} INR")
    print(f"  Delta (dPrice_dSpot):               {opt['delta']:.4f}")
    print(f"  Gamma (dDelta_dSpot):               {opt['gamma']:.4f}")
    print(f"  Vega (dPrice_dVol 1%):              {opt['vega']:.4f}")
    print(f"  Theta (Time Decay per day):         {opt['theta']:.5f} INR")

    # 3. Portfolio Monte Carlo Risk Simulator
    print_header("3. Portfolio Monte Carlo Risk Simulation (100M Notional)")
    print("  Simulating a 30-Day Holding Horizon (10,000 Paths)...")
    sim = run_portfolio_simulation(
        spot=83.50, r_usd=0.042, r_inr=0.070, us_yield_0=0.042, inr_yield_0=0.070, days=30
    )
    
    print("\n  Portfolio Strategy Comparison Results:")
    print("  " + "-"*75)
    print(f"  {'Strategy':<30} | {'Expected Return (Ann.)':<22} | {'95% VaR (Loss)':<15}")
    print("  " + "-"*75)
    print(f"  {'Tranche A: Unhedged G-Sec':<30} | {sim['unhedged']['ann_mean_return_pct']:>20.2f}% | {sim['unhedged']['var_95_pct']:>13.2f}%")
    print(f"  {'Tranche B: Linear Hedged (Fwd)':<30} | {sim['linear']['ann_mean_return_pct']:>20.2f}% | {sim['linear']['var_95_pct']:>13.2f}%")
    print(f"  {'Tranche C: Asymmetric Option Hedge':<30} | {sim['asymmetric']['ann_mean_return_pct']:>20.2f}% | {sim['asymmetric']['var_95_pct']:>13.2f}%")
    print("  " + "-"*75)
    
    print("\n  Risk Assessment Notes:")
    print("  - Tranche B (Linear) eliminates FX risk entirely. Return represents pure locked-in yield differential.")
    print("  - Tranche C (Asymmetric) cuts tail risk (drawdown capped at option premium + strike boundary),")
    print("    while preserving appreciation upside if the Indian Rupee strengthens.")
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
