"""Transformações em pandas: join transactions x products e flatten do media_performance."""
import logging
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

FINAL_COLUMNS = [
    "transaction_id", "date", "user_city", "user_state",
    "SKU", "description", "color", "product_price", "quantity",
]


def transactions_to_df(transactions: dict[str, Any]) -> pd.DataFrame:
    """Dict indexado por transaction_id -> uma linha por transação."""
    rows = [
        {
            "transaction_id": tid,
            "date": payload.get("date"),
            "user_city": payload.get("user_data", {}).get("city"),
            "user_state": payload.get("user_data", {}).get("state"),
        }
        for tid, payload in transactions.items()
    ]
    return pd.DataFrame(rows, columns=["transaction_id", "date", "user_city", "user_state"])


def products_to_df(products: list[dict[str, Any]]) -> pd.DataFrame:
    """Explode a lista aninhada em uma linha por produto."""
    rows = [
        {"transaction_id": entry["transaction_id"], **item}
        for entry in products
        for item in entry.get("products", [])
    ]
    df = pd.DataFrame(rows, columns=["transaction_id", "SKU", "description", "color",
                                     "product_price", "quantity"])
    df["product_price"] = pd.to_numeric(df["product_price"], errors="raise")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="raise").astype("int64")
    return df


def format_date(series: pd.Series) -> pd.Series:
    # format="mixed" aceita data pura e ISO com horário; saída padronizada em DD/MM/AAAA.
    return pd.to_datetime(series, format="mixed").dt.strftime("%d/%m/%Y")


def join_transactions_products(transactions: dict[str, Any],
                               products: list[dict[str, Any]]) -> pd.DataFrame:
    """Uma linha por produto. Base no products para não perder item sem transação."""
    trx = transactions_to_df(transactions)
    prd = products_to_df(products)
    # many_to_one: transaction_id repetido em transactions quebra em vez de duplicar produto.
    # indicator gera a coluna _merge, usada para contar produtos sem transação.
    merged = prd.merge(trx, on="transaction_id", how="left", validate="many_to_one",
                       indicator=True)
    _log_orphans(merged, trx, prd)
    merged["date"] = format_date(merged["date"])
    return merged[FINAL_COLUMNS].sort_values(["transaction_id", "SKU"], ignore_index=True)


def _log_orphans(merged: pd.DataFrame, trx: pd.DataFrame, prd: pd.DataFrame) -> None:
    no_trx = int((merged["_merge"] == "left_only").sum())
    no_products = int((~trx["transaction_id"].isin(prd["transaction_id"])).sum())
    if no_trx:
        logger.warning("%d produtos sem transação correspondente", no_trx)
    if no_products:
        logger.warning("%d transações sem produtos", no_products)


MEDIA_METRICS = ["clicks", "impressions", "cost"]


def media_performance_to_df(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Realizado de mídia como veio da API, com métricas numéricas e data ISO."""
    df = pd.DataFrame.from_records(records)
    df["date"] = pd.to_datetime(df["date"], format="mixed").dt.strftime("%Y-%m-%d")
    df[MEDIA_METRICS] = df[MEDIA_METRICS].apply(pd.to_numeric, errors="raise")
    return df
