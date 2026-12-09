"""Fetch Home Depot pages through the Scrape.do API.

Home Depot runs Akamai bot protection, and data-center IP ranges do not get
through: Scrape.do's default data-center rotation fails on it. With
``super=true`` (residential and mobile IPs) the full server-rendered page comes
back in 2 to 5 seconds for 10 credits, with the Apollo cache that holds the
data already in the HTML: no browser rendering needed.
"""

from __future__ import annotations

import os
import time
from typing import Dict, Iterator, List, Optional

import requests

from .parser import PAGE_SIZE, PageError, category_url, item_id, parse_category, parse_product, product_url

API_URL = "https://api.scrape.do/"
TOKEN_ENV = "SCRAPEDO_TOKEN"


class ScrapeError(RuntimeError):
    """Raised when a page cannot be fetched."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class HomeDepotScraper:
    """Category and product pages from homedepot.com.

    >>> hd = HomeDepotScraper(token="YOUR_SCRAPEDO_TOKEN")
    >>> drills = hd.category("https://www.homedepot.com/b/Tools-Power-Tools-Drills-Hammer-Drills/N-5yc1vZc8wt", max_products=48)
    >>> detail = hd.product(drills[0]["item_id"])
    """

    def __init__(
        self,
        token: Optional[str] = None,
        delay: float = 1.0,
        timeout: float = 120.0,
        retries: int = 2,
        session: Optional[requests.Session] = None,
    ):
        self.token = token or os.environ.get(TOKEN_ENV, "")
        if not self.token:
            raise ValueError(f"A Scrape.do API token is required. Pass token=... or set {TOKEN_ENV}.")
        self.delay = max(0.0, delay)
        self.timeout = timeout
        self.retries = max(0, retries)
        self.session = session or requests.Session()
        self.requests = 0
        self._last = 0.0

    def fetch(self, url: str) -> str:
        """HTML of ``url`` through Scrape.do residential IPs. Anything but a 200 is an error."""
        params = {"token": self.token, "url": url, "super": "true"}
        last_error: Optional[ScrapeError] = None
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if self._last and wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            self.requests += 1
            try:
                response = self.session.get(API_URL, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = ScrapeError(f"Request failed: {exc}")
            else:
                if response.status_code == 200 and response.content:
                    return response.content.decode("utf-8", errors="replace")
                last_error = ScrapeError(f"Request failed with status {response.status_code}", response.status_code)
                if 400 <= response.status_code < 500 and response.status_code != 429:
                    break
            if attempt < self.retries:
                time.sleep(2 * (attempt + 1))
        assert last_error is not None
        raise last_error

    def category_page(self, url: str, start: int = 0) -> Dict:
        """One page: 12 products from ``start``, the total count and the filters."""
        return parse_category(self.fetch(category_url(url, start)))

    def iter_category(self, url: str, max_products: int = 0, max_pages: int = 20, include_sponsored: bool = False) -> Iterator[Dict]:
        """Products of a category, page by page (12 per page, ``Nao=`` offset)."""
        seen = set()
        count = 0
        start = 0
        total = None
        for _ in range(max(1, max_pages)):
            page = self.category_page(url, start)
            if total is None:
                total = page["total_products"] or 0
            if not page["products"]:
                break
            for row in page["products"]:
                if row["sponsored"] and not include_sponsored:
                    continue
                if row["item_id"] in seen:
                    continue
                seen.add(row["item_id"])
                yield row
                count += 1
                if max_products and count >= max_products:
                    return
            start += page["page_size"] or PAGE_SIZE
            if start >= total:
                break

    def category(self, url: str, **kwargs) -> List[Dict]:
        return list(self.iter_category(url, **kwargs))

    def product(self, url_or_id) -> Dict:
        """One product page: price, promotion, rating, specifications, description."""
        url = product_url(url_or_id)
        last: Optional[Exception] = None
        for _ in range(2):  # an occasional render comes back without the product cache; one retry
            try:
                return parse_product(self.fetch(url), item_id(url))
            except PageError as exc:
                last = exc
        raise last
