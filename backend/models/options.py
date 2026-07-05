import numpy as np
from scipy.stats import norm

def calculate_garman_kohlhagen(
    spot: float, 
    strike: float, 
    r_usd: float, 
    r_inr: float, 
    volatility: float, 
    time_to_maturity: float, 
    option_type: str = "call"
) -> dict:
    """
    Calculate the price and Greeks of a USDINR option using the Garman-Kohlhagen model.
    Since USD is the base currency and INR is the quote currency:
    - spot, strike, and premium are in INR per USD.
    - r_usd is the foreign interest rate (r_f)
    - r_inr is the domestic interest rate (r_d)
    
    Parameters:
        spot (float): Spot USDINR rate (e.g. 83.50)
        strike (float): Strike rate (e.g. 85.00)
        r_usd (float): Foreign risk-free interest rate (e.g. 0.042 for 4.2%)
        r_inr (float): Domestic risk-free interest rate (e.g. 0.070 for 7.0%)
        volatility (float): Implied volatility (e.g. 0.06 for 6.0%)
        time_to_maturity (float): Time to maturity in years (e.g. 0.5 for 6 months)
        option_type (str): "call" or "put"
        
    Returns:
        dict: Option price (premium) and Greeks (Delta, Gamma, Vega, Theta)
    """
    option_type = option_type.lower()
    if option_type not in ["call", "put"]:
        raise ValueError("option_type must be either 'call' or 'put'")
        
    # Handle edge case: very close to maturity or zero maturity
    if time_to_maturity <= 1e-6:
        price = max(0.0, spot - strike) if option_type == "call" else max(0.0, strike - spot)
        delta = 1.0 if option_type == "call" and spot > strike else (
            -1.0 if option_type == "put" and spot < strike else 0.0
        )
        if spot == strike:
            delta = 0.5 if option_type == "call" else -0.5
        return {
            "price": round(price, 4),
            "delta": round(delta, 4),
            "gamma": 0.0,
            "vega": 0.0,
            "theta": 0.0
        }
        
    # Handle zero volatility edge case
    if volatility <= 1e-6:
        discounted_spot = spot * np.exp(-r_usd * time_to_maturity)
        discounted_strike = strike * np.exp(-r_inr * time_to_maturity)
        price = max(0.0, discounted_spot - discounted_strike) if option_type == "call" else max(0.0, discounted_strike - discounted_spot)
        delta = np.exp(-r_usd * time_to_maturity) if option_type == "call" and discounted_spot > discounted_strike else (
            -np.exp(-r_usd * time_to_maturity) if option_type == "put" and discounted_spot < discounted_strike else 0.0
        )
        return {
            "price": round(price, 4),
            "delta": round(delta, 4),
            "gamma": 0.0,
            "vega": 0.0,
            "theta": 0.0
        }

    # Calculations for standard Garman-Kohlhagen
    r_f = r_usd  # foreign (USD)
    r_d = r_inr  # domestic (INR)
    S = spot
    K = strike
    sigma = volatility
    T = time_to_maturity
    
    d1 = (np.log(S / K) + (r_d - r_f + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    
    n_d1 = norm.cdf(d1)
    n_d2 = norm.cdf(d2)
    n_minus_d1 = norm.cdf(-d1)
    n_minus_d2 = norm.cdf(-d2)
    
    # normal PDF for gamma/vega calculations
    pdf_d1 = norm.pdf(d1)
    
    if option_type == "call":
        # Call price
        price = S * np.exp(-r_f * T) * n_d1 - K * np.exp(-r_d * T) * n_d2
        # Delta
        delta = np.exp(-r_f * T) * n_d1
        # Theta
        term1 = -(S * np.exp(-r_f * T) * pdf_d1 * sigma) / (2.0 * np.sqrt(T))
        term2 = r_f * S * np.exp(-r_f * T) * n_d1
        term3 = - r_d * K * np.exp(-r_d * T) * n_d2
        theta = term1 + term2 + term3
    else:
        # Put price
        price = K * np.exp(-r_d * T) * n_minus_d2 - S * np.exp(-r_f * T) * n_minus_d1
        # Delta
        delta = -np.exp(-r_f * T) * n_minus_d1
        # Theta
        term1 = -(S * np.exp(-r_f * T) * pdf_d1 * sigma) / (2.0 * np.sqrt(T))
        term2 = - r_f * S * np.exp(-r_f * T) * n_minus_d1
        term3 = r_d * K * np.exp(-r_d * T) * n_minus_d2
        theta = term1 + term2 + term3
        
    # Gamma (same for Call and Put)
    gamma = (np.exp(-r_f * T) * pdf_d1) / (S * sigma * np.sqrt(T))
    
    # Vega (same for Call and Put, returned per 1% change in vol)
    vega = S * np.exp(-r_f * T) * np.sqrt(T) * pdf_d1
    vega_per_pct = vega / 100.0  # standard market quotation: change in premium for 1 percentage point change in vol
    
    # Theta is usually quoted per day
    theta_per_day = theta / 365.0
    
    return {
        "price": round(float(price), 4),
        "delta": round(float(delta), 4),
        "gamma": round(float(gamma), 4),
        "vega": round(float(vega_per_pct), 4),  # per 1% change in vol
        "theta": round(float(theta_per_day), 4)  # per calendar day
    }
