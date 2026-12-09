import os

import pytest

from homedepot_scraper import HomeDepotScraper, PageError, category_url, parse_category, parse_product, product_url
from homedepot_scraper.client import ScrapeError

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def load(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as handle:
        return handle.read()


def test_category_url_paging_and_robots():
    base = "https://www.homedepot.com/b/Tools-Power-Tools-Drills-Hammer-Drills/N-5yc1vZc8wt"
    assert category_url(base) == base
    assert category_url(base + "?Nao=48", 12) == base + "?Nao=12"
    assert category_url("/b/Tools/Milwaukee/N-5yc1vZc27fZzv?NCNI-5") == "https://www.homedepot.com/b/Tools/Milwaukee/N-5yc1vZc27fZzv"
    with pytest.raises(ValueError):
        category_url("https://www.homedepot.com/s/drill")
    with pytest.raises(ValueError):
        category_url("https://www.homedepot.com/b/Featured-Products/N-5yc1v")


def test_product_url():
    assert product_url("204279858") == "https://www.homedepot.com/p/204279858"
    assert product_url("https://www.homedepot.com/p/DEWALT-Drill/204279858?MERCH=REC") == "https://www.homedepot.com/p/DEWALT-Drill/204279858"
    with pytest.raises(ValueError):
        product_url("https://www.homedepot.com/p/qv/204279858")


def test_parse_category():
    page = parse_category(load("category_page1.html"))
    assert page["total_products"] == 14 and page["page_size"] == 12 and page["start_index"] == 0
    assert page["category_path"] == "Tools > Power Tools > Example Drills"
    first = page["products"][0]
    assert first["brand"] == "Examplewerk" and first["price"] == 99.0 and first["original_price"] == 129.0
    assert first["percent_off"] == 23 and first["rating"] == 4.5 and first["review_count"] == 100
    assert first["pickup_store"] == "Example Town" and first["pickup_quantity"] == 3
    assert first["online_quantity"] == 40 and first["free_shipping"] is True and first["delivery"] == "tomorrow"
    assert first["url"] == "https://www.homedepot.com/p/Examplewerk-EX-0/1000001"
    assert first["image_url"] == "https://media.example.com/1000001_600.jpg"
    assert first["badges"] == "Best Seller"
    assert page["products"][11]["sponsored"] is True
    assert page["filters"][0]["name"] == "Brand" and page["filters"][0]["values"][1]["count"] == 5


def test_parse_product():
    d = parse_product(load("product_page.html"))
    assert d["brand"] == "Examplewerk" and d["upc"] == "000000000001"
    assert (d["price"], d["original_price"], d["dollar_off"], d["percent_off"]) == (99.0, 129.0, 30.0, 23)
    assert d["promo_end"] == "01/31/2027" and d["available_online"] is True
    assert d["specifications"] == {"Battery Voltage (V)": "20V", "Chuck Size (In.)": "1/2 In."}
    assert d["collection"] == "Example Collection" and d["badges"] == "Top Rated"


def test_blocked_page_raises():
    with pytest.raises(PageError):
        parse_category(load("blocked_page.html"))
    with pytest.raises(PageError):
        parse_product(load("blocked_page.html"))


class FakeScraper(HomeDepotScraper):
    def __init__(self, pages):
        super().__init__(token="test", delay=0)
        self.pages = pages
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        self.requests += 1
        name = self.pages.get("Nao=12" if "Nao=12" in url else "first")
        if not name:
            raise ScrapeError("not found", 404)
        return load(name)


def test_iter_category_pages_dedups_and_skips_sponsored():
    s = FakeScraper({"first": "category_page1.html", "Nao=12": "category_page2.html"})
    rows = s.category("https://www.homedepot.com/b/Example-Drills/N-5yc1vZtest")
    assert [r["item_id"] for r in rows][-1] == "1000012"
    assert len(rows) == 12  # 11 organic + 1 new on page 2; the repeat and the sponsored tile are dropped
    assert s.calls[1].endswith("?Nao=12") and len(s.calls) == 2


def test_max_products():
    s = FakeScraper({"first": "category_page1.html"})
    assert len(s.category("https://www.homedepot.com/b/Example-Drills/N-5yc1vZtest", max_products=5)) == 5
    assert len(s.calls) == 1


def test_super_param_is_sent():
    class Resp:
        status_code = 200
        content = b"ok"

    class Sess:
        def get(self, url, params, timeout):
            self.params = params
            return Resp()

    sess = Sess()
    s = HomeDepotScraper(token="t", delay=0, session=sess)
    assert s.fetch("https://www.homedepot.com/p/1") == "ok"
    assert sess.params["super"] == "true"


def test_token_required(monkeypatch):
    monkeypatch.delenv("SCRAPEDO_TOKEN", raising=False)
    with pytest.raises(ValueError):
        HomeDepotScraper()
