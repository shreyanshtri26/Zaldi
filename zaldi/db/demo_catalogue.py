"""Made-up products for trying the shop at a realistic size: ``python -m zaldi demo-data <per category>`` (``--remove`` takes them out).

Product ``i`` of a category is always the same, so a small load is a subset of a large one and running it again adds nothing.
Every code starts with ``DEMO-``; real products are never touched.
"""
import random
from itertools import product

from zaldi.db import connect
from zaldi.db.content_repo import TABLES

PREFIX = "DEMO-"
LINES = ("Aarohi", "Utsav", "Riwaaz", "Noor", "Gulmohar", "Mehfil", "Rangoli", "Saanjh", "Virasat", "Kesar", "Mayura", "Tarana", "Zari Bagh",
         "Madhuban", "Rajwada", "Chandni", "Vasant", "Nazakat", "Shringar", "Pehchaan", "Dharohar", "Malhar", "Sitara", "Bageecha", "Anokhi",
         "Darbar", "Kalakriti", "Lehar", "Neelkamal", "Parampara", "Roshni", "Swarna", "Triveni", "Umang", "Yamini", "Zaina")
MOTIFS = ("Floral", "Paisley", "Checked", "Striped", "Geometric", "Temple", "Leaf Vine", "Lotus", "Peacock Motif", "Mango Motif", "Dotted", "Jaal",
          "Medallion", "Chevron", "Trellis", "Lattice", "Marigold", "Elephant Motif", "Wave", "Textured", "Diamond", "Star", "Bird Motif", "Classic", "Heritage")
COLORS = ("White", "Navy Blue", "Maroon", "Peacock Green", "Indigo", "Pink", "Mustard Yellow", "Off White", "Cream", "Red", "Teal", "Blue", "Beige",
          "Orange", "Grey", "Mint Green", "Pastel Pink", "Rust Orange", "Sky Blue", "Black", "Yellow", "Royal Blue", "Purple", "Olive")
METALS = ("Gold", "Silver")
LEATHERS = ("Tan", "Brown", "Black", "Gold", "Maroon")
WOMEN, MEN, UNISEX, KIDS = ("Women",), ("Men",), ("Unisex",), ("Boys", "Girls")
LETTERS, SUITS, FREE = "S, M, L, XL, XXL", "38, 40, 42, 44", "Free Size"
AGES, FEET, BEDS = "2-3 Y, 4-5 Y, 6-7 Y, 8-9 Y", "6, 7, 8, 9, 10", "Single, Double"

# category: (items, materials, brands, genders, sizes, colours, lowest price, highest price)
CATEGORIES = {
    "Saree": (("Saree",), ("Cotton", "Banarasi Silk", "Mysore Silk", "Georgette", "Linen", "Art Silk"), ("Banaras Weaves", "Kanchi Looms", "Fab Weaves", "Odisha Looms"), WOMEN, FREE, COLORS, 999, 17999),
    "Kurta": (("Straight Kurta", "A-line Kurta", "Short Kurta"), ("Cotton", "Silk", "Linen", "Khadi", "Rayon"), ("Lucknowi Loom", "Raymond Ethnix", "Fab Weaves", "Khadi Gram"), ("Men", "Women"), LETTERS, COLORS, 599, 3999),
    "Kurti": (("A-line Kurti", "Short Kurti", "Flared Kurti"), ("Cotton", "Rayon", "Linen", "Georgette"), ("Jaipur Prints", "Biba Style", "Fab Weaves"), WOMEN, LETTERS, COLORS, 449, 2499),
    "Kurta Set": (("Kurta Pyjama Set", "Dhoti Kurta Set"), ("Cotton", "Cotton Silk", "Linen", "Art Silk"), ("Fab Weaves", "Kanchi Looms", "Raymond Ethnix"), MEN, LETTERS, COLORS, 1299, 5999),
    "Salwar Suit": (("Anarkali Suit", "Patiala Suit", "Straight Suit"), ("Cotton", "Rayon", "Georgette", "Chinon"), ("Biba Style", "Punjab Threads", "Jaipur Prints"), WOMEN, LETTERS, COLORS, 1199, 6999),
    "Lehenga": (("Lehenga Choli", "Lehenga Set"), ("Velvet", "Georgette", "Art Silk", "Chinon"), ("Ritu Couture", "Biba Style"), WOMEN, LETTERS, COLORS, 3499, 29999),
    "Dupatta": (("Dupatta",), ("Georgette", "Chinon", "Cotton", "Silk"), ("Kutch Colours", "Punjab Threads", "Jaipur Prints"), WOMEN, FREE, COLORS, 299, 2499),
    "Co-ord Set": (("Co-ord Set",), ("Rayon", "Cotton", "Linen"), ("Biba Style", "Jaipur Prints", "Urban Desi"), WOMEN, LETTERS, COLORS, 1199, 4499),
    "Bottomwear": (("Palazzo", "Churidar Leggings", "Cigarette Trousers"), ("Cotton", "Cotton Lycra", "Rayon", "Linen"), ("Jaipur Prints", "Biba Style", "Urban Desi"), WOMEN, LETTERS, COLORS, 349, 1999),
    "Sherwani": (("Sherwani",), ("Art Silk", "Silk Blend", "Velvet"), ("Mohan Royale", "Raymond Ethnix"), MEN, SUITS, COLORS, 6999, 34999),
    "Jacket": (("Nehru Jacket", "Half-jacket"), ("Khadi", "Silk Blend", "Wool Blend", "Linen"), ("Raymond Ethnix", "Khadi Gram", "Urban Desi"), MEN, SUITS, COLORS, 1299, 5999),
    "Suit": (("Bandhgala Suit", "Jodhpuri Suit"), ("Wool Blend", "Linen", "Velvet"), ("Raymond Ethnix", "Mohan Royale"), MEN, SUITS, COLORS, 5999, 24999),
    "Shirt": (("Mandarin Collar Shirt", "Casual Shirt", "Half-sleeve Shirt"), ("Linen", "Cotton", "Khadi"), ("Urban Desi", "Khadi Gram", "Fab Weaves"), MEN, LETTERS, COLORS, 599, 2999),
    "Kidswear": (("Kurta Pyjama", "Ethnic Frock"), ("Cotton", "Art Silk", "Rayon"), ("Little Desi",), KIDS, AGES, COLORS, 499, 2499),
    "Footwear": (("Kolhapuri Chappals", "Mojari Jutti"), ("Leather", "Faux Leather"), ("Kolhapur Craft", "Jaipur Prints"), ("Men", "Women", "Unisex"), FEET, LEATHERS, 499, 2999),
    "Jewellery": (("Jhumka Earrings", "Necklace Set", "Bangle Set"), ("Alloy", "Brass"), ("Rangeela Jewels",), WOMEN, FREE, METALS, 249, 5999),
    "Accessories": (("Shawl", "Potli Bag", "Stole"), ("Pashmina Wool", "Silk", "Cotton"), ("Kashmir Looms", "Kutch Colours"), UNISEX, FREE, COLORS, 399, 8999),
    "Home": (("Jaipuri Quilt", "Bedspread", "Cushion Cover Set"), ("Cotton", "Khadi", "Linen"), ("Jaipur Prints", "Fab Weaves"), UNISEX, BEDS, COLORS, 499, 4999),
}
OCCASIONS = ("daily wear", "office wear", "festive evenings", "pooja and festivals", "wedding functions", "summer days", "family gatherings", "gifting")
MAX_PER_CATEGORY = len(LINES) * len(MOTIFS)


def products(category: str, count: int) -> list[dict]:
    """The first ``count`` demo products of ``category``."""
    items, materials, brands, genders, sizes, colors, low, high = CATEGORIES[category]
    rng = random.Random(category)
    names = list(product(LINES, MOTIFS))  # each pair is used once, so no two names are the same
    rng.shuffle(names)
    out = []
    for i, (line, motif) in enumerate(names[:count], 1):
        n = rng.randrange(len(items))
        # a frock is for girls and a kurta pyjama for boys; elsewhere any listed gender fits
        gender = genders[n] if category == "Kidswear" else rng.choice(genders)
        material = rng.choice(materials)
        price = low + int((high - low) * rng.random() ** 2)  # more affordable products than expensive ones
        out.append({
            "product_code": f"{PREFIX}{category.upper().replace(' ', '')}-{i:04d}",
            "product_name": f"{line} {motif} {material} {items[n]}", "category": category, "material": material, "size": sizes,
            "color": rng.choice(colors), "brand": rng.choice(brands), "gender": gender,
            "stock_quantity": 0 if rng.random() < 0.04 else rng.randint(3, 90), "price": price // 100 * 100 + 99,
            "description": f"{material} {items[n].lower()} with a {motif.lower()} design, suited to {rng.choice(OCCASIONS)}"})
    return out


def load(per_category: int) -> int:
    """Add the demo products that are not there yet; returns how many were added."""
    if not 1 <= per_category <= MAX_PER_CATEGORY:
        raise ValueError(f"per category must be 1 to {MAX_PER_CATEGORY}")
    fields = [f for f in TABLES["products"].fields if f != "image_url"]
    with connect() as conn:  # one transaction: all of them or none
        have = {r["product_code"] for r in conn.execute("SELECT product_code FROM products WHERE product_code LIKE ?", (PREFIX + "%",))}
        rows = [p for c in CATEGORIES for p in products(c, per_category) if p["product_code"] not in have]
        for start in range(0, len(rows), 500):
            batch = rows[start:start + 500]
            conn.execute(f"INSERT INTO products ({','.join(fields)}) VALUES " + ",".join(["(" + ",".join("?" * len(fields)) + ")"] * len(batch)),
                         [p[f] for p in batch for f in fields])
    return len(rows)


def remove() -> int:
    """Delete every demo product (shoppers' carts keep working: a product that is gone simply drops out)."""
    with connect() as conn:
        return conn.execute("DELETE FROM products WHERE product_code LIKE ?", (PREFIX + "%",)).rowcount
