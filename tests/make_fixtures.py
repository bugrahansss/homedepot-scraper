"""Write the fictional HTML fixtures the tests read.

The shapes follow Home Depot's embedded Apollo cache (window.__APOLLO_STATE__);
every brand, product and number is invented.
"""

import json
import os

HERE = os.path.join(os.path.dirname(__file__), "fixtures")


def tile(item, brand, label, model, price, original, rating, reviews, sponsored=False, pickup=3, online=40):
    return {
        "__typename": "BaseProduct",
        "itemId": item,
        "identifiers": {"brandName": brand, "itemId": item, "productLabel": label, "modelNumber": model,
                        "canonicalUrl": f"/p/{brand}-{model}/{item}"},
        "media": {"images": [{"url": f"https://media.example.com/{item}_<SIZE>.jpg"}]},
        'pricing({"storeId":"100"})': {"value": price, "original": original, "promotion": {}},
        "reviews": {"ratingsReviews": {"averageRating": str(rating), "totalReviews": str(reviews)}},
        'badges({"storeId":"100"})': [{"name": "best seller", "label": "Best Seller"}] if not sponsored else [],
        "info": {"categoryHierarchy": ["Tools", "Power Tools", "Drills"], "totalNumberOfOptions": 2, "isSponsored": sponsored},
        'fulfillment({"storeId":"100"})': {"fulfillmentOptions": [
            {"type": "pickup", "services": [{"type": "bopis", "locations": [{"storeName": "Example Town", "inventory": {"quantity": pickup}}]}]},
            {"type": "delivery", "services": [{"type": "sth", "hasFreeShipping": True, "deliveryTimeline": "tomorrow",
                                               "locations": [{"inventory": {"quantity": online}}]}]},
        ]},
    }


def page(state):
    return ("<!doctype html><html><head><title>Example</title></head><body><div id='root'></div>"
            f"<script>window.__APOLLO_STATE__ = {json.dumps(state)};window.__OTHER__ = 1;</script></body></html>")


def category(start, items):
    state = {f"base-searchNav-{t['itemId']}": t for t in items}
    state["9001"] = {
        "__typename": "SearchModel",
        "taxonomy": {"breadCrumbs": [{"label": "Tools"}, {"label": "Power Tools"}, {"label": "Example Drills"}]},
        "searchReport": {"totalProducts": 14, "startIndex": start, "pageSize": 12},
        f'products({{"pageSize":12,"startIndex":{start}}})': [{"__ref": f"base-searchNav-{t['itemId']}"} for t in items],
        "dimensions": [{"label": "Brand", "refinements": [
            {"label": "Examplewerk", "recordCount": "9", "url": "/b/Example-Drills/Examplewerk/N-5yc1vZtest1"},
            {"label": "Sampleco", "recordCount": "5", "url": "/b/Example-Drills/Sampleco/N-5yc1vZtest2?NCNI-5"}]}],
    }
    state["ROOT_QUERY"] = {"__typename": "Query", 'searchModel({"navParam":"N-5yc1vZtest","storeId":"100"})': {"__ref": "9001"}}
    return page(state)


first = [tile(str(1000001 + i), "Examplewerk" if i % 2 == 0 else "Sampleco", f"Example Drill {i}", f"EX-{i}",
              99.0 - i, 129.0 if i < 4 else 99.0 - i, 4.5, 100 + i, sponsored=(i == 11)) for i in range(12)]
second = [tile("1000012", "Sampleco", "Example Drill 12", "EX-12", 49.0, 49.0, 4.0, 7),
          tile("1000001", "Examplewerk", "Example Drill 0", "EX-0", 99.0, 129.0, 4.5, 100)]

product = {
    "ROOT_QUERY": {"__typename": "Query", 'product({"itemId":"1000001"})': {"__ref": "base-catalog-1000001"}},
    "base-catalog-1000001": {
        "__typename": "BaseProduct", "itemId": "1000001",
        "identifiers": {"brandName": "Examplewerk", "productLabel": "Example Drill 0", "modelNumber": "EX-0",
                        "upc": "000000000001", "storeSkuNumber": "1000000001", "canonicalUrl": "/p/Examplewerk-EX-0/1000001"},
        'pricing({"storeId":"8119"})': {"value": 99, "original": 129, "promotion": {
            "dollarOff": 30, "percentageOff": 23, "dates": {"start": "11/28/2026", "end": "01/31/2027"}}},
        "reviews": {"ratingsReviews": {"averageRating": "4.5", "totalReviews": "100"}},
        'badges({"storeId":"8119"})': [{"name": "top rated", "label": "Top Rated"}],
        "availabilityType": {"buyable": True, "discontinued": False},
        "details": {"description": "A fictional drill for tests.", "collection": {"name": "Example Collection"}},
        "taxonomy": {"breadCrumbs": [{"label": "Tools"}, {"label": "Power Tools"}, {"label": "Example Drills"}]},
        "specificationGroup": [{"specifications": [{"specName": "Battery Voltage (V)", "specValue": "20V"},
                                                    {"specName": "Chuck Size (In.)", "specValue": "1/2 In."}]},
                               {"specifications": [{"specName": "Battery Voltage (V)", "specValue": "duplicate"}]}],
        "media": {"images": [{"url": "https://media.example.com/1000001_<SIZE>.jpg"}]},
    },
}

FILES = {
    "category_page1.html": category(0, first),
    "category_page2.html": category(12, second),
    "product_page.html": page(product),
    "blocked_page.html": "<html><head><title>Access Denied</title></head><body>Reference #18.example</body></html>",
}

if __name__ == "__main__":
    os.makedirs(HERE, exist_ok=True)
    for name, body in FILES.items():
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as handle:
            handle.write(body)
    print(f"wrote {len(FILES)} fixtures")
