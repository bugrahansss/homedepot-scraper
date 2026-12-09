# homedepot-scraper

[![PyPI](https://img.shields.io/pypi/v/homedepot-scraper)](https://pypi.org/project/homedepot-scraper/)
[![Python](https://img.shields.io/pypi/pyversions/homedepot-scraper)](https://pypi.org/project/homedepot-scraper/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A Python scraper for [Home Depot](https://www.homedepot.com) product data. Two jobs:

- **Categories:** every product of a `/b/` category URL with price and was-price, percent off, rating and review count, badges, category path, pickup stock at the nearest store, online stock, free shipping and delivery speed.
- **Product pages:** brand, model, UPC, store SKU, price, dollar and percent off with the promotion end date, rating, availability, collection, description and the full specification table.

Output as Python dicts, JSON or CSV.

```bash
pip install homedepot-scraper
```

## Why a plain proxy fails

Home Depot runs Akamai bot protection, and it does not let data-center IP ranges through:

| Request | Result |
| --- | --- |
| Scrape.do, default data-center rotation | 502 `ROTATION_FAILED` after about a minute |
| Scrape.do with `super=true` (residential and mobile IPs) | 200, the full server-rendered page in 2 to 5 seconds |

Pages are fetched through the [Scrape.do](https://scrape.do/?utm_source=github&utm_medium=readme&utm_campaign=homedepot-scraper) API with `super=true`: 10 credits per page, no browser rendering needed. You need a Scrape.do API token; the free plan includes 1,000 credits a month.

## Where the data is

Home Depot pages are React apps backed by Apollo GraphQL, and the server embeds the whole Apollo cache in the HTML as `window.__APOLLO_STATE__`: a flat map of objects that point at each other with `{"__ref": key}`. A category page holds a `searchModel` with the total count, the filter dimensions and 12 products; a product page holds `base-catalog-<itemId>` with prices, specifications and the description. Some field names carry their GraphQL arguments, like `pricing({"storeId":"121"})`, so the scraper matches them by prefix.

## Paging

The server renders 12 products per category page. The `Nao=` parameter sets the offset (0, 12, 24, ...), and robots.txt allows it, so the scraper walks a category 12 products at a time until it reaches the total. Hammer Drills (122 products) took 11 pages. Search pages (`/s/`), quick views and the other paths robots.txt disallows are refused before any request is sent.

## Quick start

```python
from homedepot_scraper import HomeDepotScraper

hd = HomeDepotScraper(token="YOUR_SCRAPEDO_TOKEN")  # or set SCRAPEDO_TOKEN

drills = hd.category("https://www.homedepot.com/b/Tools-Power-Tools-Drills-Hammer-Drills/N-5yc1vZc8wt")
for p in drills[:3]:
    print(p["brand"], p["title"], p["price"], p["original_price"], p["rating"], p["review_count"])

detail = hd.product(drills[0]["item_id"])
print(detail["upc"], detail["promo_end"], detail["specifications"]["Battery Voltage (V)"])
```

### Command line

```bash
export SCRAPEDO_TOKEN=your_token

homedepot-scraper category "https://www.homedepot.com/b/Tools-Power-Tools-Drills-Hammer-Drills/N-5yc1vZc8wt" -f csv -o hammer-drills.csv
homedepot-scraper category "https://www.homedepot.com/b/Tools-Power-Tools-Drills/Milwaukee/N-5yc1vZc27fZzv" --max-products 48 -f csv -o milwaukee.csv
homedepot-scraper product 204279858 -f json
homedepot-scraper product -i hammer-drills.csv --limit 10 -f csv -o details.csv
```

`category` takes any `/b/` URL, including the filters you set on the site (brand, price, battery platform). `product` reads the `url` (or `item_id`) column of the category CSV, so the commands chain. Category landing pages without a product grid (for example the top "Drills" page) raise an error: pick a lower-level category.

### Output

Category row (from the fictional test page in [`tests/fixtures`](tests/fixtures/category_page1.html)):

```json
{
  "item_id": "1000001",
  "brand": "Examplewerk",
  "title": "Example Drill 0",
  "model": "EX-0",
  "price": 99.0,
  "original_price": 129.0,
  "percent_off": 23,
  "rating": 4.5,
  "review_count": 100,
  "badges": "Best Seller",
  "category_path": "Tools > Power Tools > Drills",
  "pickup_store": "Example Town",
  "pickup_quantity": 3,
  "online_quantity": 40,
  "free_shipping": true,
  "delivery": "tomorrow",
  "options": 2,
  "url": "https://www.homedepot.com/p/Examplewerk-EX-0/1000001",
  "image_url": "https://media.example.com/1000001_600.jpg"
}
```

Product page (fictional):

```json
{
  "item_id": "1000001",
  "brand": "Examplewerk",
  "title": "Example Drill 0",
  "model": "EX-0",
  "upc": "000000000001",
  "store_sku": "1000000001",
  "price": 99.0,
  "original_price": 129.0,
  "dollar_off": 30.0,
  "percent_off": 23,
  "promo_end": "01/31/2027",
  "rating": 4.5,
  "review_count": 100,
  "badges": "Top Rated",
  "available_online": true,
  "discontinued": false,
  "category_path": "Tools > Power Tools > Example Drills",
  "collection": "Example Collection",
  "description": "A fictional drill for tests.",
  "specifications": {"Battery Voltage (V)": "20V", "Chuck Size (In.)": "1/2 In."},
  "url": "https://www.homedepot.com/p/Examplewerk-EX-0/1000001",
  "image_url": "https://media.example.com/1000001_600.jpg"
}
```

`pickup_store` and `pickup_quantity` are for the store Home Depot picks for the request's location. Sponsored tiles are skipped unless `include_sponsored=True`.

## Using it responsibly

The scraper only requests category (`/b/`) and product (`/p/`) pages that robots.txt allows, one request per second by default. Read Home Depot's terms of use before any commercial or large-scale use, and keep volumes modest. This is not legal advice.

## Run it at scale with Scrape.do

Every category or product page is one Scrape.do call: residential IPs without running a proxy pool, no Akamai to work around, no browser to host. 1,000 free credits cover about 100 pages, 1,200 products from category pages. [Get 1000 free credits and start scraping with Scrape.do](https://dashboard.scrape.do/sign-up?utm_source=github&utm_medium=readme&utm_campaign=homedepot-scraper).

Also: [Apify actor](https://apify.com/scrapedo/homedepot-scraper) (no code) · [Hugging Face Space](https://huggingface.co/spaces/bugrahans/homedepot-scraper) (demo).

## License

MIT
