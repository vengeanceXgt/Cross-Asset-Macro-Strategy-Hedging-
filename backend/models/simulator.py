import numpy as np

def run_portfolio_simulation(
    spot: float,
    r_usd: float,
    r_inr: float,
    us_yield_0: float,
    inr_yield_0: float,
    days: int = 30,
    n_scenarios: int = 10000,
    fx_vol: float = 0.060,         # 6.0% FX implied vol
    us_yield_vol: float = 0.012,    # 1.2% annual volatility of US yield (in yield space, e.g. 120 bps)
    inr_yield_vol: float = 0.008,   # 0.8% annual volatility of India yield (80 bps)
    modified_duration: float = 6.8,  # G-Sec modified duration
    convexity: float = 55.0,         # G-Sec convexity
    strike_otm_pct: float = 0.02,    # Option strike percent OTM (e.g. 2% above spot)
    option_premium_pct: float = 0.01 # Option premium as a percentage of principal (e.g. 1.0%)
) -> dict:
    """
    Simulate joint paths of USDINR, US yields, and Indian G-Sec yields using a Monte Carlo
    simulation to compute portfolio Value-at-Risk (VaR) for three hedging strategies.
    
    Strategies:
      1. Unhedged Long Indian G-Sec
      2. Linear Hedged (Forward Contract at CIRP theoretical forward)
      3. Asymmetric Hedged (Long G-Sec + OTM USDINR Call Option)
      
    Principal: 100,000,000 USD
    """
    np.random.seed(42)  # For reproducible simulation results
    
    t = days / 365.0
    principal_usd = 100000000.0  # $100M
    principal_inr = principal_usd * spot
    
    # Correlation Matrix
    # 0: US Yield, 1: India Yield, 2: USDINR Spot Return
    corr_matrix = np.array([
        [ 1.00,  0.40,  0.30],  # US Yield changes are correlated with India Yields (+0.4) and USDINR spot (+0.3)
        [ 0.40,  1.00, -0.20],  # India Yields changes are negatively correlated with USDINR (-0.2)
        [ 0.30, -0.20,  1.00]   # USDINR spot returns
    ])
    
    # Cholesky decomposition for generating correlated random variables
    L = np.linalg.cholesky(corr_matrix)
    
    # Generate uncorrelated standard normals
    z_uncorrelated = np.random.normal(0, 1, size=(3, n_scenarios))
    
    # Correlate them
    z_correlated = np.dot(L, z_uncorrelated)
    
    # Extract correlated normal changes
    # Scale interest rate changes arithmetically: Volatility * sqrt(T)
    delta_y_us = z_correlated[0] * us_yield_vol * np.sqrt(t)
    delta_y_inr = z_correlated[1] * inr_yield_vol * np.sqrt(t)
    
    # Scale FX returns geometrically: (r_inr - r_usd - 0.5 * fx_vol^2) * t + fx_vol * sqrt(t) * Z
    drift_fx = (r_inr - r_usd - 0.5 * fx_vol**2) * t
    ret_fx = drift_fx + z_correlated[2] * fx_vol * np.sqrt(t)
    
    # Calculate simulated end-of-period values
    sim_y_inr = inr_yield_0 + delta_y_inr
    sim_spot = spot * np.exp(ret_fx)
    
    # Calculate bond price change in INR (G-Sec value)
    # Price change % = -ModDuration * dy + 0.5 * Convexity * dy^2
    # Plus accrued coupon over the period
    bond_return_inr = -modified_duration * delta_y_inr + 0.5 * convexity * (delta_y_inr ** 2)
    accrued_coupon_inr = inr_yield_0 * t
    
    # Sim end-of-period bond value in INR per 1 INR of principal
    sim_bond_val_inr = principal_inr * (1.0 + bond_return_inr + accrued_coupon_inr)
    
    # Options setup
    strike = spot * (1.0 + strike_otm_pct)
    opt_premium_usd = principal_usd * option_premium_pct
    # Premium grows at the US rate
    opt_premium_cost_usd_end = opt_premium_usd * np.exp(r_usd * t)
    
    # Forward setup (locked at theoretical forward)
    fwd_rate = spot * (1.0 + r_inr * t) / (1.0 + r_usd * t)
    
    # Calculate ending USD values for each scenario
    val_unhedged = sim_bond_val_inr / sim_spot
    val_linear = sim_bond_val_inr / fwd_rate
    
    # Asymmetric Hedge:
    # If Spot > Strike (INR depreciated), option is exercised to buy USD at Strike
    # Effective rate is min(S_t, Strike)
    effective_rate = np.minimum(sim_spot, strike)
    val_asymmetric = (sim_bond_val_inr / effective_rate) - opt_premium_cost_usd_end
    
    # Returns of the portfolio (relative to initial USD principal)
    ret_unhedged = (val_unhedged / principal_usd) - 1.0
    ret_linear = (val_linear / principal_usd) - 1.0
    ret_asymmetric = (val_asymmetric / principal_usd) - 1.0
    
    # Risk Metrics calculation function
    def get_metrics(returns):
        mean_ret = np.mean(returns)
        std_ret = np.std(returns)
        
        # Annualized mean and std
        ann_mean = mean_ret / t
        ann_std = std_ret / np.sqrt(t) if t > 0 else 0.0
        
        # Sharpe Ratio (assuming risk free rate in USD is r_usd)
        sharpe = (ann_mean - r_usd) / ann_std if ann_std > 0 else 0.0
        
        # 95% and 99% Value-at-Risk (represented as positive loss %)
        var_95 = -np.percentile(returns, 5)
        var_99 = -np.percentile(returns, 1)
        
        # Expected Shortfall (CVaR)
        cvar_95 = -np.mean(returns[returns <= np.percentile(returns, 5)])
        cvar_99 = -np.mean(returns[returns <= np.percentile(returns, 1)])
        
        # Max drawdown in simulation (worst loss)
        max_drawdown = -np.min(returns)
        
        return {
            "mean_return_pct": round(float(mean_ret * 100), 3),
            "ann_mean_return_pct": round(float(ann_mean * 100), 2),
            "ann_volatility_pct": round(float(ann_std * 100), 2),
            "sharpe_ratio": round(float(sharpe), 2),
            "var_95_pct": round(float(max(0.0, var_95 * 100)), 2),
            "var_99_pct": round(float(max(0.0, var_99 * 100)), 2),
            "cvar_95_pct": round(float(max(0.0, cvar_95 * 100)), 2),
            "cvar_99_pct": round(float(max(0.0, cvar_99 * 100)), 2),
            "max_drawdown_pct": round(float(max(0.0, max_drawdown * 100)), 2)
        }
        
    return {
        "unhedged": get_metrics(ret_unhedged),
        "linear": get_metrics(ret_linear),
        "asymmetric": get_metrics(ret_asymmetric),
        "simulation_parameters": {
            "days": days,
            "n_scenarios": n_scenarios,
            "strike": round(strike, 4),
            "forward_rate": round(fwd_rate, 4),
            "option_premium_usd": round(opt_premium_usd, 0)
        }
    }
