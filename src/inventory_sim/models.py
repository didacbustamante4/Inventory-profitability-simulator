from collections import namedtuple

MAX_UNITS = 1_000_000
SHOP_KEY = "SHOP"

# A row of products.csv, with money in integer cents.
Product = namedtuple("Product", ["product_id", "name", "category", "purchase_cost_cents",
                                 "selling_price_cents", "initial_stock"])

# A row of historical_sales.csv; sale_date is a datetime.date.
SaleRecord = namedtuple("SaleRecord", ["sale_date", "product_id", "units_sold"])

# A row of daily_results for one day and product, without its run_id.
DailyResultRow = namedtuple("DailyResultRow", [
    "day", "product_id", "opening_stock", "arrivals", "demand", "units_sold", "lost_sales",
    "closing_stock", "order_quantity", "revenue_cents", "cogs_cents", "holding_cost_cents",
    "ordering_cost_cents"])

# Historical units sold and revenue of one product.
ProductSalesRow = namedtuple("ProductSalesRow", ["product_id", "days", "units_sold",
                                                 "mean_daily_units", "revenue_cents",
                                                 "cogs_cents"])

# Historical revenue of one category.
CategoryRevenueRow = namedtuple("CategoryRevenueRow", ["category", "revenue_cents"])

# Units sold of one product in a date range.
BestSellerRow = namedtuple("BestSellerRow", ["product_id", "name", "units_sold"])

# One saved simulation run with its headline totals.
RunSummaryRow = namedtuple("RunSummaryRow", ["run_id", "scenario", "policy_name", "seed", "days",
                                             "units_sold", "lost_sales", "revenue_cents",
                                             "operating_result_cents"])
