import numpy as np

def calculate_theoretical_forward(spot: float, r_usd: float, r_inr: float, days: int) -> float:
    """
    Calculate the theoretical USDINR forward rate using Covered Interest Rate Parity (CIRP).
    
    Formula:
        F = S * (1 + r_inr * (days / 365)) / (1 + r_usd * (days / 365))
        
    Parameters:
        spot (float): USDINR spot rate (e.g., 83.50)
        r_usd (float): US interest rate (as a decimal, e.g., 0.042 for 4.2%)
        r_inr (float): Indian G-Sec/Repo interest rate (as a decimal, e.g., 0.07 for 7.0%)
        days (int): Days to maturity of the forward contract
        
    Returns:
        float: Theoretical forward rate
    """
    t = days / 365.0
    numerator = 1.0 + r_inr * t
    denominator = 1.0 + r_usd * t
    
    if denominator <= 0:
        raise ValueError("Denominator in CIRP calculation must be positive.")
        
    return spot * (numerator / denominator)

def calculate_forward_points(spot: float, forward_rate: float) -> float:
    """
    Calculate forward points (in paisa, which is 1/100 of a rupee).
    Often forward points are quoted in paisa (1 rupee = 100 paise) or in absolute terms.
    We return standard market points: (Forward - Spot) * 100
    """
    return (forward_rate - spot) * 100.0

def analyze_forward_mispricing(spot: float, r_usd: float, r_inr: float, days: int, market_forward: float) -> dict:
    """
    Compare theoretical forward rate with the market forward rate to detect mispricing.
    
    Returns a dictionary of metrics:
        - theoretical_forward
        - theoretical_points
        - market_points
        - mispricing_points (market - theoretical)
        - arbitrage_spread_bps (basis points)
        - annualised_yield_impact (bps yield difference)
    """
    theoretical_fwd = calculate_theoretical_forward(spot, r_usd, r_inr, days)
    theoretical_pts = calculate_forward_points(spot, theoretical_fwd)
    market_pts = calculate_forward_points(spot, market_forward)
    
    mispricing_pts = market_pts - theoretical_pts
    # Arbitrage spread in basis points: (Market Forward - Theoretical Forward) / Spot * 10,000
    arb_spread_bps = (market_forward - theoretical_fwd) / spot * 10000.0
    
    # Annualized arbitrage yield contribution
    t = days / 365.0
    annualised_arb_bps = arb_spread_bps / t if t > 0 else 0.0
    
    return {
        "theoretical_forward": round(theoretical_fwd, 4),
        "theoretical_points": round(theoretical_pts, 4),
        "market_forward": round(market_forward, 4),
        "market_points": round(market_pts, 4),
        "mispricing_points": round(mispricing_pts, 4),
        "arbitrage_spread_bps": round(arb_spread_bps, 2),
        "annualised_arbitrage_bps": round(annualised_arb_bps, 2),
        "is_arbitrage_viable": abs(arb_spread_bps) > 10.0  # Threshold of 10 bps after transaction costs
    }

def generate_forward_curves(spot: float, r_usd: float, r_inr: float, ndf_premium_factor: float = 0.002) -> dict:
    """
    Generate curves for different tenors (1M=30d, 3M=90d, 6M=180d, 12M=365d) representing:
    1. Theoretical CIRP Forward Curve
    2. Onshore Forward Curve (modeled with a slight market bias/liquidity premium)
    3. Offshore NDF Forward Curve (modeled with capital control wedge)
    
    Parameters:
        spot (float): Spot rate
        r_usd (float): US interest rate (10Y or average curve rate)
        r_inr (float): Indian interest rate
        ndf_premium_factor (float): Premium added to NDF curve (represents capital controls/sentiment)
    """
    tenors = {
        "1M": 30,
        "3M": 90,
        "6M": 180,
        "12M": 365
    }
    
    curve_data = []
    
    for label, days in tenors.items():
        theoretical_fwd = calculate_theoretical_forward(spot, r_usd, r_inr, days)
        
        # Onshore actual forward rate usually exhibits a small volatility/demand wedge (e.g. +5 to +15 bps)
        onshore_bias = 0.0005 * (days / 365.0) * spot
        onshore_fwd = theoretical_fwd + onshore_bias
        
        # Offshore NDF forward rate contains a larger capital control risk premium/liquidity wedge
        ndf_bias = ndf_premium_factor * (days / 365.0) * spot
        ndf_fwd = theoretical_fwd + ndf_bias
        
        curve_data.append({
            "tenor": label,
            "days": days,
            "theoretical": round(theoretical_fwd, 4),
            "theoretical_points": round(calculate_forward_points(spot, theoretical_fwd), 2),
            "onshore": round(onshore_fwd, 4),
            "onshore_points": round(calculate_forward_points(spot, onshore_fwd), 2),
            "ndf": round(ndf_fwd, 4),
            "ndf_points": round(calculate_forward_points(spot, ndf_fwd), 2),
            "ndf_onshore_spread_bps": round((ndf_fwd - onshore_fwd) / spot * 10000.0, 2)
        })
        
    return {"curves": curve_data}
