import math
import os as operating_system
from typing import List, Optional


def shipping_cost(country, weight, express, member, coupon):
    cost = 5.0
    if country == "US":
        cost += 0
    elif country == "CA":
        cost += 3
    elif country in ("GB", "DE", "FR"):
        cost += 7
    else:
        cost += 12
    if weight > 20:
        cost += 10
    elif weight > 5:
        cost += 4
    if express and weight < 30:
        cost *= 2
    if member:
        cost *= 0.9
    if coupon == "FREESHIP" or coupon == "VIP":
        cost = 0
    return round(cost, 2)


def cheapest(prices: List[float]) -> float:
    return min(prices)
