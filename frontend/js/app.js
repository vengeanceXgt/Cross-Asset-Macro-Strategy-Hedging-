/* ==========================================================================
   JavaScript: State Management, API Integration & Visual Charts
   ========================================================================== */

// -------------------------------------------------------------
// Constants and Endpoint URLs
// -------------------------------------------------------------
const BASE_API_URL = window.location.origin;

// -------------------------------------------------------------
// State Management
// -------------------------------------------------------------
const state = {
    // Global inputs
    spot: 83.50,
    r_usd: 0.0420,  // 4.20%
    r_inr: 0.0700,  // 7.00%
    vol: 0.0600,    // 6.00%
    
    // Tab 1: Curves
    marketForward1y: 85.45,
    ndfPremiumFactor: 0.0025, // 0.25%
    
    // Tab 2: Options
    optType: 'call',
    optStrike: 85.17, // 2% OTM
    optTenor: 180,    // Days
    optPremiumOverride: 1.05, // % of principal
    
    // Tab 3: Simulation
    simHorizon: 30, // Days
    simScenarios: 10000,
    
    // Tab 4: Policy stress
    fedPivotBps: 0,
    rbiPivotBps: 0,
    duration: 6.8,
    convexity: 55.0
};

// -------------------------------------------------------------
// Chart.js Instances
// -------------------------------------------------------------
let chartCurves = null;
let chartOptionPayoff = null;
let chartPortfolioPayoffs = null;

// -------------------------------------------------------------
// Initialization
// -------------------------------------------------------------
document.addEventListener("DOMContentLoaded", () => {
    initApp();
    setupEventHandlers();
    
    // Initial data load
    refreshCurvesTab();
    refreshOptionsTab();
    runMonteCarloSimulation();
    runPolicyPivotStress();
});

function initApp() {
    // Set current date/time
    const dateEl = document.getElementById("time-display");
    if (dateEl) {
        const updateTime = () => {
            const now = new Date();
            dateEl.textContent = now.toISOString().slice(0, 19).replace('T', ' ');
        };
        updateTime();
        setInterval(updateTime, 1000);
    }
}

// -------------------------------------------------------------
// UI Navigation / Event Listeners
// -------------------------------------------------------------
function setupEventHandlers() {
    // Tab Switching
    const tabBtns = document.querySelectorAll(".tab-btn");
    tabBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            tabBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            
            const tabId = btn.getAttribute("data-tab");
            const panes = document.querySelectorAll(".tab-pane");
            panes.forEach(pane => {
                if (pane.id === tabId) {
                    pane.classList.add("active");
                } else {
                    pane.classList.remove("active");
                }
            });
            
            // Re-render active tab charts to fix layout issues
            setTimeout(() => {
                if (tabId === 'tab-spread-curves' && chartCurves) chartCurves.resize();
                if (tabId === 'tab-options-pricing' && chartOptionPayoff) chartOptionPayoff.resize();
                if (tabId === 'tab-hedging-sim' && chartPortfolioPayoffs) chartPortfolioPayoffs.resize();
            }, 50);
        });
    });

    // Global Inputs Change
    const inputSpot = document.getElementById("macro-spot");
    const inputRUsd = document.getElementById("macro-r-usd");
    const inputRInr = document.getElementById("macro-r-inr");
    const inputVol = document.getElementById("macro-vol");

    const onGlobalInputChange = () => {
        state.spot = parseFloat(inputSpot.value) || 83.50;
        state.r_usd = (parseFloat(inputRUsd.value) || 0) / 100.0;
        state.r_inr = (parseFloat(inputRInr.value) || 0) / 100.0;
        state.vol = (parseFloat(inputVol.value) || 0) / 100.0;
        
        // Update spreads labels/outputs
        document.getElementById("val-nominal-spread").textContent = ((state.r_inr - state.r_usd) * 100).toFixed(2) + "%";
        
        // Propagate updates
        refreshCurvesTab();
        refreshOptionsTab();
        runPolicyPivotStress();
    };

    inputSpot.addEventListener("input", onGlobalInputChange);
    inputRUsd.addEventListener("input", onGlobalInputChange);
    inputRInr.addEventListener("input", onGlobalInputChange);
    inputVol.addEventListener("input", onGlobalInputChange);

    // Reset Defaults Button
    document.getElementById("btn-reset-global").addEventListener("click", () => {
        inputSpot.value = "83.50";
        inputRUsd.value = "4.20";
        inputRInr.value = "7.00";
        inputVol.value = "6.00";
        onGlobalInputChange();
    });

    // Tab 1: Curves Specific Controls
    const inputFwd1y = document.getElementById("market-forward-1y");
    const ndfSlider = document.getElementById("ndf-premium-slider");
    
    inputFwd1y.addEventListener("input", () => {
        state.marketForward1y = parseFloat(inputFwd1y.value) || 85.45;
        refreshCurvesTab();
    });

    ndfSlider.addEventListener("input", () => {
        const value = parseFloat(ndfSlider.value);
        state.ndfPremiumFactor = value / 100.0;
        document.getElementById("ndf-premium-label").textContent = "+" + value.toFixed(2) + "%";
        refreshCurvesTab();
    });

    // Tab 2: Options Specific Controls
    const btnCall = document.getElementById("btn-opt-type-call");
    const btnPut = document.getElementById("btn-opt-type-put");
    const inputStrike = document.getElementById("opt-strike");
    const inputTenor = document.getElementById("opt-tenor");
    const inputPremiumPct = document.getElementById("opt-premium-pct-input");

    btnCall.addEventListener("click", () => {
        state.optType = 'call';
        btnCall.classList.add("active");
        btnPut.classList.remove("active");
        refreshOptionsTab();
    });

    btnPut.addEventListener("click", () => {
        state.optType = 'put';
        btnPut.classList.add("active");
        btnCall.classList.remove("active");
        refreshOptionsTab();
    });

    inputStrike.addEventListener("input", () => {
        state.optStrike = parseFloat(inputStrike.value) || state.spot;
        refreshOptionsTab();
    });

    inputTenor.addEventListener("input", () => {
        state.optTenor = parseInt(inputTenor.value) || 180;
        refreshOptionsTab();
    });

    inputPremiumPct.addEventListener("input", () => {
        state.optPremiumOverride = parseFloat(inputPremiumPct.value) || 1.0;
    });

    // Options Strike presets
    document.getElementById("btn-strike-atm").addEventListener("click", () => {
        inputStrike.value = state.spot.toFixed(2);
        state.optStrike = state.spot;
        refreshOptionsTab();
    });
    document.getElementById("btn-strike-2otm").addEventListener("click", () => {
        const val = state.spot * 1.02;
        inputStrike.value = val.toFixed(2);
        state.optStrike = val;
        refreshOptionsTab();
    });
    document.getElementById("btn-strike-5otm").addEventListener("click", () => {
        const val = state.spot * 1.05;
        inputStrike.value = val.toFixed(2);
        state.optStrike = val;
        refreshOptionsTab();
    });

    // Options Tenor presets
    document.getElementById("btn-tenor-1m").addEventListener("click", () => { inputTenor.value = 30; state.optTenor = 30; refreshOptionsTab(); });
    document.getElementById("btn-tenor-3m").addEventListener("click", () => { inputTenor.value = 90; state.optTenor = 90; refreshOptionsTab(); });
    document.getElementById("btn-tenor-6m").addEventListener("click", () => { inputTenor.value = 180; state.optTenor = 180; refreshOptionsTab(); });
    document.getElementById("btn-tenor-12m").addEventListener("click", () => { inputTenor.value = 365; state.optTenor = 365; refreshOptionsTab(); });

    // Tab 3: Simulation Specific Controls
    const simHorizonSelect = document.getElementById("sim-horizon");
    const simScenariosSelect = document.getElementById("sim-scenarios");
    
    simHorizonSelect.addEventListener("change", () => { state.simHorizon = parseInt(simHorizonSelect.value); });
    simScenariosSelect.addEventListener("change", () => { state.simScenarios = parseInt(simScenariosSelect.value); });
    
    document.getElementById("btn-run-simulation").addEventListener("click", () => {
        runMonteCarloSimulation();
    });

    // Tab 4: Policy Stress Specific Controls
    const sliderFed = document.getElementById("slider-fed-pivot");
    const sliderRbi = document.getElementById("slider-rbi-pivot");

    const onPivotSliderChange = () => {
        state.fedPivotBps = parseFloat(sliderFed.value);
        state.rbiPivotBps = parseFloat(sliderRbi.value);
        document.getElementById("val-fed-pivot-display").textContent = (state.fedPivotBps >= 0 ? "+" : "") + state.fedPivotBps + " bps";
        document.getElementById("val-rbi-pivot-display").textContent = (state.rbiPivotBps >= 0 ? "+" : "") + state.rbiPivotBps + " bps";
        runPolicyPivotStress();
    };

    sliderFed.addEventListener("input", onPivotSliderChange);
    sliderRbi.addEventListener("input", onPivotSliderChange);

    // Scenario Presets
    document.getElementById("preset-hawkish-fed").addEventListener("click", () => {
        sliderFed.value = 150;
        sliderRbi.value = 0;
        onPivotSliderChange();
    });
    document.getElementById("preset-rbi-hike").addEventListener("click", () => {
        sliderFed.value = 0;
        sliderRbi.value = 75;
        onPivotSliderChange();
    });
    document.getElementById("preset-global-tightening").addEventListener("click", () => {
        sliderFed.value = 100;
        sliderRbi.value = 100;
        onPivotSliderChange();
    });
    document.getElementById("preset-rbi-pivot").addEventListener("click", () => {
        sliderFed.value = 100;
        sliderRbi.value = -50;
        onPivotSliderChange();
    });
}

// -------------------------------------------------------------
// Tab 1: Curves Business Logic & Charts
// -------------------------------------------------------------
async function refreshCurvesTab() {
    try {
        // 1. Fetch forward points analysis for 12M tenure
        const cirpRes = await fetch(`${BASE_API_URL}/api/pricing/cirp`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                spot: state.spot,
                r_usd: state.r_usd,
                r_inr: state.r_inr,
                days: 365,
                market_forward: state.marketForward1y
            })
        });
        const cirpData = await cirpRes.json();
        
        // 2. Fetch forward curves for the chart & table
        const urlParams = `spot=${state.spot}&r_usd=${state.r_usd}&r_inr=${state.r_inr}&ndf_factor=${state.ndfPremiumFactor}`;
        const curvesRes = await fetch(`${BASE_API_URL}/api/pricing/curves?${urlParams}`);
        const curvesData = await curvesRes.json();

        // 3. Render analysis outputs
        document.getElementById("val-theory-forward-1y").textContent = cirpData.theoretical_forward.toFixed(2);
        document.getElementById("val-theory-points").textContent = (cirpData.theoretical_points >= 0 ? "+" : "") + cirpData.theoretical_points.toFixed(1) + " paise";
        document.getElementById("val-market-points").textContent = (cirpData.market_points >= 0 ? "+" : "") + cirpData.market_points.toFixed(1) + " paise";
        
        const mispEl = document.getElementById("val-mispricing-points");
        mispEl.textContent = (cirpData.mispricing_points >= 0 ? "+" : "") + cirpData.mispricing_points.toFixed(1) + " paise";
        mispEl.className = cirpData.mispricing_points < 0 ? "text-rose" : "text-green";

        const spreadEl = document.getElementById("val-arb-spread-bps");
        spreadEl.textContent = (cirpData.arbitrage_spread_bps >= 0 ? "+" : "") + cirpData.arbitrage_spread_bps.toFixed(1) + " bps";
        spreadEl.className = cirpData.arbitrage_spread_bps < 0 ? "text-rose" : "text-green";

        const statusEl = document.getElementById("arb-status-msg");
        if (cirpData.is_arbitrage_viable) {
            statusEl.textContent = `Arbitrage opportunity viable (Spread: ${cirpData.arbitrage_spread_bps.toFixed(1)} bps)`;
            statusEl.className = "status-alert alert-green";
        } else {
            statusEl.textContent = `Spread inside transaction costs corridor (-10 to +10 bps)`;
            statusEl.className = "status-alert alert-rose";
        }

        // 4. Render Table
        const tbody = document.getElementById("table-curves-body");
        tbody.innerHTML = "";
        
        const labels = [];
        const theoryVals = [];
        const onshoreVals = [];
        const ndfVals = [];

        curvesData.curves.forEach(item => {
            labels.push(item.tenor);
            theoryVals.push(item.theoretical);
            onshoreVals.push(item.onshore);
            ndfVals.push(item.ndf);

            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><strong>${item.tenor}</strong> (${item.days}d)</td>
                <td>${item.theoretical.toFixed(4)} <span class="text-muted">(${item.theoretical_points >= 0 ? "+" : ""}${item.theoretical_points.toFixed(1)})</span></td>
                <td>${item.onshore.toFixed(4)} <span class="text-muted">(${item.onshore_points >= 0 ? "+" : ""}${item.onshore_points.toFixed(1)})</span></td>
                <td>${item.ndf.toFixed(4)} <span class="text-muted">(${item.ndf_points >= 0 ? "+" : ""}${item.ndf_points.toFixed(1)})</span></td>
                <td class="${item.ndf_onshore_spread_bps >= 0 ? 'text-green' : 'text-rose'}">${item.ndf_onshore_spread_bps >= 0 ? '+' : ''}${item.ndf_onshore_spread_bps.toFixed(1)} bps</td>
            `;
            tbody.appendChild(tr);
        });

        // 5. Update Curve Chart
        renderCurveChart(labels, theoryVals, onshoreVals, ndfVals);

    } catch (e) {
        console.error("Error refreshing curves tab:", e);
    }
}

function renderCurveChart(labels, theoryVals, onshoreVals, ndfVals) {
    const ctx = document.getElementById("chart-forward-curves").getContext("2d");
    
    if (chartCurves) {
        chartCurves.destroy();
    }
    
    chartCurves = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Theoretical CIRP Parity',
                    data: theoryVals,
                    borderColor: '#9ca3af',
                    backgroundColor: 'transparent',
                    borderDash: [5, 5],
                    borderWidth: 2,
                    tension: 0.1,
                    pointBackgroundColor: '#9ca3af'
                },
                {
                    label: 'Onshore Actual Curve',
                    data: onshoreVals,
                    borderColor: '#00f2fe',
                    backgroundColor: 'rgba(0, 242, 254, 0.05)',
                    borderWidth: 3,
                    tension: 0.1,
                    pointBackgroundColor: '#00f2fe',
                    fill: true
                },
                {
                    label: 'Offshore NDF Curve',
                    data: ndfVals,
                    borderColor: '#00ff87',
                    backgroundColor: 'transparent',
                    borderWidth: 3,
                    tension: 0.1,
                    pointBackgroundColor: '#00ff87'
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#f3f4f6', font: { family: 'Outfit' } }
                },
                tooltip: {
                    mode: 'index',
                    intersect: false
                }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#9ca3af', font: { family: 'Outfit' } }
                },
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#9ca3af', font: { family: 'JetBrains Mono' } }
                }
            }
        }
    });
}

// -------------------------------------------------------------
// Tab 2: Options pricing & Payoff Charts
// -------------------------------------------------------------
async function refreshOptionsTab() {
    try {
        const res = await fetch(`${BASE_API_URL}/api/pricing/options`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                spot: state.spot,
                strike: state.optStrike,
                r_usd: state.r_usd,
                r_inr: state.r_inr,
                volatility: state.vol,
                time_to_maturity: state.optTenor / 365.0,
                option_type: state.optType
            })
        });
        const optionData = await res.json();
        
        // Update visual Greeks cards
        document.getElementById("opt-val-price").textContent = optionData.price.toFixed(4);
        
        // Premium % of principal calculation: premium_inr / spot * 100
        const premiumPctOfPrincipal = (optionData.price / state.spot) * 100;
        document.getElementById("opt-val-price-pct").textContent = premiumPctOfPrincipal.toFixed(2) + "% of notional";
        
        // Set manual override input default automatically if user hasn't edited it much
        const premiumOverrideInput = document.getElementById("opt-premium-pct-input");
        if (document.activeElement !== premiumOverrideInput) {
            premiumOverrideInput.value = premiumPctOfPrincipal.toFixed(2);
            state.optPremiumOverride = premiumPctOfPrincipal;
        }

        document.getElementById("opt-val-delta").textContent = optionData.delta.toFixed(4);
        document.getElementById("opt-val-gamma").textContent = optionData.gamma.toFixed(4);
        
        const vegaEl = document.getElementById("opt-val-vega");
        vegaEl.textContent = (optionData.vega >= 0 ? "+" : "") + optionData.vega.toFixed(4);
        vegaEl.className = optionData.vega < 0 ? "card-value text-rose" : "card-value text-green";

        const thetaEl = document.getElementById("opt-val-theta");
        thetaEl.textContent = optionData.theta.toFixed(4);
        thetaEl.className = optionData.theta < 0 ? "card-value text-rose" : "card-value text-green";

        // Generate and plot Option Payoff Diagram at expiration
        renderOptionPayoffChart(state.spot, state.optStrike, optionData.price, state.optType);

    } catch (e) {
        console.error("Error pricing options:", e);
    }
}

function renderOptionPayoffChart(spot, strike, premium, type) {
    const ctx = document.getElementById("chart-option-payoff").getContext("2d");
    
    if (chartOptionPayoff) {
        chartOptionPayoff.destroy();
    }

    const minSpot = spot * 0.95;
    const maxSpot = spot * 1.05;
    const step = (maxSpot - minSpot) / 50;
    
    const labels = [];
    const payoffs = [];
    const pnls = [];

    for (let s = minSpot; s <= maxSpot; s += step) {
        labels.push(s.toFixed(2));
        
        let payoff = 0;
        if (type === 'call') {
            payoff = Math.max(0, s - strike);
        } else {
            payoff = Math.max(0, strike - s);
        }
        
        payoffs.push(payoff);
        pnls.push(payoff - premium);
    }

    chartOptionPayoff = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Payoff (Value at Expiry)',
                    data: payoffs,
                    borderColor: '#00ff87',
                    borderWidth: 2,
                    backgroundColor: 'transparent',
                    tension: 0.1,
                    pointRadius: 0
                },
                {
                    label: 'Net P&L (Payoff - Premium)',
                    data: pnls,
                    borderColor: '#00f2fe',
                    backgroundColor: 'rgba(0, 242, 254, 0.05)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.1,
                    pointRadius: 0
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#f3f4f6', font: { family: 'Outfit', size: 10 } } }
            },
            scales: {
                x: {
                    title: { display: true, text: 'USDINR Ending Spot Rate', color: '#9ca3af', font: { family: 'Outfit', size: 10 } },
                    grid: { color: 'rgba(255,255,255,0.03)' },
                    ticks: { color: '#9ca3af', font: { family: 'Outfit', size: 9 } }
                },
                y: {
                    title: { display: true, text: 'PnL (INR per USD)', color: '#9ca3af', font: { family: 'Outfit', size: 10 } },
                    grid: { color: 'rgba(255,255,255,0.03)' },
                    ticks: { color: '#9ca3af', font: { family: 'JetBrains Mono', size: 9 } }
                }
            }
        }
    });
}

// -------------------------------------------------------------
// Tab 3: Monte Carlo Portfolio Simulator
// -------------------------------------------------------------
async function runMonteCarloSimulation() {
    const btn = document.getElementById("btn-run-simulation");
    btn.textContent = "Simulating...";
    btn.disabled = true;
    
    try {
        // Strike of option for hedge is typically OTM call (e.g. 2% OTM)
        // Let's call the Monte Carlo API
        const res = await fetch(`${BASE_API_URL}/api/simulation/montecarlo`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                spot: state.spot,
                r_usd: state.r_usd,
                r_inr: state.r_inr,
                us_yield: state.r_usd,
                inr_yield: state.r_inr,
                days: state.simHorizon,
                n_scenarios: state.simScenarios,
                fx_vol: state.vol,
                us_yield_vol: 0.012,    // 1.2%
                inr_yield_vol: 0.008,   // 0.8%
                modified_duration: state.duration,
                convexity: state.convexity,
                strike_otm_pct: 0.02,   // 2% OTM
                option_premium_pct: state.optPremiumOverride / 100.0
            })
        });
        
        const simData = await res.json();
        
        // Update Unhedged Metrics
        document.getElementById("sim-unhedged-return").textContent = simData.unhedged.ann_mean_return_pct.toFixed(2) + "%";
        document.getElementById("sim-unhedged-vol").textContent = simData.unhedged.ann_volatility_pct.toFixed(2) + "%";
        document.getElementById("sim-unhedged-var").textContent = simData.unhedged.var_95_pct.toFixed(2) + "%";
        document.getElementById("sim-unhedged-cvar").textContent = simData.unhedged.cvar_95_pct.toFixed(2) + "%";
        document.getElementById("sim-unhedged-maxloss").textContent = simData.unhedged.max_drawdown_pct.toFixed(2) + "%";

        // Update Linear Metrics
        document.getElementById("sim-linear-return").textContent = simData.linear.ann_mean_return_pct.toFixed(2) + "%";
        document.getElementById("sim-linear-vol").textContent = simData.linear.ann_volatility_pct.toFixed(2) + "%";
        document.getElementById("sim-linear-var").textContent = simData.linear.var_95_pct.toFixed(2) + "%";
        document.getElementById("sim-linear-cvar").textContent = simData.linear.cvar_95_pct.toFixed(2) + "%";
        document.getElementById("sim-linear-maxloss").textContent = simData.linear.max_drawdown_pct.toFixed(2) + "%";

        // Update Asymmetric Metrics
        document.getElementById("sim-asym-return").textContent = simData.asymmetric.ann_mean_return_pct.toFixed(2) + "%";
        document.getElementById("sim-asym-vol").textContent = simData.asymmetric.ann_volatility_pct.toFixed(2) + "%";
        document.getElementById("sim-asym-var").textContent = simData.asymmetric.var_95_pct.toFixed(2) + "%";
        document.getElementById("sim-asym-cvar").textContent = simData.asymmetric.cvar_95_pct.toFixed(2) + "%";
        document.getElementById("sim-asym-maxloss").textContent = simData.asymmetric.max_drawdown_pct.toFixed(2) + "%";
        
        // Generate comparative payoff chart
        renderPortfolioPayoffsChart(state.spot, simData.simulation_parameters.strike, simData.simulation_parameters.forward_rate, state.optPremiumOverride / 100.0);

    } catch (e) {
        console.error("Error running Monte Carlo simulation:", e);
    } finally {
        btn.textContent = "Run Simulation";
        btn.disabled = false;
    }
}

function renderPortfolioPayoffsChart(spot, strike, fwdRate, premiumPct) {
    const ctx = document.getElementById("chart-portfolio-payoffs").getContext("2d");
    
    if (chartPortfolioPayoffs) {
        chartPortfolioPayoffs.destroy();
    }

    const minSpot = spot * 0.93;
    const maxSpot = spot * 1.07;
    const step = (maxSpot - minSpot) / 60;
    
    const labels = [];
    const valUnhedged = [];
    const valLinear = [];
    const valAsymmetric = [];
    
    const principalUsd = 100.0; // In Millions
    const principalInr = principalUsd * spot;
    
    // Assume interest accrued is constant for simplicity of the payoff plot (horizon=30d)
    const t = state.simHorizon / 365.0;
    const bondAccruedInr = principalInr * (1.0 + state.r_inr * t);
    
    const optPremiumCostUsd = principalUsd * premiumPct * Math.exp(state.r_usd * t);

    for (let s = minSpot; s <= maxSpot; s += step) {
        labels.push(s.toFixed(2));
        
        // 1. Unhedged ending USD value
        const unh = bondAccruedInr / s;
        valUnhedged.push(unh);
        
        // 2. Linear hedged ending USD value (constant conversion at fwdRate)
        const lin = bondAccruedInr / fwdRate;
        valLinear.push(lin);
        
        // 3. Asymmetric hedged ending USD value
        // Effective rate is min(s, strike) since Call option pays off above strike
        const effRate = Math.min(s, strike);
        const asym = (bondAccruedInr / effRate) - optPremiumCostUsd;
        valAsymmetric.push(asym);
    }

    chartPortfolioPayoffs = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Tranche A: Unhedged G-Sec',
                    data: valUnhedged,
                    borderColor: '#ff007f',
                    backgroundColor: 'transparent',
                    borderWidth: 2,
                    tension: 0.1,
                    pointRadius: 0
                },
                {
                    label: 'Tranche B: Linear Hedged (Forward)',
                    data: valLinear,
                    borderColor: '#00f2fe',
                    backgroundColor: 'transparent',
                    borderWidth: 2.5,
                    borderDash: [6, 4],
                    tension: 0.1,
                    pointRadius: 0
                },
                {
                    label: 'Tranche C: Asymmetric Option Hedge',
                    data: valAsymmetric,
                    borderColor: '#00ff87',
                    backgroundColor: 'rgba(0, 255, 135, 0.05)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.1,
                    pointRadius: 0
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#f3f4f6', font: { family: 'Outfit' } } },
                tooltip: { mode: 'index', intersect: false }
            },
            scales: {
                x: {
                    title: { display: true, text: 'USDINR Ending Spot Rate', color: '#9ca3af', font: { family: 'Outfit' } },
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#9ca3af', font: { family: 'Outfit' } }
                },
                y: {
                    title: { display: true, text: 'USD Portfolio NAV ($ Millions)', color: '#9ca3af', font: { family: 'Outfit' } },
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#9ca3af', font: { family: 'JetBrains Mono' } }
                }
            }
        }
    });
}

// -------------------------------------------------------------
// Tab 4: Policy Stress Testing Panel
// -------------------------------------------------------------
async function runPolicyPivotStress() {
    try {
        const res = await fetch(`${BASE_API_URL}/api/simulation/pivot`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                fed_pivot_bps: state.fedPivotBps,
                rbi_pivot_bps: state.rbiPivotBps,
                spot: state.spot,
                us_yield: state.r_usd,
                inr_yield: state.r_inr,
                vol: state.vol,
                modified_duration: state.duration,
                convexity: state.convexity,
                strike_otm_pct: 0.02,
                option_premium_pct: state.optPremiumOverride / 100.0,
                horizon_days: state.simHorizon
            })
        });
        
        const data = await res.json();
        
        // 1. Update Macro Outcomes UI
        document.getElementById("tx-us-yield").textContent = data.macro_outcomes.us_yield_new_pct.toFixed(2) + "%";
        document.getElementById("tx-inr-yield").textContent = data.macro_outcomes.inr_yield_new_pct.toFixed(2) + "%";
        document.getElementById("tx-spread").textContent = data.macro_outcomes.yield_spread_new_pct.toFixed(2) + "%";
        
        const spotEl = document.getElementById("tx-spot");
        spotEl.textContent = data.macro_outcomes.spot_new.toFixed(4);
        
        const spotChangeEl = document.getElementById("tx-spot-change");
        const depPct = data.macro_outcomes.fx_change_pct;
        spotChangeEl.textContent = (depPct >= 0 ? "+" : "") + depPct.toFixed(2) + "%";
        spotChangeEl.className = depPct >= 0 ? "text-rose" : "text-green";

        document.getElementById("tx-vol").textContent = data.macro_outcomes.vol_new_pct.toFixed(2) + "%";
        
        const bondPriceChangeEl = document.getElementById("tx-bond-price");
        const bPct = data.macro_outcomes.bond_price_change_inr_pct;
        bondPriceChangeEl.textContent = (bPct >= 0 ? "+" : "") + bPct.toFixed(2) + "%";
        bondPriceChangeEl.className = bPct >= 0 ? "text-green" : "text-rose";

        // 2. Update NAV Cards
        updateStressNAVCard("unhedged", data.portfolio_impacts.unhedged);
        updateStressNAVCard("linear", data.portfolio_impacts.linear);
        updateStressNAVCard("asymmetric", data.portfolio_impacts.asymmetric);

        // 3. Render Risk Observations
        generateRiskObservations(state.fedPivotBps, state.rbiPivotBps, data);

    } catch (e) {
        console.error("Error executing policy pivot stress test:", e);
    }
}

function updateStressNAVCard(prefix, impact) {
    const navValEl = document.getElementById(`stress-${prefix}-nav`);
    const pnlValEl = document.getElementById(`stress-${prefix}-pnl-usd`);
    const pnlPctEl = document.getElementById(`stress-${prefix}-pnl-pct`);
    const progressEl = document.getElementById(`stress-${prefix}-progress`);
    const cardEl = document.getElementById(`stress-card-${prefix}`);
    
    // Format dollar NAV
    navValEl.textContent = "$" + impact.new_nav_usd.toLocaleString(undefined, { maximumFractionDigits: 0 });
    
    // P&L formatting
    const pnl = impact.pnl_usd;
    pnlValEl.textContent = (pnl >= 0 ? "+$" : "-$") + Math.abs(pnl).toLocaleString(undefined, { maximumFractionDigits: 0 });
    pnlPctEl.textContent = (impact.pnl_pct >= 0 ? "+" : "") + impact.pnl_pct.toFixed(2) + "%";
    
    // Color coding
    if (pnl >= 0) {
        pnlValEl.className = "pnl-val text-green";
        pnlPctEl.className = "pnl-badge text-green";
    } else {
        pnlValEl.className = "pnl-val text-rose";
        pnlPctEl.className = "pnl-badge text-rose";
    }
    
    // Progress bar width (max represents 10% change)
    // 100M is center (100% width). Each 1% pnl adjusts width by 5%
    const width = Math.max(10, Math.min(190, 100 + (impact.pnl_pct * 8)));
    progressEl.style.width = width + "%";
}

function generateRiskObservations(fedBps, rbiBps, data) {
    const obsList = document.getElementById("stress-observations");
    obsList.innerHTML = "";
    
    const addObs = (text) => {
        const li = document.createElement("li");
        li.textContent = text;
        obsList.appendChild(li);
    };

    if (fedBps === 0 && rbiBps === 0) {
        addObs("Base Macro Scenario: Yield differential is stable. Portfolio exposures are performing according to expectations.");
        addObs("Unhedged tranche captures G-Sec yield carry but is sensitive to intraday rupee spikes.");
        addObs("Linear hedge completely lock in 4.20% return, eliminating tracking error.");
        addObs("Asymmetric hedge retains INR appreciation tailwinds while paying a premium amortized decay.");
        return;
    }

    // Dynamic analysis based on inputs
    if (fedBps > 0) {
        addObs(`Fed Hike Shock (+${fedBps} bps): Narrowed the yield differential, driving immediate USD strength. USDINR spot rose to ${data.macro_outcomes.spot_new.toFixed(2)} (${data.macro_outcomes.fx_change_pct.toFixed(1)}% depreciation).`);
    } else if (fedBps < 0) {
        addObs(`Fed Cut Shock (${fedBps} bps): Widened the yield differential, causing USD weakness. USDINR spot fell to ${data.macro_outcomes.spot_new.toFixed(2)}.`);
    }

    if (rbiBps > 0) {
        addObs(`RBI Catch-up Hike (+${rbiBps} bps): Increased G-Sec yields by ${data.macro_outcomes.inr_yield_new_pct.toFixed(2)}%. This induced a Capital Gain Loss of ${data.macro_outcomes.bond_price_change_inr_pct.toFixed(2)}% on the underlying bond portfolio due to duration.`);
    } else if (rbiBps < 0) {
        addObs(`RBI Cut Shock (${rbiBps} bps): Decreased G-Sec yields. Bond prices increased by ${Math.abs(data.macro_outcomes.bond_price_change_inr_pct).toFixed(2)}% in INR, offsetting FX depreciation.`);
    }

    // Strategy-specific observations
    const unhedgedPnl = data.portfolio_impacts.unhedged.pnl_pct;
    const linearPnl = data.portfolio_impacts.linear.pnl_pct;
    const asymPnl = data.portfolio_impacts.asymmetric.pnl_pct;

    if (unhedgedPnl < -2.0) {
        addObs(`CRITICAL: The Unhedged Tranche has suffered a severe drawdown of ${unhedgedPnl.toFixed(2)}% ($${Math.abs(data.portfolio_impacts.unhedged.pnl_usd).toLocaleString()} USD) due to the compounding hit of currency depreciation and rising bond yields.`);
    } else {
        addObs(`Unhedged Tranche returns sit at ${unhedgedPnl.toFixed(2)}% as G-Sec yield shifts and currency fluctuations nets out.`);
    }

    addObs(`Linear Hedged Tranche locked in currency risk. Its PnL of ${linearPnl.toFixed(2)}% reflects pure G-Sec duration price fluctuations, immune to the ${data.macro_outcomes.fx_change_pct.toFixed(1)}% FX move.`);
    
    if (asymPnl > unhedgedPnl && unhedgedPnl < 0) {
        addObs(`OUTPERFORMANCE: The Asymmetric Option Hedge outperformed the unhedged position by ${(asymPnl - unhedgedPnl).toFixed(2)}% ($${Math.abs(asymPnl - unhedgedPnl).toFixed(0)}M USD), proving the defensive value of the OTM Call option during emerging market outflow shocks.`);
    }
}
