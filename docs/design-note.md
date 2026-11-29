# Design Note

Small Business Inventory and Profitability Simulator, with the promotion experiment (extension A).

## Architecture

The application is a command-line program. Each module has one job, and only `cli.py` connects them, so every calculation can be tested without files, a database or the command line.

| Module | Responsibility |
|---|---|
| `config.py` | Read the TOML file, validate every key and value, resolve paths against the file's directory |
| `validation.py` | Read and check the two CSV files, collecting every problem with its file and row |
| `models.py` | Shared records: `Product`, `SaleRecord` and the row types passed to and from the database |
| `money.py` | Conversion between decimal text and integer cents, rounding and formatting |
| `database.py`, `schema.sql` | SQLite connection, schema, imports and saved runs |
| `queries.py` | The SQL summaries and the history used to estimate demand |
| `demand.py` | Mean daily demand and the Poisson demand array |
| `policies.py` | The replenishment policy classes |
| `engine.py` | The daily simulation loop |
| `metrics.py` | Financial and operational measures |
| `extensions/promotion.py` | Promotion demand, promotion prices and the promotion checks |
| `scenarios.py` | Runs every scenario and policy combination from one configuration |
| `reporting.py` | Writes the CSV files and the text reports |
| `cli.py` | Commands, exit codes and the order of the steps |

Data flows one way: configuration and CSV files are validated, imported into SQLite, summarised with SQL, turned into a demand array with NumPy, simulated, measured, saved back to SQLite and written to the output files.

### One design decision: scenarios are pure

`scenarios.run_scenarios` takes the configuration, the products and the demand means and returns every run in memory. It does not touch the database or the file system. This keeps the comparison honest and easy to test: the baseline demand array is generated once and handed to both policies, and the promotion demand is derived once from that same array and handed to both policies again. Any difference between two policies in the same scenario therefore comes from the policy, and any difference between the baseline and the promotion comes from the promotion.

## Inheritance

`ReplenishmentPolicy` is the base class. It stores the threshold and provides `needs_order`, which is true when stock is strictly below the threshold. Its own `order_quantity` never orders; each subclass calls `super().__init__` for the shared threshold and overrides `params` and `order_quantity`. The two subclasses differ only in how much they order:

- `FixedQuantityPolicy` orders a fixed quantity.
- `OrderUpToPolicy` orders the difference between a target and the current stock.

The engine receives a list of policies and calls `order_quantity(stock)` on each. It never checks which subclass it has, so there is one simulation loop for both policies and a third policy would need no change to the engine.

## Data types

- **Dictionaries** hold records looked up by key: the validated products by `product_id`, and the measures of a run by `product_id` plus one entry for the whole shop.
- **Sets** are used where only uniqueness matters: the product ids and the product-date pairs already seen, to detect duplicates, and the dates each product has, to detect missing days.
- **Lists** hold ordered collections that are built up: validation issues, sales records, daily result rows and runs.
- **Tuples** hold fixed constants such as the required column names.
- **Named tuples** (`collections.namedtuple`) hold values that must not change after validation, and let code refer to `row.units_sold` instead of a position: products, sale records, database rows, measures and every configuration section.
- **Classes** hold state that changes or has behaviour: the validation result collects issues, a scenario run receives its run id when it is saved, and the policies decide orders.
- **NumPy arrays** shaped (days, products) hold demand and every simulated quantity, so sales, stock and costs for all products are computed at once.

## Money

Every money amount is an integer number of cents. Text amounts are converted with `Decimal` and rounded half up, so `1.235` becomes `1.24` and no binary floating-point error can enter a total. The holding cost per unit per day and the fixed order cost must themselves be whole numbers of cents; a holding rate such as `0.015` is rejected instead of rounded, because rounding it would change the cost by a third. Only averages, such as mean daily demand and the fulfilment rate, are floating-point values.

## Database structure

Four related tables, created by `schema.sql`:

| Table | Primary key | Relations and constraints |
|---|---|---|
| `products` | `product_id` | Costs and prices positive, stock non-negative |
| `historical_sales` | (`sale_date`, `product_id`) | `product_id` references `products`; units non-negative |
| `simulation_runs` | `run_id` | Stores scenario, policy name and parameters, seed, days, creation time and the effective configuration as JSON |
| `daily_results` | (`run_id`, `day`, `product_id`) | References `simulation_runs` and `products`; one row per run, day and product |

Foreign keys are switched on for every connection. Each command step runs in one transaction, which is committed on success and discarded on any error. All values are passed as query parameters.

A repeated import is safe because the import replaces the stored sales: inside one transaction it deletes the stored sales and inserts the rows of the file, so the file always wins over a stored record and nothing is duplicated. If an insert fails, the transaction is discarded and the old rows stay. The composite primary key on `historical_sales` rejects a repeated product and date. Products are updated in place and never deleted, because saved runs refer to them. Before simulating, the program checks that the stored products and sales quantities equal the validated input files and stops if they do not.

Each `simulate` adds new runs, so earlier runs stay in the database and every run keeps its own `run_id`, which also appears in the output files.

## Modelling assumptions

- Historical sales equal historical demand, because the shop had no shortages in that period.
- Daily demand for each product is an independent Poisson count whose mean is the product's historical daily average. A Poisson count is a non-negative whole number that varies around an average, which suits units sold per day.
- Each day follows the same order: receive yesterday's order, sell the smaller of demand and available stock, lose the unmet demand, charge holding cost on the stock left, then place the order for the next morning.
- Unmet demand is lost and is not carried over.
- The fixed order cost is charged once for each product order with a positive quantity.
- An order placed on the final day is charged and reported as outstanding. It is not part of the final stock.
- Cost of goods sold counts only units sold. Unsold stock is reported separately at purchase cost.
- Prices and purchase costs are constant, except the promoted prices during the promotion.

### Promotion

During the configured days the listed products are sold at a discount, rounded half up to whole cents, and their demand is scaled by the configured multiplier. The promotion demand starts from the baseline array. Extra demand is added from a second random stream with mean (multiplier − 1) × the daily mean, so promoted demand is never below the baseline demand of the same day and product. The multiplier must be at least 1. Every other day and product keeps exactly its baseline demand. The multiplier is an assumption set in the configuration, not an effect estimated from data.

## Limitations

- The results come from one seeded demand path, so they show one possible outcome and do not measure uncertainty.
- Demand has no trend, no seasonality and no correlation between products.
- Supply is unlimited and every order arrives after exactly one day.
- Both policies use the same threshold and quantity for every product, although the products sell at very different rates.
- The model reports an operating result, not cash flow: money tied up in stock is shown but not charged.
- The catalogue can grow or change but not shrink: a product removed from `products.csv` stays in the database, `simulate` then stops with exit code 3, and the database file has to be deleted.
- `run-all` runs import, summary and simulate as three separate transactions. If a later step fails, the earlier steps stay committed and their output files stay written.
