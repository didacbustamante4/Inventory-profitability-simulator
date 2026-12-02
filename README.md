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

```
config/        TOML configurations (core and policy tuning); paths resolve relative to the TOML file
data/          products.csv, historical_sales.csv (course sample data)
checks/        expected_historical_by_product.csv, to check our SQL summaries
validation/    intentionally invalid inputs (see validation/README.txt)
docs/          sample-files README from the course
src/inventory_sim/
  config.py      Phase 1  load + validate TOML
  validation.py  Phase 2  CSV checks
  money.py       Shared   cents conversion, rounding and formatting
  models.py      Shared   Product and SaleRecord records
  database.py    Phase 3  SQLite connection, imports, saved runs (schema.sql)
  queries.py     Phase 3  the four required SQL summaries
  demand.py      Phase 4  Poisson demand with NumPy
  scenarios.py   Phase 6  baseline runs for both policies
  policies.py    Phase 5  base policy + FixedQuantity + OrderUpTo
  engine.py      Phase 6  daily simulation loop
  metrics.py     Phase 7  financial / operational measures
  reporting.py   Output   CSVs, report.txt, validation_report.txt
  extensions/    policy tuning
  cli.py         command-line entry point
tests/         pytest tests
working/, results/   created by the program (gitignored)
sample_outputs/      example outputs of core.toml and policy_tuning.toml (large tuning daily CSV omitted)
docs/design-note.md  architecture, inheritance, database structure, assumptions and limitations
docs/ai-use-statement.md  how AI tools were used and one corrected example
presentation.ipynb   the five-minute presentation, as a notebook that runs the application
                     Interactive web presentation: separate group-04-presentation repository
ml_analysis/         ML surrogate optimisation and tree sensitivity analysis of policy tuning
```


The current interactive web presentation is maintained separately at [group-04-presentation](https://github.com/giadam-dev/group-04-presentation). The obsolete embedded web deck is no longer included in this repository.

## Project Workflow
### Phase 1 — Configuration
- [x] Read `config/core.toml`
- [x] Validate required keys, data types, and allowed values
- [x] Resolve relative paths based on the TOML file location
- [x] Handle invalid configurations with clear error messages
- [x] Validate duration, random seed, costs, and policy parameters
### Phase 2 - Data Exploration and Preprocessing
- [x] Read `products.csv` and `historical_sales.csv`
- [x] Check required columns, missing values, and malformed rows
- [x] Verify unique product IDs
- [x] Validate positive prices/costs and non-negative integer quantities
- [x] Validate ISO-formatted dates and references to existing products
- [x] Check for duplicate product-date records
- [x] Ensure at least 30 consecutive days of data per product within the same date range, including zero-sales days
- [x] Stop execution if validation fails and generate `validation_report.txt`
- [x] Test intentionally invalid datasets in the `validation/` folder

*We could propose to the professor the use of machine learning-based imputation methods to handle missing values.*
### Phase 3 - SQL and historical analysis 

- [x] Design tables for products, sales, simulations, and daily results
- [x] Define primary keys, foreign keys, and constraints
- [x] Create and initialize the SQLite database
- [x] Import validated data using parameterized queries and transactions
- [x] Handle repeated imports without duplicating records
- [x] Write SQL queries to calculate quantities sold and revenue per product
- [x] Write SQL queries to calculate revenue by category using JOINs
- [x] Write SQL queries to identify best-selling products within a date range
- [x] Write SQL queries to summarize saved simulations
- [x] Compare historical summaries with the results in the `checks/` folder
### Phase 4 - Demand Generation - NumPy
- [x] Calculate the average daily demand for each product using historical data
- [x] Understand and apply the Poisson distribution
- [x] Generate a NumPy matrix of non-negative integers with dimensions days × products
- [x] Set a random seed and document the random number generator
- [x] Verify matrix shape, product order, and reproducibility
- [x] Reuse exactly the same demand data when comparing policies

### Phase 5 - OOP-reordering policy
- [x] Define the base class for reorder policies
- [x] Implement the Fixed Quantity subclass
- [x] Implement the Order-Up-To subclass
- [x] Use a strictly less-than threshold, not less-than-or-equal-to
- [x] Handle zero-quantity orders and invalid parameters
- [x] Verify that the simulation engine can use both classes without duplicating logic
### Phase 6 - Simulation Engine
- [x] Simulate every day for all products with NumPy arrays shaped days x products
- [x] Apply the policy of each product at the end of the day and deliver the order the next morning
- [x] Lose unmet demand instead of carrying it over
- [x] Test hand-checked runs, a one-day run, a zero threshold and stock conservation
### Phase 7 - Financial Performance
- [x] Compute revenue, COGS, gross profit, holding cost, ordering cost and operating result in integer cents
- [x] Compute units sold, lost sales, fulfilment rate, final stock and final inventory value
- [x] Report every measure per product and for the whole shop
- [x] Produce daily result rows that add up to the measures
### Extension
- [x] Search a finite grid of fixed-quantity and order-up-to policy settings
- [x] Select on one set of simulated demand paths and evaluate on fresh paths
### Output and reporting
- [x] Write `daily_simulation.csv` and `policy_comparison.csv` with a run id on every row
- [x] Write `historical_summary.csv` in the layout of the supplied checks
- [x] Write `report.txt` with the recommendation, assumptions and limitations
- [x] Wire `init-db`, `import`, `summary`, `simulate` and `run-all` into the command line

### Team split
- [x] Split the project by section and have each section committed from its owner's account, so the work is divided evenly across the team



## Extension

The selected extension is **policy tuning (extension C)**, configured in `config/policy_tuning.toml`.

Policy tuning tries 18 candidates: fixed-quantity thresholds 10, 20, 30 crossed with quantities 20, 40, 60, and order-up-to thresholds 10, 20, 30 crossed with targets 40, 60, 80. The thresholds cover low, middle, and high reorder points around the original setting of 20; the quantities and targets similarly cover plausible smaller and larger orders around the original 40 and 60. The added values form a coarse grid around the original settings; they were fixed before running the expanded 18-candidate search. They are shared by all eight products, so they are a coarse comparison rather than product-specific optimisation. Every candidate sees the same 20 selection demand paths. The policy with the highest total shop operating result is chosen; comparing totals is equivalent to comparing means because every candidate has 20 runs. On an exact tie for the best selection score, the existing order-up-to (20, 60) benchmark wins if it is in the tie: equal simulated profit gives no reason to switch settings. If the benchmark is not among the tied best candidates, the first candidate in sorted order wins.

Next, the chosen policy is compared with the preselected benchmark, the existing order-up-to policy with threshold 20 and target 60, on 20 **new** demand paths. Both receive the same path in each evaluation run. The benchmark is also one of the candidates: if it wins, the fresh comparison correctly reports no improvement. The report compares their mean operating results on these new paths. Selecting and evaluating on different paths matters because the winner of a grid search may have benefited from chance on the selection paths. Evaluation outcomes must not be used to adjust the grid; that would turn the fresh check into another selection step.

## Demand Generation

The mean daily demand of each product is the average of its `units_sold` over the whole historical window. Historical sales are taken to equal demand, because the shop had no stock shortages in that period.

Future demand is drawn from a Poisson distribution with that mean, independently for every day and product. A Poisson draw is a non-negative whole number that varies from day to day around the average, which suits counts of units sold.

The result is an integer array with one row per simulated day and one column per product, in the same order as the means it is given. Random numbers come from `numpy.random.default_rng(seed)`, NumPy's PCG64 generator. Policy tuning uses separate seeds for selection and evaluation. The same seed, inputs and NumPy version reproduce the same demand paths. The example outputs were generated with NumPy 2.1.3.

## Simulation and Measures

Each day, for every product, the simulation does these steps in this order:

1. The opening stock is yesterday's closing stock (the initial stock on day 1).
2. The arrivals are yesterday's order quantity (0 on day 1).
3. Units sold are the smaller of demand and opening stock plus arrivals. Lost sales are demand minus units sold and are not carried over.
4. Closing stock is opening stock plus arrivals minus units sold.
5. The policy sets the order quantity from the closing stock, also on the final day.

Definitions, all money in integer cents:

- Revenue is units sold times the selling price.
- COGS is units sold times the purchase cost. Unsold stock is not an expense; it is reported as final inventory value, final stock times purchase cost.
- Holding cost is closing stock times the holding rate, every day.
- Ordering cost is the fixed order cost on each day and product with an order quantity above zero, including the final day.
- Gross profit is revenue minus COGS. Operating result is gross profit minus holding and ordering cost.
- Fulfilment rate is units sold divided by demand, empty (`n/a` in the report) when demand is 0. The shop rate uses shop totals.
- An order placed on the final day is charged, shown as outstanding order units, and not counted in final stock.
- Shop measures are the sums of the product measures.

## Output Files

Importing the same files again does not duplicate anything: a product that already exists is updated with the values from the file, and the stored sales are replaced by the rows of the file in one transaction, so the file wins over the stored record and the stored history always matches it. Products are only updated, never deleted, because earlier runs refer to them. `simulate` refuses to run (exit code 3) unless the stored products and sales equal the validated input files; run `import` again, or delete the database file if the catalogue changed. Output files are replaced on every run. Each `simulate` adds new runs to the database, so the database keeps the runs of earlier executions. Every run has a `run_id`, empty in the CSV files only if the run was not stored. Money is written with two decimals, `fulfilment_rate` with four decimals (empty when demand is zero), `mean_daily_units` with eight decimals, and days start at 1.

| File | Columns |
|---|---|
| `historical_summary.csv` | `product_id, days, units_sold, mean_daily_units, revenue, cost_of_goods_sold, gross_profit` |
| `daily_simulation.csv` | `run_id, scenario, policy, day, product_id, opening_stock, arrivals, demand, units_sold, lost_sales, closing_stock, order_quantity, revenue, cogs, holding_cost, ordering_cost` |
| `policy_comparison.csv` | `run_id, scenario, policy, product_id, demand, units_sold, lost_sales, fulfilment_rate, revenue, cogs, gross_profit, holding_cost, ordering_cost, operating_result, final_stock, final_inventory_value, outstanding_order_units`, one row per product and a `SHOP` row per run |
| `tuning_selection.csv` | each candidate threshold and quantity, its mean selection operating result, and whether it was chosen; written only for extension C |
| `tuning_evaluation.csv` | each fresh evaluation run's shop operating result for the chosen policy and order up to, plus their difference; written only for extension C |
| `validation_report.txt` | the input checks |
| `report.txt` | configuration, historical sales, policy results, recommendation, assumptions and limitations; extension C includes selection and fresh evaluation means |

## Input Files and Rounding

Both CSV files are UTF-8, comma-separated, with one header row. Extra columns are ignored, surrounding whitespace is stripped, and every required value must be present.

| File | Column | Format |
|---|---|---|
| `products.csv` | `product_id` | text, unique, not `SHOP` (reserved for shop totals) |
| | `name`, `category` | text |
| | `purchase_cost`, `selling_price` | EUR, plain decimal from 0.01 to 1,000,000.00, no currency symbol |
| | `initial_stock` | integer from 0 to 1,000,000 |
| `historical_sales.csv` | `date` | `YYYY-MM-DD` |
| | `product_id` | must exist in `products.csv` |
| | `units_sold` | integer from 0 to 1,000,000 |

Money is stored as integer cents. An amount given with more than two decimals in a CSV file is rounded half up to the nearest cent (`1.235` becomes `1.24`) and no warning is raised. A price or purchase cost that rounds to zero cents is rejected.

The holding cost per unit per day and the fixed order cost in the configuration must be whole numbers of cents, so at most two decimals. A holding rate such as `0.015` is rejected rather than rounded, because rounding it to `0.02` would raise the holding cost by a third. Every money amount, including holding cost and operating result, is therefore an exact whole number of cents. The currency must be `EUR`. Averages such as mean daily demand are floating-point values.

Every product needs one row per day over the same window of at least 30 consecutive days, including days with zero sales. Each product-date pair may appear once.

If any check fails, nothing is imported or simulated. `validation_report.txt` is rewritten on every run, lists each problem with its file and row, and shows input paths relative to the configuration file.

## Configuration Limits

A key or table that the program does not know is rejected, so a misspelled key such as `curency` is reported instead of being ignored. The configuration is also rejected when a value is outside these limits, which keep runs small and every number within what SQLite can store.

| Setting | Limit |
|---|---|
| `simulation.days` | 1 to 3,650 |
| seeds | 0 to 2^63 - 1 |
| thresholds, quantities, targets | at most 1,000,000 |
| costs | 0 to 1,000,000 EUR |
| `policy_tuning` grid | at most 25 candidates |
| `policy_tuning` runs | 1 to 50 paths for selection and 1 to 50 fresh paths for evaluation |

## Installation and Usage

Requires Python 3.11+ (for `tomllib`).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[test]"
pytest

python -m inventory_sim --config config/core.toml run-all
# or one step at a time: validate, init-db, import, summary, simulate
```

Step by step, from the repository root:

1. `python -m inventory_sim --config config/core.toml init-db`
2. `python -m inventory_sim --config config/core.toml import`
3. `python -m inventory_sim --config config/core.toml summary`
4. `python -m inventory_sim --config config/core.toml simulate`

To reproduce the demonstration in one step per configuration, run both:

```bash
python -m inventory_sim --config config/core.toml run-all
python -m inventory_sim --config config/policy_tuning.toml run-all
```

The results go to `results/core` and `results/policy_tuning`. The database retains earlier runs, so run ids can differ when a command is repeated.

`summary` and `run-all` also print revenue by category, the best sellers and the saved runs (with units sold, lost sales, revenue and operating result). The best sellers cover the dates given with `--start-date` and `--end-date` (`YYYY-MM-DD`, default all dates; the data covers 2026-01-01 to 2026-03-31), for example `python -m inventory_sim --config config/core.toml --start-date 2026-01-01 --end-date 2026-01-31 summary`. A bad date, or a start date after the end date, is a usage error.

`validate`, `import`, `simulate` and `run-all` check the input CSVs first and write `validation_report.txt` to the configured output directory.

| Exit code | Meaning |
|---|---|
| 0 | success |
| 1 | invalid input data, see `validation_report.txt` |
| 2 | invalid configuration, or a command-line usage error such as a bad date |
| 3 | the database is not initialised or does not hold the input files' data; run `init-db` and `import` |
| 4 | a file could not be read or written |

The policy tuning example outputs were generated with Python 3.13.5 and NumPy 2.1.3; the NumPy version used for a run is recorded in its report. The tests also passed previously on Python 3.11 with NumPy 2.4.6.


## Team Contributions

The project is organised into five technical work areas. The table describes the proposed final allocation of responsibilities; implementation and review contributions already made are recorded separately below. Reporting and project documentation are shared responsibilities. AI use is described in `docs/ai-use-statement.md`.

| Member(s) | Technical work area | Files |
|---|---|---|
| taiki34 | Configuration and Policy Tuning (Extension C) | `config.py`, `config/*.toml`, `extensions/policy_tuning.py` |
| Francesco Serra and gabriele05pv | Input Validation, Database and SQL | `validation.py`, `validation/`, `database.py`, `queries.py`, `schema.sql`, `models.py` |
| Lev | Inventory Policies and Simulation Engine | `policies.py`, `engine.py` |
| didacbustamante4 | Financial Metrics and Application Management | `metrics.py`, `money.py`, `cli.py` |
| Giada Monticelli | Demand Generation, Scenario Management, Machine Learning and Presentation | `demand.py`, `scenarios.py`, `ml_analysis/`, [web presentation](https://github.com/giadam-dev/group-04-presentation), `presentation.ipynb` |

Each work area includes responsibility for its associated tests. The CSV outputs, text report, README and design note are collaborative deliverables; all members contribute to checking and interpreting the results. Giada is responsible for the preparation and implementation of the presentation.

### Project organisation and coordination

Before dividing the implementation, the group held a joint design discussion to establish the simulation conventions, identify the main components and agree on how their outputs would connect. The division of work therefore followed the architecture of the application rather than a simple allocation of individual tasks.

Once the implementation was divided, decisions affecting several modules remained collective. In particular, the group continued to discuss the choice of performance measures, the conditions under which policies could be compared fairly, and the interpretation of the final results. Individual components were reviewed across work areas to check their consistency with the shared design. Reporting and documentation were developed as common deliverables, bringing the different contributions together into a single application and a coherent account of its results.

**Implementation and review contributions**

- **taiki34** implemented configuration loading and validation, Extension C (policy tuning), its tests and related documentation; reviewed input validation.
- **Francesco Serra** implemented input validation and its tests; reviewed database and SQL.
- **gabriele05pv** implemented the SQLite schema, imports, saved runs and SQL summaries and checked the historical summary against reference values; reviewed demand, policies and engine.
- **Lev** implemented Poisson demand, replenishment policies, the simulation engine, money rounding and the CLI, including an independently calculated engine test; reviewed measures.
- **didacbustamante4** implemented financial measures and the scenario runner and tested their consistency; reviewed reports.
- **Giada Monticelli** contributed to reporting and documentation and implemented the supplementary ML surrogate optimisation analysis, including simulation-based dataset generation, Random Forest regression, model validation, surrogate-based policy selection, grid-search benchmarking, fresh-path statistical evaluation and tree-count sensitivity analysis. She also implemented the presentation and reviewed configuration.

**Shared design decisions**

- Policy tuning as the extension, using separate demand paths for selection and evaluation.
- Money as integer cents, with the holding rate required to be a whole number of cents.
- One demand array per scenario, given to both policies.
- On a repeated import the file wins over the stored record, and the simulation stops if the database does not match the input files.
- An order placed on the final day is charged and reported as outstanding, separate from final stock.

The final allocation and contribution record should be confirmed by the group before submission.

## Project Status

The core and the policy tuning extension are implemented and merged into `main`.
