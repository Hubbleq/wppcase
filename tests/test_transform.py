import pandas as pd

from src.transform import FINAL_COLUMNS, format_date, join_transactions_products

TRANSACTIONS = {
    "t1": {"date": "2026-11-01", "user_data": {"city": "Curitiba", "state": "PR", "email": "x"}},
    "t2": {"date": "2026-11-02", "user_data": {"city": "Santos", "state": "SP"}},
}
PRODUCTS = [
    {"transaction_id": "t1", "products": [
        {"SKU": "a", "description": "A", "color": "red", "product_price": "10.5", "quantity": 1},
        {"SKU": "b", "description": "B", "color": "blue", "product_price": "2", "quantity": 3},
    ]},
    {"transaction_id": "t2", "products": [
        {"SKU": "c", "description": "C", "color": "black", "product_price": "7", "quantity": 2},
    ]},
]


def test_one_row_per_product_with_final_columns() -> None:
    df = join_transactions_products(TRANSACTIONS, PRODUCTS)
    assert list(df.columns) == FINAL_COLUMNS
    assert len(df) == 3
    assert df.loc[df["SKU"] == "b", "user_city"].item() == "Curitiba"


def test_totals_are_preserved() -> None:
    df = join_transactions_products(TRANSACTIONS, PRODUCTS)
    assert df["quantity"].sum() == 6
    # 10.5*1 + 2*3 + 7*2
    assert (df["product_price"] * df["quantity"]).sum() == 30.5


def test_dates_in_dd_mm_yyyy() -> None:
    df = join_transactions_products(TRANSACTIONS, PRODUCTS)
    assert set(df["date"]) == {"01/11/2026", "02/11/2026"}


def test_format_date_accepts_iso_with_time() -> None:
    assert format_date(pd.Series(["2026-11-05T13:00:00"])).item() == "05/11/2026"


def test_product_without_transaction_is_kept() -> None:
    orphan = PRODUCTS + [{"transaction_id": "t9", "products": [
        {"SKU": "z", "description": "Z", "color": "x", "product_price": "1", "quantity": 1}]}]
    df = join_transactions_products(TRANSACTIONS, orphan)
    assert len(df) == 4
    assert df.loc[df["SKU"] == "z", "user_city"].isna().item()
