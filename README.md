# inventory-profitability-simulator-
## Project Overview
This project develops a **Python-based inventory and profitability simulator** for a fictional small business managing a catalogue of multiple products.

The main objective is to evaluate how different inventory replenishment policies affect both **inventory management and business profitability**, balancing the costs of holding stock against the risk of losing sales due to insufficient inventory.

The simulator integrates historical sales analysis, stochastic demand generation, inventory replenishment decisions and financial performance evaluation.

### 1.1 Historical Sales and Demand Simulation

The simulator uses historical daily sales data to estimate the average demand for each product.

Future demand is generated using a **Poisson distribution**, introducing randomness to represent day-to-day fluctuations in customer demand.

### 1.2 Inventory Management and Replenishment Policies

The simulator compares two inventory replenishment policies:

- **Fixed Quantity Policy:** When inventory falls below a predefined reorder threshold, a fixed quantity of units is ordered.
- **Order-Up-To Policy (s, S):** When inventory falls below the reorder threshold (*s*), enough units are ordered to restore inventory to a target level (*S*).

Replenishment orders arrive the following morning, and both policies are evaluated using the same simulated demand to ensure a fair comparison.

The model follows a **lost-sales approach**: when customer demand exceeds available inventory, unmet demand is permanently lost rather than backordered.

### 1.3 Financial and Operational Performance

The simulator evaluates the performance of each inventory policy using several indicators:

**Financial indicators**
- **Revenue:** Income generated from product sales.
- **Cost of Goods Sold (COGS):** Purchase cost of the units actually sold.
- **Gross Profit:** Revenue minus COGS.
- **Holding Costs:** Costs associated with maintaining unsold inventory.
- **Ordering Costs:** Fixed costs incurred when placing replenishment orders.
- **Operating Result:** Gross profit minus holding and ordering costs.

**Operational indicators**
- **Units Sold:** Total quantity successfully sold.
- **Lost Sales:** Customer demand that could not be satisfied.
- **Demand Fulfilment Rate:** Proportion of total demand successfully fulfilled.
- **Final Inventory:** Units remaining in stock at the end of the simulation.
- **Final Inventory Value:** Purchase-cost value of the remaining stock, reported separately from operating costs.

Performance is evaluated both **for individual products and for the business as a whole**.

### 1.4 Policy Comparison and Decision Support

By comparing inventory policies under equivalent simulation conditions, the project aims to identify trade-offs between:

- Maintaining sufficient stock to satisfy customer demand.
- Limiting inventory holding and replenishment costs.
- Reducing lost sales.
- Improving operating profitability.

Rather than focusing exclusively on cost minimisation, the simulator provides a broader assessment of **financial performance and inventory efficiency**, supporting informed replenishment decisions.

## Objectives

- Import and validate historical sales and product data.
- Store and analyse data using SQLite.
- Generate stochastic demand using NumPy and a Poisson distribution.
- Implement and compare two inventory replenishment policies.
- Evaluate revenue, costs, operating results, and lost sales.
- Produce reproducible simulation results and reports.


## Project Structure


## Project Workflow
### Phase 1 — Data Exploration and Preprocessing
### Phase 2 
### Phase 3 
### Phase 4 
### Phase 5 


## Extension


## Installation and Usage


## Team Contributions


## Project Status

In development.
