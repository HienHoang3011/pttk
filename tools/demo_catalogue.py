"""More demo listings. Each row: shop, kind, category, name, description, facts, image, variants."""

from domain.statuses import ProductKind

P, B, E, F = ProductKind.PLANT, ProductKind.BOOK, ProductKind.ELECTRONICS, ProductKind.FURNITURE


def plant(shop, name, description, image, price, stock, kind, light, water, care, height, category="plant-indoor",
          big=None):
    code = "".join(w[0] for w in name.split()).upper()
    variants = [(code + "-M", {"Size": "Medium, 15 cm pot"}, price, stock)]
    if big:
        variants.append((code + "-L", {"Size": "Large, 22 cm pot"}, big, max(2, stock // 2)))
    return (shop, P, category, name, description, dict(plantType=kind, lighRequirement=light, waterFrequency=water,
            careLevel=care, expectedHeight=height), image, variants)


def book(shop, number, name, author, publisher, pages, language, edition, description, price, stock, category,
         hard=None):
    check = (10 - sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(f"978100000{number:03d}"))) % 10
    code = f"BK-{number:03d}"
    variants = [(code + "-PB", {"Format": "Paperback"}, price, stock)]
    if hard:
        variants.append((code + "-HC", {"Format": "Hardcover"}, hard, 4))
    image = "book-" + name.lower().replace("'", "").replace(" ", "-")
    return (shop, B, category, name, description, dict(isbn=f"978100000{number:03d}{check}", author=author,
            publisher=publisher, pageCount=pages, language=language, edition=edition), image, variants)


def device(shop, category, name, brand, model, warranty, compatibility, description, image, options, price, stock):
    variants = [(f"{model}-{o.split()[0][:4].upper()}", {"Colour": o}, price, max(1, stock - 3 * i))
                for i, o in enumerate(options)]
    return (shop, E, category, name, description, dict(brand=brand, model=model, warrantyMonths=warranty,
            compatibility=compatibility), image, variants)


def piece(shop, category, name, material, size, weight, assembly, finish, description, image, price, stock):
    width, depth, height = size
    code = "".join(w[:2] for w in name.split()).upper()
    return (shop, F, category, name, description, dict(material=material, widthCm=width, depthCm=depth, heightCm=height,
            weightKg=weight, assemblyRequired=bool(assembly), finish=finish, assemblyRequirements=assembly or None),
            image, [(f"{code}-{width}", {"Finish": finish}, price, stock)])


LOW, MEDIUM, BRIGHT, SUN = "Low to bright indirect light", "Medium indirect light", "Bright indirect light", "Full sun"

EXTRA = [
    plant("leaf", "Rubber Plant", "Broad, dark leaves on a straight stem. It grows into a small indoor tree.",
          "rubber", 240000, 9, "Tropical foliage", BRIGHT, "Every 7 to 10 days", "Easy", 180, big=520000),
    plant("leaf", "ZZ Plant", "Glossy leaflets that stay green with very little light or water.",
          "zz", 210000, 14, "Tropical foliage", LOW, "Every 3 to 4 weeks", "Very easy", 80),
    plant("leaf", "Boston Fern", "Arching, feathery fronds for a bathroom or a shaded shelf.",
          "fern", 150000, 11, "Fern", MEDIUM, "Two to three times a week", "Moderate", 60),
    plant("leaf", "Parlour Palm", "A soft, compact palm that adds height without taking much floor space.",
          "palm", 280000, 7, "Palm", MEDIUM, "Once a week", "Easy", 140, big=640000),
    plant("leaf", "White Moth Orchid", "White flowers on a tall stem that last for two to three months.",
          "orchid", 320000, 6, "Flowering", BRIGHT, "Every 7 to 10 days", "Moderate", 65),
    plant("leaf", "Golden Barrel Cactus", "A round desert cactus with golden spines for a sunny window sill.",
          "cactus", 95000, 22, "Cactus", SUN, "Every 4 weeks", "Very easy", 25, "plant-succulent"),
    plant("leaf", "Echeveria Rosette", "A blue-grey succulent that forms a neat rosette on a sunny desk.",
          "rosette", 75000, 30, "Succulent", SUN, "Every 2 to 3 weeks", "Very easy", 12, "plant-succulent"),
    plant("green", "Aloe Vera", "Thick upright leaves. It likes a warm, sunny kitchen window.",
          "aloe", 110000, 18, "Succulent", SUN, "Every 3 weeks", "Very easy", 45, "plant-succulent"),
    plant("green", "Heartleaf Philodendron", "Heart-shaped leaves trail from a shelf or climb a small frame.",
          "philodendron", 130000, 12, "Trailing vine", LOW, "Once a week", "Very easy", None, "plant-hanging"),
    plant("leaf", "String of Hearts", "Thin trailing stems with small patterned leaves for a hanging pot.",
          "hearts", 165000, 5, "Trailing vine", BRIGHT, "Every 2 weeks", "Easy", None, "plant-hanging"),

    book("pages", 11, "Data From Zero", "Ines Calder", "Northgate Press", 356, "English", "1st edition, 2025",
         "Statistics and data analysis for beginners, with exercises in Python.", 290000, 12, "book-study", 460000),
    book("pages", 12, "Networks Explained", "Oscar Lindt", "Northgate Press", 498, "English", "3rd edition, 2024",
         "Computer networks from cables to the web, for a first university course.", 350000, 8, "book-study"),
    book("corner", 13, "Everyday Economics", "Ravi Menon", "Fieldstone", 264, "English", "1st edition, 2022",
         "Prices, work and trade explained with examples from a street market.", 165000, 10, "book-study"),
    book("corner", 14, "Night Train North", "Elise Vann", "Tidewater", 312, "English", "1st edition, 2023",
         "A mystery novel. Eight passengers, one missing suitcase and a long winter night.", 175000, 9, "book-fiction"),
    book("pages", 15, "The Salt Road", "Amir Dane", "Tidewater", 420, "English", "2nd edition, 2024",
         "A historical novel about a family of traders who cross a desert.", 210000, 7, "book-fiction", 390000),
    book("corner", 16, "Mua Ha Tren Doi", "Nguyen Lam", "Nha Xanh", 228, "Vietnamese", "1st edition, 2024",
         "Vietnamese novel about a summer of friendship in the highlands.", 125000, 16, "book-fiction"),
    book("pages", 17, "Letters to the Moon", "Cora Finch", "Little Lantern", 48, "English", "1st edition, 2025",
         "A picture book for bedtime reading, for children from four years old.", 145000, 13, "book-fiction"),
    book("corner", 18, "Simple Bread", "Paula Reyes", "Fieldstone", 184, "English", "1st edition, 2023",
         "Forty bread recipes that need no machine and few ingredients.", 230000, 6, "book-living"),
    book("pages", 19, "Small Space Living", "Jun Arai", "Fieldstone", 208, "English", "1st edition, 2024",
         "Ideas for arranging a studio flat: storage, light and furniture that does two jobs.", 260000, 9, "book-living"),
    book("corner", 20, "Mon Ngon Moi Ngay", "Le Thu", "Nha Xanh", 240, "Vietnamese", "2nd edition, 2025",
         "Vietnamese home cooking for every day, with short shopping lists.", 155000, 15, "book-living"),

    device("byte", "electronics-audio", "Pebble Bluetooth Speaker", "Pebble", "PB-20S", 12,
           "Bluetooth 5.3 phones, tablets and laptops", "A palm-size splash-proof speaker that plays for 14 hours.",
           "speaker", ["Teal", "Coral"], 590000, 14),
    device("byte", "electronics-audio", "Studio USB Microphone", "Volta", "VM-3U", 18, "Windows and macOS over USB-C",
           "A desk microphone with a mute button for calls and recording.", "microphone", ["Black"], 1250000, 6),
    device("byte", "electronics-accessories", "Glide Wireless Mouse", "Tacto", "TM-8W", 12,
           "Windows, macOS and Linux over Bluetooth or USB receiver", "A quiet mouse that fits both hands.",
           "mouse", ["Graphite", "White"], 390000, 20),
    device("volt", "electronics-accessories", "Clarity 27 Inch Monitor", "Clarity", "CM-27Q", 36,
           "HDMI and USB-C laptops, 65 W charging", "A sharp 1440p screen that charges a laptop through one cable.",
           "monitor", ["Black"], 5490000, 5),
    device("byte", "electronics-accessories", "Focus Full HD Webcam", "Clarity", "CW-10F", 12,
           "Windows, macOS and Linux over USB-A", "A 1080p camera with a privacy cover for video calls.",
           "webcam", ["Black"], 720000, 11),
    device("volt", "electronics-accessories", "Seven Port USB-C Hub", "Volta", "VH-7C", 18,
           "USB-C laptops and tablets", "Adds HDMI, USB-A, card readers and charging to a thin laptop.",
           "hub", ["Silver"], 680000, 16),
    device("volt", "electronics-power", "Volta 20,000 mAh Power Bank", "Volta", "VP-20K", 18,
           "USB-C phones, tablets and small laptops up to 45 W", "Charges a phone four times or a small laptop once.",
           "powerbank", ["Navy", "Sand"], 890000, 13),
    device("byte", "electronics-power", "Magnetic Charging Stand", "Pebble", "PS-15M", 12,
           "Phones with magnetic wireless charging", "Holds the phone upright on a night table while it charges.",
           "stand", ["White"], 540000, 9),
    device("byte", "electronics-lighting", "Arc LED Desk Lamp", "Lumen", "LA-9D", 24, "Any 100 to 240 V socket",
           "A dimmable reading lamp with warm and cool light for a desk.", "lamp", ["Black", "Mustard"], 620000, 12),
    device("byte", "electronics-accessories", "Orbit Smart Watch", "Orbit", "OW-41S", 24, "Android 10 and iOS 16 or later",
           "Counts steps and sleep and shows messages. The battery lasts seven days.",
           "watch", ["Midnight", "Rose"], 2290000, 8),
    device("volt", "electronics-accessories", "Slate 11 Inch Tablet", "Slate", "ST-11W", 24, "Wi-Fi 6, USB-C",
           "A light tablet for reading, drawing and films.", "tablet", ["Grey"], 6790000, 4),

    piece("nest", "furniture-seating", "Moss Two-Seat Sofa", "Beech frame and recycled polyester", (158, 82, 78), 38,
          "Attach four legs by hand, about 10 minutes", "Moss green", "A compact sofa for a small living room.",
          "sofa", 7900000, 3),
    piece("nest", "furniture-seating", "Curve Armchair", "Plywood and wool blend", (74, 76, 80), 16,
          "Attach four legs with the hex key supplied", "Terracotta", "A rounded reading chair with a soft back.",
          "armchair", 3650000, 5),
    piece("nest", "furniture-seating", "Ash Counter Stool", "Solid ash", (40, 38, 65), 5.4, "", "Natural",
          "A backless stool for a kitchen counter. It arrives ready to use.", "stool", 890000, 12),
    piece("oak", "furniture-seating", "Hallway Bench", "Solid pine", (100, 34, 45), 11, "Two people, about 15 minutes",
          "Honey", "A low bench for putting on shoes, with a shelf below.", "bench", 1350000, 7),
    piece("nest", "furniture-desks", "Round Dining Table", "Oak veneer", (100, 100, 74), 26,
          "Two people and a Phillips screwdriver, about 30 minutes", "Light oak", "A round table for four people.",
          "roundtable", 3890000, 4),
    piece("nest", "furniture-desks", "Fold-Down Wall Desk", "Birch plywood", (80, 45, 50), 12.5,
          "Drill, two wall plugs and a Phillips screwdriver", "Pale birch",
          "A desk that folds flat against the wall when you finish work.", "walldesk", 1790000, 6),
    piece("nest", "furniture-storage", "Rattan Night Table", "Pine and woven rattan", (45, 38, 52), 8.2, "",
          "Natural", "A bedside table with one door and a hidden shelf.", "nightstand", 1290000, 8),
    piece("oak", "furniture-storage", "Standing Coat Rack", "Solid beech", (48, 48, 172), 5.8,
          "Screw the base on by hand", "Walnut stain", "Eight hooks for coats, hats and bags in a narrow hallway.",
          "coatrack", 980000, 10),
    piece("nest", "furniture-storage", "Two-Door Wardrobe", "White MDF and ash", (90, 55, 190), 62,
          "Two people and a Phillips screwdriver, about 90 minutes", "Soft white",
          "A wardrobe with a hanging rail and one long drawer.", "wardrobe", 5650000, 2),
    piece("oak", "furniture-storage", "Low Media Cabinet", "Walnut veneer", (150, 40, 48), 33,
          "Two people and a Phillips screwdriver, about 45 minutes", "Walnut",
          "A long, low cabinet with sliding doors and a cable gap.", "cabinet", 4150000, 3),
]
