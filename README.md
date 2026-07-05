# Cross-Asset Macro Relative Value & FX Hedging Strategy (USDINR & Indian Sovereigns)

An institutional-grade quantitative framework and interactive trading desk simulator designed for FICC (Fixed Income, Currencies, and Commodities) and macro relative value desks. The application analyzes the yield spread between **US 10-Year Treasuries** and **India 10-Year Government Securities (G-Sec)**, models how this differential dictates capital flows and pressures the USDINR exchange rate, and structures linear and asymmetric FX hedging solutions for Foreign Institutional Investors (FIIs).

![Dashboard Preview](https://img.shields.io/badge/FICC--Desk-Active-blueviolet?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.8%2B-blue?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-v0.116-green?style=flat-square&logo=fastapi)
![Chart.js](https://img.shields.io/badge/Chart.js-v4-cyan?style=flat-square)

---

## 🏛️ Project Framework & Core Quantitative Models

### 1. Macro Interest Rate Spread & CIRP Engine
Under the **Covered Interest Rate Parity (CIRP)** condition, the forward exchange rate of a currency pair should reflect the interest rate differentials of the domestic and foreign money markets to prevent risk-free arbitrage.

$$F_{\text{theoretical}} = S_0 \times \frac{1 + r_{\text{INR}} \times \left(\frac{t}{365}\right)}{1 + r_{\text{USD}} \times \left(\frac{t}{365}\right)}$$

- **Spot rate ($S_0$)**: Quoted in INR per 1 USD (domestic/foreign).
- **Forward Points**: Market points are computed as $\text{Points} = (F_{\text{market}} - S_0) \times 100$.
- **Arbitrage Spread**: The mispricing between market and theoretical parity is quantified in basis points:
  
  $$\text{Spread (bps)} = \frac{F_{\text{market}} - F_{\text{theoretical}}}{S_0} \times 10,000$$

### 2. Garman-Kohlhagen Options Pricing & Greeks
Since USDINR is a currency pair, the standard Black-Scholes model is adjusted for foreign risk-free rates (USD) using the **Garman-Kohlhagen** model.

The pricing equations for vanilla Call and Put options (strike $K$, maturity $T$ in years, implied volatility $\sigma$):

$$C = S_0 e^{-r_{\text{USD}} T} N(d_1) - K e^{-r_{\text{INR}} T} N(d_2)$$

$$P = K e^{-r_{\text{INR}} T} N(-d_2) - S_0 e^{-r_{\text{USD}} T} N(-d_1)$$

Where:
$$d_1 = \frac{\ln(S_0 / K) + (r_{\text{INR}} - r_{\text{USD}} + \frac{1}{2} \sigma^2)T}{\sigma \sqrt{T}}$$

$$d_2 = d_1 - \sigma \sqrt{T}$$

Analytical **Greeks** are calculated to manage dynamic delta-hedging risk:
- **Delta ($\Delta_{\text{Call}}$)**: $e^{-r_{\text{USD}} T} N(d_1)$ (Rupee value exposure of option premium to spot rate moves)
- **Gamma ($\Gamma$)**: $\frac{e^{-r_{\text{USD}} T} n(d_1)}{S_0 \sigma \sqrt{T}}$ (Acceleration of Delta per rupee spot change)
- **Vega ($\nu$)**: $\frac{S_0 e^{-r_{\text{USD}} T} \sqrt{T} n(d_1)}{100}$ (Sensitivity to 1 percentage point change in implied volatility)
- **Theta ($\Theta_{\text{Call}}$)**: $\frac{1}{365} \left( -\frac{S_0 e^{-r_{\text{USD}} T} n(d_1) \sigma}{2 \sqrt{T}} + r_{\text{USD}} S_0 e^{-r_{\text{USD}} T} N(d_1) - r_{\text{INR}} K e^{-r_{\text{INR}} T} N(d_2) \right)$ (Daily decay of premium)

### 3. Correlated Monte Carlo Portfolio Simulator
To compute **Value-at-Risk (VaR)** and **Expected Shortfall (CVaR)** under realistic market dynamics, the simulator models the joint, correlated paths of US yields, Indian yields, and USDINR spot returns.

We generate correlated normal random innovations using a Cholesky decomposition of the correlation matrix:

$$\Sigma = L \cdot L^T$$

$$\begin{pmatrix} d y_{\text{US}} \\ d y_{\text{INR}} \\ d \ln(S) \end{pmatrix} = L \cdot \begin{pmatrix} Z_1 \\ Z_2 \\ Z_3 \end{pmatrix} \times \sqrt{t}$$

Where:
- $\rho(y_{\text{US}}, y_{\text{INR}}) = +0.40$ (Global interest rate transmission)
- $\rho(y_{\text{US}}, S) = +0.30$ (Rising US yields trigger capital flight, weakening the rupee)
- $\rho(y_{\text{INR}}, S) = -0.20$ (Rising India yields attract foreign portfolio inflows, strengthening the rupee)

Bond price returns are adjusted for interest rate shocks using modified duration and convexity:

$$\frac{\Delta B}{B_0} = -D_{\text{mod}} \cdot \Delta y_{\text{INR}} + \frac{1}{2} C_{\text{onv}} \cdot (\Delta y_{\text{INR}})^2$$

Ending USD portfolio values ($Portfolio_T$) are evaluated across three client hedging tranches:
1. **Unhedged (Tranche A)**: $\frac{B_T}{S_T}$ (fully exposed to USDINR spot fluctuations)
2. **Linear Hedged (Tranche B)**: $\frac{B_T}{F_{\text{market}}}$ (locked-in conversion rate using a forward contract)
3. **Asymmetric Hedged (Tranche C)**: $\frac{B_T}{\min(S_T, K)} - \text{Premium} \times e^{r_{\text{USD}} T}$ (downside protected by a USDINR Call option while keeping upside from a strengthening rupee)

### 4. Monetary Policy Stress Testing Model
Simulates the macroeconomic transmission of a Federal Reserve or RBI interest rate pivot:
- **Yield Changes**: $\Delta y_{\text{US}} = 0.85 \times \Delta \text{Fed Rate}$, $\Delta y_{\text{INR}} = 0.70 \times \Delta \text{RBI Rate} + 0.15 \times \Delta y_{\text{US}}$
- **FX Spot Shift**: $\Delta \% S = -1.25 \times \Delta \text{Spread} + 0.40 \times \Delta y_{\text{US}}$
- **Volatility Transmission**: $\sigma_{\text{new}} = \sigma_0 + 0.50 |\Delta y_{\text{US}}| + 0.75 \max(0, -\Delta \text{Spread})$

---

## 📂 Project Directory Structure

```
.
├── backend/
│   ├── __init__.py
│   ├── main.py            # FastAPI API server & statics server
│   ├── models/            # Core quantitative mathematics modules
│   │   ├── __init__.py
│   │   ├── cirp.py        # Forward parity, point calculation & curve generators
│   │   ├── options.py     # Garman-Kohlhagen pricing & Greeks calculations
│   │   ├── simulator.py   # Correlated Monte Carlo simulator for VaR/CVaR
│   │   └── macro.py       # Policy pivot transmission & portfolio shocks
│   └── tests/             # Mathematical validation tests
│       ├── test_cirp.py
│       └── test_options.py
├── frontend/              # Glassmorphic user interface (served at localhost:8000/)
│   ├── index.html         # Layout panels, widgets, tables, and presets
│   ├── css/
│   │   └── style.css      # Premium dark-mode variables & CSS glow effects
│   └── js/
│       └── app.js         # State controller, API integrations & Chart.js plots
├── scripts/
│   └── quant_demo.py      # Standalone console command-line script for interviews
├── .gitignore             # Standard Python git exclusions
├── requirements.txt       # Dependencies (fastapi, uvicorn, numpy, scipy)
├── run.py                 # Unified launcher (auto-installs & launches browser)
└── README.md              # Documentation & mathematical explanations
```

---

## ⚡ Setup & Execution Instructions

### Prerequisites
Make sure you have **Python 3.8+** installed on your system.

### 1. Launching the Interactive Web Dashboard
Simply execute the unified launcher script. It will automatically check for and install dependencies, start the FastAPI server, and open the dashboard in your web browser:

```bash
python run.py
```

If the dashboard does not open automatically, open your browser and navigate to:
👉 **[http://localhost:8000/index.html](http://localhost:8000/index.html)**

### 2. Standalone Console Demo
To demonstrate the quantitative math models directly in the console (perfect for quick walkthroughs or sharing code during interviews):

```bash
python scripts/quant_demo.py
```

### 3. Running Mathematical Tests
Execute the unit tests to verify the Garman-Kohlhagen option values, Greeks, and Interest Parity math:

```bash
python -m unittest discover -s backend/tests/
```

---

## 🏢 Trading Desk Alignment

- **FICC Alignment**: Focuses on core fixed-income assets (sovereign G-Secs), interest rate swaps/yield differentials, and USDINR derivatives (forwards/options), reflecting the operations of a sovereign/FX trading desk.
- **Client Structuring**: Simulates structuring linear vs. asymmetric client solutions (Tranches A, B, and C) to optimize risk-adjusted carry yields.
- **Risk Management**: Computes institutional-grade risk metrics including Value-at-Risk (VaR), Expected Shortfall (CVaR), Greeks ($\Delta, \Gamma, \nu, \Theta$), and macroeconomic scenario stress testing.
