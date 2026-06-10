# KPI Definitions — NSE NIFTY-40 Automated Pipeline

- **Sharpe Ratio:** $(R_p - R_f) / \sigma_p$ using $R_f = 6.8\%$ (Indian 10-Year G-Sec benchmark yield).
- **Sortino Ratio:** $(R_p - R_f) / \sigma_{\text{downside}}$, penalizing only downside deviations below daily $R_f$.
- **1-Day 95%/99% VaR & CVaR:** Left-tail return quantile (VaR) and conditional expected loss beyond VaR (CVaR / Expected Shortfall).
- **CAPM Beta & Alpha:** OLS slope and annualized intercept of excess stock returns regressed on excess `^NSEI` returns.
