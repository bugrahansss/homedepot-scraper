"""Scrape Home Depot category listings (prices, discounts, ratings, stock) and product pages with Python."""

from .client import HomeDepotScraper, ScrapeError
from .parser import (
    DETAIL_FIELDS,
    PRODUCT_FIELDS,
    PageError,
    apollo_state,
    category_url,
    parse_category,
    parse_product,
    product_url,
)

__version__ = "0.1.0"

__all__ = [
    "HomeDepotScraper",
    "ScrapeError",
    "PageError",
    "DETAIL_FIELDS",
    "PRODUCT_FIELDS",
    "apollo_state",
    "category_url",
    "parse_category",
    "parse_product",
    "product_url",
]
