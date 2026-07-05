def simulate_policy_pivot(
    fed_pivot_bps: float,       # e.g., +100 bps
    rbi_pivot_bps: float,       # e.g., -50 bps
    spot_0: float,              # Initial spot (e.g. 83.50)
    us_yield_0: float,          # Initial US yield (e.g. 0.042)
    inr_yield_0: float,          # Initial India yield (e.g. 0.070)
    vol_0: float,                # Initial FX Vol (e.g. 0.060)
    modified_duration: float = 6.8,
    convexity: float = 55.0,
    strike_otm_pct: float = 0.02,
    option_premium_pct: float = 0.01,
    horizon_days: int = 30
) -> dict:
    """
    Simulate the macro transmission of a central bank policy pivot (Fed and RBI) on:
    - US & India 10Y Yields
    - USDINR Spot Rate
    - USDINR Implied Volatility
    
    Then computes the immediate (instantaneous) impact on the NAV of three portfolio tranches:
      1. Unhedged Long G-Sec
      2. Linear Hedged (Forward)
      3. Asymmetric Hedged (Option)
      
    Principal: 100,000,000 USD
    """
    # Convert bps to decimal yields
    fed_change = fed_pivot_bps / 10000.0
    rbi_change = rbi_pivot_bps / 10000.0
    
    # 1. Yield Transmission
    # US yields respond strongly to Fed pivots
    delta_us_yield = 0.85 * fed_change
    
    # India yields respond to RBI pivots, but also have global linkages to US yields
    delta_inr_yield = 0.70 * rbi_change + 0.15 * delta_us_yield
    
    us_yield_new = max(0.001, us_yield_0 + delta_us_yield)
    inr_yield_new = max(0.001, inr_yield_0 + delta_inr_yield)
    
    # Yield spread (INR - US)
    spread_0 = inr_yield_0 - us_yield_0
    spread_new = inr_yield_new - us_yield_new
    delta_spread = spread_new - spread_0
    
    # 2. FX Transmission
    # A narrowing spread (delta_spread < 0) weakens the rupee (USDINR spot rises)
    # A widening spread (delta_spread > 0) strengthens the rupee (USDINR spot falls)
    # Fed hikes also directly strengthen USD globally
    fx_depreciation_pct = -1.25 * delta_spread + 0.40 * delta_us_yield
    spot_new = spot_0 * (1.0 + fx_depreciation_pct)
    
    # Volatility Transmission
    # Instability (rising US yields or narrowing spread) drives higher FX implied vol
    vol_increase = 0.50 * abs(delta_us_yield) + 0.75 * max(0.0, -delta_spread)
    vol_new = max(0.02, vol_0 + vol_increase)
    
    # 3. Portfolio NAV Impact (Instantaneous)
    # Principal amounts
    p_usd = 100000000.0
    p_inr = p_usd * spot_0
    
    # Bond price impact in INR
    bond_ret_inr = -modified_duration * delta_inr_yield + 0.5 * convexity * (delta_inr_yield ** 2)
    # For an instantaneous shock, we do not add coupon accrual, as it happens immediately.
    bond_val_inr_new = p_inr * (1.0 + bond_ret_inr)
    
    # Option parameters
    strike = spot_0 * (1.0 + strike_otm_pct)
    opt_premium_usd = p_usd * option_premium_pct
    
    # A. Unhedged NAV
    # The new USD value is the new bond value in INR divided by the new spot rate.
    nav_unhedged_new = bond_val_inr_new / spot_new
    nav_unhedged_pnl = nav_unhedged_new - p_usd
    nav_unhedged_pnl_pct = (nav_unhedged_pnl / p_usd) * 100.0
    
    # B. Linear Hedged NAV
    # Under a linear hedge, the currency is locked in using a forward contract.
    # For an instantaneous shock, we look at the forward contract value.
    # The forward contract locked rate is:
    fwd_locked_rate = spot_0 * (1.0 + inr_yield_0 * (horizon_days/365.0)) / (1.0 + us_yield_0 * (horizon_days/365.0))
    # Since we sell INR/buy USD at fwd_locked_rate, the ending USD conversion is fixed.
    # But wait, what if the shock happens immediately? The forward contract itself has a market value!
    # A forward contract market value fluctuates with spot and interest rates.
    # Forward Contract Value = Bond_INR_new / F_market_new (discounted)
    # The new market forward rate would be:
    fwd_market_new = spot_new * (1.0 + inr_yield_new * (horizon_days/365.0)) / (1.0 + us_yield_new * (horizon_days/365.0))
    
    # The gain/loss on the forward contract (Short USDINR forward, i.e., sell USD, buy INR?
    # Wait, the investor is LONG INR assets. So they need to SELL INR forwards / BUY USD forwards.
    # This means they have the agreement to buy USD and sell INR.
    # Gain on forward contract = Principal_INR * (1/fwd_locked_rate - 1/fwd_market_new) (in USD terms)
    # So:
    fwd_pnl_usd = bond_val_inr_new * (1.0 / fwd_locked_rate - 1.0 / fwd_market_new)
    # Total portfolio value = Bond converted at spot + Forward PnL
    # Which simplifies to converting the bond at the locked rate!
    nav_linear_new = bond_val_inr_new / fwd_locked_rate
    nav_linear_pnl = nav_linear_new - p_usd
    nav_linear_pnl_pct = (nav_linear_pnl / p_usd) * 100.0
    
    # C. Asymmetric Hedged NAV (Option)
    # The investor has a long G-Sec bond + long USDINR Call option.
    # Option value is calculated using Garman-Kohlhagen under the new parameters
    from backend.models.options import calculate_garman_kohlhagen
    t_years = horizon_days / 365.0
    
    # Initial option price at t=0 (using old parameters)
    opt_val_0 = calculate_garman_kohlhagen(spot_0, strike, us_yield_0, inr_yield_0, vol_0, t_years, "call")["price"]
    
    # New option price at t=0+ (using new parameters)
    opt_val_new_result = calculate_garman_kohlhagen(spot_new, strike, us_yield_new, inr_yield_new, vol_new, t_years, "call")
    opt_val_new = opt_val_new_result["price"]
    
    # Option PnL = (New Option Price - Old Option Price) * Principal
    # Note: Option price is in INR per USD, so Option PnL in USD = Principal_USD * (Opt_Val_New - Opt_Val_0) / Spot_New
    opt_pnl_usd = p_usd * (opt_val_new - opt_val_0) / spot_new
    
    # Total Asymmetric portfolio value = Bond converted at spot + Option PnL - Initial Premium
    nav_asymmetric_new = (bond_val_inr_new / spot_new) + opt_pnl_usd
    nav_asymmetric_pnl = nav_asymmetric_new - p_usd
    nav_asymmetric_pnl_pct = (nav_asymmetric_pnl / p_usd) * 100.0
    
    return {
        "macro_outcomes": {
            "us_yield_new_pct": round(us_yield_new * 100.0, 3),
            "inr_yield_new_pct": round(inr_yield_new * 100.0, 3),
            "yield_spread_new_pct": round(spread_new * 100.0, 3),
            "spot_new": round(spot_new, 4),
            "vol_new_pct": round(vol_new * 100.0, 2),
            "fx_change_pct": round(fx_depreciation_pct * 100.0, 2),
            "bond_price_change_inr_pct": round(bond_ret_inr * 100.0, 2)
        },
        "portfolio_impacts": {
            "unhedged": {
                "new_nav_usd": round(nav_unhedged_new, 0),
                "pnl_usd": round(nav_unhedged_pnl, 0),
                "pnl_pct": round(nav_unhedged_pnl_pct, 2)
            },
            "linear": {
                "new_nav_usd": round(nav_linear_new, 0),
                "pnl_usd": round(nav_linear_pnl, 0),
                "pnl_pct": round(nav_linear_pnl_pct, 2)
            },
            "asymmetric": {
                "new_nav_usd": round(nav_asymmetric_new, 0),
                "pnl_usd": round(nav_asymmetric_pnl, 0),
                "pnl_pct": round(nav_asymmetric_pnl_pct, 2),
                "option_greeks": opt_val_new_result
            }
        }
    }
