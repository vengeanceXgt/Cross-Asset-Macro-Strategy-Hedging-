from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import os

from backend.models.cirp import (
    calculate_theoretical_forward,
    calculate_forward_points,
    analyze_forward_mispricing,
    generate_forward_curves
)
from backend.models.options import calculate_garman_kohlhagen
from backend.models.simulator import run_portfolio_simulation
from backend.models.macro import simulate_policy_pivot

app = FastAPI(
    title="Cross-Asset Macro Relative Value & FX Hedging API",
    description="Institutional-grade pricing and simulation tools for USDINR & Indian Sovereign bonds",
    version="1.0.0"
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------------------
# Input Schema definitions using Pydantic
# -------------------------------------------------------------

class OptionPricingRequest(BaseModel):
    spot: float = Field(..., example=83.50)
    strike: float = Field(..., example=85.00)
    r_usd: float = Field(..., example=0.042, description="US rate as decimal")
    r_inr: float = Field(..., example=0.070, description="INR rate as decimal")
    volatility: float = Field(..., example=0.060, description="Implied Volatility as decimal")
    time_to_maturity: float = Field(..., example=0.5, description="Time in years")
    option_type: str = Field("call", pattern="^(call|put)$")

class CirpPricingRequest(BaseModel):
    spot: float = Field(..., example=83.50)
    r_usd: float = Field(..., example=0.042)
    r_inr: float = Field(..., example=0.070)
    days: int = Field(365, ge=1)
    market_forward: float = Field(..., example=85.20)

class SimulationRequest(BaseModel):
    spot: float = Field(83.50)
    r_usd: float = Field(0.042)
    r_inr: float = Field(0.070)
    us_yield: float = Field(0.042)
    inr_yield: float = Field(0.070)
    days: int = Field(30)
    n_scenarios: int = Field(10000)
    fx_vol: float = Field(0.060)
    us_yield_vol: float = Field(0.012)
    inr_yield_vol: float = Field(0.008)
    modified_duration: float = Field(6.8)
    convexity: float = Field(55.0)
    strike_otm_pct: float = Field(0.02)
    option_premium_pct: float = Field(0.01)

class PivotRequest(BaseModel):
    fed_pivot_bps: float = Field(..., example=100.0)
    rbi_pivot_bps: float = Field(..., example=-50.0)
    spot: float = Field(83.50)
    us_yield: float = Field(0.042)
    inr_yield: float = Field(0.070)
    vol: float = Field(0.060)
    modified_duration: float = Field(6.8)
    convexity: float = Field(55.0)
    strike_otm_pct: float = Field(0.02)
    option_premium_pct: float = Field(0.01)
    horizon_days: int = Field(30)

# -------------------------------------------------------------
# API Endpoints
# -------------------------------------------------------------

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "USDINR Quant Engine"}

@app.post("/api/pricing/options")
def price_option(req: OptionPricingRequest):
    try:
        return calculate_garman_kohlhagen(
            spot=req.spot,
            strike=req.strike,
            r_usd=req.r_usd,
            r_inr=req.r_inr,
            volatility=req.volatility,
            time_to_maturity=req.time_to_maturity,
            option_type=req.option_type
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/pricing/cirp")
def calculate_cirp(req: CirpPricingRequest):
    try:
        return analyze_forward_mispricing(
            spot=req.spot,
            r_usd=req.r_usd,
            r_inr=req.r_inr,
            days=req.days,
            market_forward=req.market_forward
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/pricing/curves")
def get_curves(spot: float = 83.50, r_usd: float = 0.042, r_inr: float = 0.070, ndf_factor: float = 0.002):
    try:
        return generate_forward_curves(spot, r_usd, r_inr, ndf_factor)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/simulation/montecarlo")
def run_monte_carlo(req: SimulationRequest):
    try:
        return run_portfolio_simulation(
            spot=req.spot,
            r_usd=req.r_usd,
            r_inr=req.r_inr,
            us_yield_0=req.us_yield,
            inr_yield_0=req.inr_yield,
            days=req.days,
            n_scenarios=req.n_scenarios,
            fx_vol=req.fx_vol,
            us_yield_vol=req.us_yield_vol,
            inr_yield_vol=req.inr_yield_vol,
            modified_duration=req.modified_duration,
            convexity=req.convexity,
            strike_otm_pct=req.strike_otm_pct,
            option_premium_pct=req.option_premium_pct
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/simulation/pivot")
def run_pivot(req: PivotRequest):
    try:
        return simulate_policy_pivot(
            fed_pivot_bps=req.fed_pivot_bps,
            rbi_pivot_bps=req.rbi_pivot_bps,
            spot_0=req.spot,
            us_yield_0=req.us_yield,
            inr_yield_0=req.inr_yield,
            vol_0=req.vol,
            modified_duration=req.modified_duration,
            convexity=req.convexity,
            strike_otm_pct=req.strike_otm_pct,
            option_premium_pct=req.option_premium_pct,
            horizon_days=req.horizon_days
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# Serve static frontend web files if the frontend folder exists
# This lets the user launch a single python script and access the complete dashboard
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="static")
