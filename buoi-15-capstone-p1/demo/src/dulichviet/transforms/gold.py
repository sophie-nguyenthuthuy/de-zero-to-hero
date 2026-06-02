"""Lớp GOLD: các mart KPI phục vụ phân tích.

Mart được tính bằng DuckDB SQL (file trong sql/) chạy trên silver parquet,
nhưng cũng có các hàm thuần pandas tương đương để test KPI assert chính xác
mà không phụ thuộc DuckDB. warehouse.py là nơi chạy SQL thực tế.

Các KPI:
  - gmv_by_destination_month : tổng GMV (chỉ booking confirmed) theo điểm đến/tháng
  - occupancy_by_item        : số đêm bán / sức chứa (proxy occupancy)
  - aov                      : average order value (GMV / số booking confirmed)
  - review_sentiment         : phân bố sentiment
  - top_tours                : tour theo doanh thu
  - customer_cohort          : số khách theo tháng đăng ký + GMV cohort
"""

from __future__ import annotations

import pandas as pd

CONFIRMED = "confirmed"


def gmv_by_destination_month(bookings: pd.DataFrame) -> pd.DataFrame:
    df = bookings[bookings["status"] == CONFIRMED]
    g = (
        df.groupby(["destination", "booked_month"], as_index=False)["amount_vnd"]
        .sum()
        .rename(columns={"amount_vnd": "gmv_vnd"})
    )
    return g.sort_values(["destination", "booked_month"]).reset_index(drop=True)


def aov(bookings: pd.DataFrame) -> float:
    df = bookings[bookings["status"] == CONFIRMED]
    if len(df) == 0:
        return 0.0
    return round(df["amount_vnd"].sum() / len(df), 2)


def occupancy_by_item(bookings: pd.DataFrame, inventory: pd.DataFrame) -> pd.DataFrame:
    """Proxy occupancy = tổng số đêm đã đặt / capacity (item hiện hành)."""
    df = bookings[bookings["status"] == CONFIRMED].copy()
    # khớp booking với item: hotel_id hoặc tour_id
    df["item_id"] = df["hotel_id"].fillna(df["tour_id"])
    nights = (
        df.groupby("item_id", as_index=False)["nights"]
        .sum()
        .rename(columns={"nights": "nights_sold"})
    )
    inv_cur = inventory[inventory["is_current"]][["item_id", "name", "destination", "capacity"]]
    m = inv_cur.merge(nights, on="item_id", how="left")
    m["nights_sold"] = m["nights_sold"].fillna(0).astype(int)
    m["occupancy_pct"] = (m["nights_sold"] / m["capacity"] * 100).round(2)
    return m.sort_values("item_id").reset_index(drop=True)


def review_sentiment(reviews: pd.DataFrame) -> pd.DataFrame:
    g = reviews.groupby("sentiment", as_index=False).size().rename(columns={"size": "n_reviews"})
    return g.sort_values("sentiment").reset_index(drop=True)


def top_tours(bookings: pd.DataFrame, inventory: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    df = bookings[(bookings["status"] == CONFIRMED) & (bookings["product_type"] == "tour")].copy()
    rev = (
        df.groupby("tour_id", as_index=False)["amount_vnd"]
        .sum()
        .rename(columns={"amount_vnd": "revenue_vnd", "tour_id": "item_id"})
    )
    inv = inventory[inventory["is_current"]][["item_id", "name", "destination"]]
    m = rev.merge(inv, on="item_id", how="left")
    return m.sort_values("revenue_vnd", ascending=False).head(limit).reset_index(drop=True)


def customer_cohort(bookings: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    df = bookings[bookings["status"] == CONFIRMED]
    gmv = df.groupby("customer_id", as_index=False)["amount_vnd"].sum()
    m = customers.merge(gmv, on="customer_id", how="left")
    m["amount_vnd"] = m["amount_vnd"].fillna(0).astype(int)
    coh = m.groupby("signup_month", as_index=False).agg(
        n_customers=("customer_id", "nunique"), gmv_vnd=("amount_vnd", "sum")
    )
    return coh.sort_values("signup_month").reset_index(drop=True)
