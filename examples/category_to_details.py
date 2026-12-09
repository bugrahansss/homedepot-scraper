"""Read a category, then open the five most-reviewed products for their specifications.

    SCRAPEDO_TOKEN=... python examples/category_to_details.py "https://www.homedepot.com/b/Tools-Power-Tools-Drills-Hammer-Drills/N-5yc1vZc8wt"
"""

import sys

from homedepot_scraper import HomeDepotScraper

url = sys.argv[1] if len(sys.argv) > 1 else "https://www.homedepot.com/b/Tools-Power-Tools-Drills-Hammer-Drills/N-5yc1vZc8wt"
hd = HomeDepotScraper()

products = hd.category(url)
on_sale = [p for p in products if p["percent_off"]]
print(f"{len(products)} products, {len(on_sale)} on sale")

for p in sorted(products, key=lambda p: p["review_count"] or 0, reverse=True)[:5]:
    d = hd.product(p["item_id"])
    volts = d["specifications"].get("Battery Voltage (V)", "-")
    print(f"{d['brand']:<10} {d['model']:<18} ${d['price']:>8.2f}  {d['rating']}★ ({d['review_count']:,})  {volts}")

print(f"{hd.requests} requests", file=sys.stderr)
