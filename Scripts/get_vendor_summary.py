import pandas as pd
import logging
import os
from ingestion_db import ingest_db, engine   # ✅ use engine from ingestion_db

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# ---------------------- Logging Setup ----------------------
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)

# Remove existing handlers (important if basicConfig was used earlier)
for handler in logger.handlers[:]:
    logger.removeHandler(handler)

# File handler
file_handler = logging.FileHandler("logs/get_vendor_summary.log", mode="a")
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))

# Console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(logging.Formatter("%(levelname)s - %(message)s"))

# Add handlers
logger.addHandler(file_handler)
logger.addHandler(console_handler)
# -----------------------------------------------------------


def create_vendor_summary(engine):
    '''Merge tables to generate vendor summary with enriched columns'''
    query = """
    WITH FreightSummary AS (
        SELECT
            vendorNumber,
            SUM(Freight) AS TotalFreightCost
        FROM vendor_invoice
        GROUP BY vendorNumber
    ),
    
    PurchaseSummary AS (
        SELECT
            p.VendorNumber,
            p.VendorName,
            p.Brand,
            p.Description,
            p.PurchasePrice,
            pp.volume,
            pp.Price AS ActualPrice,
            SUM(p.Quantity) AS TotalPurchaseQuantity,
            SUM(p.Dollars) AS TotalPurchaseDollars
        FROM purchases p
        JOIN purchase_prices pp
            ON p.Brand = pp.Brand
        WHERE p.PurchasePrice > 0
        GROUP BY p.VendorNumber, p.VendorName, p.Brand, p.Description, p.PurchasePrice, pp.Price, pp.volume
    ),
    
    SalesSummary AS (
        SELECT
            VendorNo,
            Brand,
            SUM(SalesQuantity) AS TotalSalesQuantity,
            SUM(SalesDollars) AS TotalSalesDollars,
            SUM(SalesPrice) AS TotalSalesPrice,
            SUM(ExciseTax) AS TotalExciseTax
        FROM sales
        GROUP BY VendorNo, Brand
    )
    
    SELECT
        ps.VendorNumber,
        ps.VendorName,
        ps.Brand,
        ps.Description,
        ps.PurchasePrice,
        ps.ActualPrice,
        ps.volume,
        ps.TotalPurchaseQuantity,
        ps.TotalPurchaseDollars,
        ss.TotalSalesQuantity,
        ss.TotalSalesDollars,
        ss.TotalSalesPrice,
        ss.TotalExciseTax,
        fs.TotalFreightCost
    FROM PurchaseSummary ps
    LEFT JOIN SalesSummary ss
        ON ps.VendorNumber = ss.VendorNo AND ps.Brand = ss.Brand
    LEFT JOIN FreightSummary fs
        ON ps.VendorNumber = fs.VendorNumber
    ORDER BY ps.TotalPurchaseDollars DESC
    """
    return pd.read_sql_query(query, engine)


def clean_data(df):
    '''Clean and enrich the vendor summary DataFrame'''
    df['volume'] = df['volume'].astype(float)
    df.fillna(0, inplace=True)
    df['VendorName'] = df['VendorName'].str.strip()
    df['Description'] = df['Description'].str.strip()

    # Derived metrics
    df['GrossProfit'] = df['TotalSalesDollars'] - df['TotalPurchaseDollars']
    df['ProfitMargin'] = df['GrossProfit'] / df['TotalSalesDollars'] * 100
    df['StockTurnover'] = df['TotalSalesQuantity'] / df['TotalPurchaseQuantity']
    df['SalestoPurchaseRatio'] = df['TotalSalesDollars'] / df['TotalPurchaseDollars']

    return df


# ---------------------- Main Execution ----------------------
if __name__ == '__main__':
    logger.info("Connected to database (SQLAlchemy engine)")

    logger.info("Creating vendor sales summary table...")
    summary_df = create_vendor_summary(engine)
    logger.debug(f"Vendor summary preview:\n{summary_df.head()}")

    logger.info("Cleaning the data...")
    clean_df = clean_data(summary_df)
    logger.debug(f"Cleaned data preview:\n{clean_df.head()}")

    logger.info("Ingesting data into 'vendor_sales_summary' table...")
    ingest_db(clean_df, 'vendor_sales_summary', engine)
    logger.info("✅ Completed ingestion successfully")
