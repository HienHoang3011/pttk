"""Measure search against the plan of Section 3.8 on the demo catalogue.

Run: .venv/bin/python -m tools.evaluate
The relevant products of each query were chosen from the listing facts before the first run.
"""

import json
import statistics
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

from app import Marketplace
from application.service.ParsedQuery import ParsedQuery
from domain.errors import ServiceUnavailable

QUERIES = {
    "Plant": [
        ("plant for a dark bedroom", ["Snake Plant", "ZZ Plant", "Golden Pothos", "Peace Lily", "Heartleaf Philodendron"]),
        ("cactus or succulent for a sunny desk", ["Golden Barrel Cactus", "Echeveria Rosette", "Aloe Vera"]),
        ("trailing plant for a hanging pot", ["Golden Pothos", "Heartleaf Philodendron", "String of Hearts"]),
        ("plant with white flowers", ["Peace Lily", "White Moth Orchid"]),
        ("cây xương rồng", ["Golden Barrel Cactus"]),
    ],
    "Book": [
        ("learn programming and software design", ["Clean Systems", "Data From Zero"]),
        ("mystery novel", ["Night Train North"]),
        ("recipes for home cooking", ["Simple Bread", "Mon Ngon Moi Ngay"]),
        ("bedtime story for a child", ["Letters to the Moon"]),
        ("tiểu thuyết tiếng Việt", ["Mua Ha Tren Doi"]),
    ],
    "Electronics": [
        ("something to listen to music on the bus", ["Aura Over-Ear Headphones", "Aura Mini Earbuds"]),
        ("charge my phone while travelling", ["Volta 20,000 mAh Power Bank", "Volta 65 W USB-C Charger"]),
        ("lamp for reading at night", ["Arc LED Desk Lamp"]),
        ("camera for video calls", ["Focus Full HD Webcam"]),
        ("chuột không dây", ["Glide Wireless Mouse"]),
    ],
    "Furniture": [
        ("small desk for a studio", ["Compact Writing Table", "Fold-Down Wall Desk", "Walnut Work Desk"]),
        ("somewhere comfortable to sit", ["Moss Two-Seat Sofa", "Curve Armchair", "Linen Desk Chair"]),
        ("place to hang coats", ["Standing Coat Rack", "Two-Door Wardrobe"]),
        ("table for four people", ["Round Dining Table"]),
        ("kệ sách gỗ sồi", ["Oak Bookshelf"]),
    ],
}
IDENTIFIERS = [("9781000000016", {"Clean Systems"}), ("AH-500NC", {"Aura Over-Ear Headphones"}), ("TM-8W", {"Glide Wireless Mouse"}),
               ("9789999999999", set()), ("ZX-9000Q", set())]


def scores(names, relevant):
    top = names[:5]
    precision = sum(n in relevant for n in top) / len(top) if top else 0.0
    return precision, len(set(names[:10]) & set(relevant)) / len(relevant)


def timed(call):
    start = time.perf_counter()
    result = call()
    return [p.name for p in result.products], (time.perf_counter() - start) * 1000


def colourRanking(market, path):
    """Simple visual baseline: intersection of 8 x 8 x 8 colour histograms."""
    def histogram(file):
        pixels = np.asarray(Image.open(file).convert("RGB").resize((64, 64))).reshape(-1, 3).tolist()
        counts = {}
        for r, g, b in pixels:
            key = (r // 32, g // 32, b // 32)
            counts[key] = counts.get(key, 0) + 1
        return counts
    query = histogram(path)
    ranked = []
    for product in market.products.findSearchable():
        image = json.loads(product.productRevision[0].imageReferences)[0]
        other = histogram(Path(market.config.imageRoot) / image)
        ranked.append((sum(min(n, other.get(k, 0)) for k, n in query.items()), product.name))
    return [name for _, name in sorted(ranked, key=lambda pair: -pair[0])]


def evaluate(market):
    search, report = market._search, {"text": {}, "latencyMs": {}}
    encode = search._encoder.encodeText

    def off(_):
        raise ServiceUnavailable("off")
    hybridTimes, keywordTimes, rows = [], [], []
    for kind, cases in QUERIES.items():
        for text, relevant in cases:
            hybrid, spent = timed(lambda: search.searchText(text, ParsedQuery()))
            hybridTimes.append(spent)
            search._encoder.encodeText = off
            keyword, spent = timed(lambda: search.searchText(text, ParsedQuery()))
            search._encoder.encodeText = encode
            keywordTimes.append(spent)
            rows.append((kind, text, scores(hybrid, relevant), scores(keyword, relevant), hybrid[:5]))
    for kind in [*QUERIES, "All"]:
        own = [r for r in rows if kind in (r[0], "All")]
        mean = lambda which, part: round(statistics.mean(r[which][part] for r in own), 2)
        report["text"][kind] = {"hybrid": (mean(2, 0), mean(2, 1)), "keyword": (mean(3, 0), mean(3, 1))}
    report["queries"] = rows

    report["identifiers"] = []
    for text, expected in IDENTIFIERS:
        result = search.searchText(text, ParsedQuery())
        found = [p.name for p in result.products]
        report["identifiers"].append((text, found, result.status, set(found) == expected))

    clip, colour, imageTimes = [], [], []
    with tempfile.TemporaryDirectory() as folder:
        for product in search.searchText("", ParsedQuery()).products:
            source = Image.open(Path(market.config.imageRoot) / json.loads(product.productRevision[0].imageReferences)[0])
            w, h = source.size
            photo = source.crop((int(w * .12), int(h * .08), int(w * .95), int(h * .93))).rotate(6, fillcolor=(120, 120, 120))
            photo = ImageEnhance.Color(ImageEnhance.Brightness(photo).enhance(.7)).enhance(.6)
            path = Path(folder) / "query.jpg"
            photo.save(path, quality=60)
            names, spent = timed(lambda: search.searchImage(str(path), ParsedQuery()))
            imageTimes.append(spent)
            clip.append(names[:1] == [product.name])
            colour.append(colourRanking(market, path)[:1] == [product.name])
    report["image"] = {"queries": len(clip), "clipFirst": sum(clip), "colourFirst": sum(colour)}
    for name, times in (("keyword", keywordTimes), ("hybrid", hybridTimes), ("image", imageTimes)):
        times = sorted(times)
        report["latencyMs"][name] = {"median": round(statistics.median(times)), "worst": round(times[-1])}
    return report


if __name__ == "__main__":
    market = Marketplace()
    market.refreshIndex()
    report = evaluate(market)
    for row in report.pop("queries"):
        print(*row, sep=" | ")
    print(json.dumps(report, indent=1, ensure_ascii=False))
