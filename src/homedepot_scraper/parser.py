"""Read Home Depot category and product pages.

Home Depot pages are server-rendered React apps backed by an Apollo GraphQL
cache. The whole cache is embedded in the HTML as ``window.__APOLLO_STATE__``:
a flat map of normalized objects that point at each other with ``{"__ref": key}``.
Category pages hold a ``searchModel`` (total count, 12 products per server
render, filter dimensions); product pages hold a ``base-catalog-<itemId>``
product with prices, specifications and description.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

BASE = "https://www.homedepot.com"
PAGE_SIZE = 12  # products per server-rendered category page; Nao steps by 12

# Paths and parameters robots.txt disallows on the pages this package reads.
_BLOCKED_PATH = re.compile(r"^/(s/|p/qv/|l/search/|l/detail/|b/Featured-Products|compare)", re.I)
_BLOCKED_PARTS = ("Ntt-", "Ntk-", "NCNI-5", "SiteMapView", "Navigation?Ns=P_Topseller_Sort")

PRODUCT_FIELDS = [
    "item_id",
    "brand",
    "title",
    "model",
    "price",
    "original_price",
    "percent_off",
    "rating",
    "review_count",
    "badges",
    "category_path",
    "pickup_store",
    "pickup_quantity",
    "online_quantity",
    "free_shipping",
    "delivery",
    "options",
    "url",
    "image_url",
]

DETAIL_FIELDS = [
    "item_id",
    "brand",
    "title",
    "model",
    "upc",
    "store_sku",
    "price",
    "original_price",
    "dollar_off",
    "percent_off",
    "promo_end",
    "rating",
    "review_count",
    "badges",
    "available_online",
    "discontinued",
    "category_path",
    "collection",
    "description",
    "specifications",
    "url",
    "image_url",
]


class PageError(ValueError):
    """The HTML is not a Home Depot page with data (block page, error page)."""


def _check(url: str) -> None:
    p = urlparse(url)
    if _BLOCKED_PATH.match(p.path) or any(x in url for x in _BLOCKED_PARTS):
        raise ValueError(f"Home Depot's robots.txt disallows this URL: {url}")


def category_url(url: str, start: int = 0) -> str:
    """Category URL for the page starting at product ``start`` (``Nao=``)."""
    if not url.startswith("http"):
        url = BASE + ("" if url.startswith("/") else "/") + url
    p = urlparse(url)
    if not p.path.startswith("/b/"):
        raise ValueError(f"Not a Home Depot category URL (/b/...): {url}")
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in ("Nao", "NCNI-5")]
    if start:
        q.append(("Nao", str(start)))
    out = urlunparse(p._replace(query=urlencode(q), fragment=""))
    _check(out)
    return out


def product_url(value) -> str:
    """Product URL from a /p/ URL or a bare item ID."""
    s = str(value).strip()
    if re.fullmatch(r"\d{6,12}", s):
        return f"{BASE}/p/{s}"
    if not s.startswith("http"):
        s = BASE + ("" if s.startswith("/") else "/") + s
    p = urlparse(s)
    if not p.path.startswith("/p/"):
        raise ValueError(f"Not a Home Depot product URL (/p/...): {value}")
    _check(s)
    return urlunparse(p._replace(query="", fragment=""))


def item_id(value) -> str:
    m = re.search(r"(\d{6,12})/?$", urlparse(str(value)).path) or re.fullmatch(r"\s*(\d{6,12})\s*", str(value))
    if not m:
        raise ValueError(f"No item ID in {value}")
    return m.group(1)


def apollo_state(html: str) -> Dict[str, Any]:
    """The ``window.__APOLLO_STATE__`` object of a page."""
    m = re.search(r"window\.__APOLLO_STATE__\s*=\s*", html)
    if not m:
        raise PageError("No __APOLLO_STATE__ on the page (blocked or not a product/category page)")
    obj, _ = json.JSONDecoder().raw_decode(html[m.end():])
    return obj


def _field(obj: Dict, name: str):
    """Value of a field whose cache key may carry arguments, e.g. ``pricing({"storeId":"121"})``."""
    if not isinstance(obj, dict):
        return None
    if name in obj:
        return obj[name]
    for k, v in obj.items():
        if k.startswith(name + "("):
            return v
    return None


def _num(v) -> Optional[float]:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _int(v) -> Optional[int]:
    f = _num(v)
    return int(f) if f is not None else None


def _image(media) -> Optional[str]:
    imgs = (media or {}).get("images") or []
    if not imgs:
        return None
    return (imgs[0].get("url") or "").replace("<SIZE>", "600") or None


def _pct(price, original) -> Optional[int]:
    if price and original and original > price:
        return round((original - price) / original * 100)
    return 0 if price and original else None


def _fulfillment(f) -> Dict[str, Any]:
    out = {"pickup_store": None, "pickup_quantity": None, "online_quantity": None, "free_shipping": None, "delivery": None}
    for opt in (f or {}).get("fulfillmentOptions") or []:
        for svc in opt.get("services") or []:
            loc = (svc.get("locations") or [{}])[0]
            inv = loc.get("inventory") or {}
            if opt.get("type") == "pickup" and out["pickup_store"] is None:
                out["pickup_store"] = loc.get("storeName")
                out["pickup_quantity"] = inv.get("quantity")
            if opt.get("type") == "delivery" and svc.get("type") == "sth":
                out["online_quantity"] = inv.get("quantity")
                out["free_shipping"] = svc.get("hasFreeShipping")
                out["delivery"] = svc.get("deliveryTimeline")
    return out


def parse_product_tile(p: Dict) -> Dict[str, Any]:
    ident = p.get("identifiers") or {}
    pricing = _field(p, "pricing") or {}
    rr = ((p.get("reviews") or {}).get("ratingsReviews")) or {}
    info = p.get("info") or {}
    price, original = _num(pricing.get("value")), _num(pricing.get("original"))
    row = {
        "item_id": p.get("itemId") or ident.get("itemId"),
        "brand": ident.get("brandName"),
        "title": ident.get("productLabel"),
        "model": ident.get("modelNumber"),
        "price": price,
        "original_price": original,
        "percent_off": _pct(price, original),
        "rating": round(_num(rr.get("averageRating")), 2) if _num(rr.get("averageRating")) is not None else None,
        "review_count": _int(rr.get("totalReviews")),
        "badges": " | ".join(b.get("label") or b.get("name") or "" for b in (_field(p, "badges") or []) if b),
        "category_path": " > ".join(info.get("categoryHierarchy") or []),
        "options": info.get("totalNumberOfOptions"),
        "url": BASE + ident["canonicalUrl"] if ident.get("canonicalUrl") else f"{BASE}/p/{p.get('itemId')}",
        "image_url": _image(p.get("media")),
        "sponsored": bool(info.get("isSponsored")),
    }
    row.update(_fulfillment(_field(p, "fulfillment")))
    return row


def _search_model(state: Dict) -> Dict:
    rq = state.get("ROOT_QUERY") or {}
    best = None
    for k, v in rq.items():
        if not k.startswith("searchModel("):
            continue
        if isinstance(v, dict) and "__ref" in v:
            v = state.get(v["__ref"]) or {}
        if any(x.startswith("products") for x in v):
            if best is None or (v.get("searchReport") or {}).get("totalProducts"):
                best = v
    if best is None:
        raise PageError("No product list on the page (is this a category landing page? try a lower-level category)")
    return best


def parse_category(html: str) -> Dict[str, Any]:
    """One server-rendered category page: up to 12 products, the total and the filters."""
    state = apollo_state(html)
    sm = _search_model(state)
    report = sm.get("searchReport") or {}
    refs = next(v for k, v in sm.items() if k.startswith("products"))
    products = []
    for r in refs or []:
        p = state.get(r["__ref"]) if isinstance(r, dict) and "__ref" in r else r
        if isinstance(p, dict):
            products.append(parse_product_tile(p))
    crumbs = ((sm.get("taxonomy") or {}).get("breadCrumbs")) or []
    dims = []
    for d in sm.get("dimensions") or []:
        refs_ = d.get("refinements") or []
        dims.append({"name": d.get("label"), "values": [{"label": x.get("label"), "count": _int(x.get("recordCount")), "url": x.get("url")} for x in refs_ if isinstance(x, dict)]})
    return {
        "title": crumbs[-1]["label"] if crumbs else None,
        "category_path": " > ".join(c.get("label") for c in crumbs if c.get("label")),
        "total_products": _int(report.get("totalProducts")),
        "start_index": _int(report.get("startIndex")) or 0,
        "page_size": _int(report.get("pageSize")) or PAGE_SIZE,
        "products": products,
        "filters": dims,
    }


def parse_product(html: str, item: Optional[str] = None) -> Dict[str, Any]:
    """A product page: price and promotion, rating, specifications, description."""
    state = apollo_state(html)
    p = state.get(f"base-catalog-{item}") if item else None
    if p is None:
        p = next((v for k, v in state.items() if k.startswith("base-catalog-") and (v or {}).get("identifiers")), None)
    if not p or not (p.get("identifiers") or {}).get("productLabel"):
        raise PageError("No product data on the page")
    ident = p.get("identifiers") or {}
    pricing = _field(p, "pricing") or {}
    promo = pricing.get("promotion") or {}
    rr = ((p.get("reviews") or {}).get("ratingsReviews")) or {}
    avail = p.get("availabilityType") or {}
    details = p.get("details") or {}
    crumbs = ((p.get("taxonomy") or {}).get("breadCrumbs")) or []
    specs = {}
    for g in p.get("specificationGroup") or []:
        for s in g.get("specifications") or []:
            if s.get("specName"):
                specs.setdefault(s["specName"], s.get("specValue"))
    price, original = _num(pricing.get("value")), _num(pricing.get("original"))
    return {
        "item_id": p.get("itemId"),
        "brand": ident.get("brandName"),
        "title": ident.get("productLabel"),
        "model": ident.get("modelNumber"),
        "upc": ident.get("upc"),
        "store_sku": ident.get("storeSkuNumber"),
        "price": price,
        "original_price": original,
        "dollar_off": _num(promo.get("dollarOff")),
        "percent_off": _int(promo.get("percentageOff")) if promo.get("percentageOff") is not None else _pct(price, original),
        "promo_end": ((promo.get("dates") or {}).get("end")),
        "rating": round(_num(rr.get("averageRating")), 2) if _num(rr.get("averageRating")) is not None else None,
        "review_count": _int(rr.get("totalReviews")),
        "badges": " | ".join(b.get("label") or b.get("name") or "" for b in (_field(p, "badges") or []) if b),
        "available_online": avail.get("buyable"),
        "discontinued": avail.get("discontinued"),
        "category_path": " > ".join(c.get("label") for c in crumbs if c.get("label")),
        "collection": ((details.get("collection") or {}).get("name")),
        "description": details.get("description"),
        "specifications": specs,
        "url": BASE + ident["canonicalUrl"] if ident.get("canonicalUrl") else f"{BASE}/p/{p.get('itemId')}",
        "image_url": _image(p.get("media")),
    }
