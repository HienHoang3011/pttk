"""Create the demo data. Shops, listings and stock go through the real application services."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from app import Marketplace
from domain.Account import Account
from domain.Category import Category
from domain.ProductRevision import ProductRevision
from domain.Shop import Shop
from domain.StaffAccount import StaffAccount
from domain.statuses import ProductKind, StaffRole
from infrastructure.AccountRepository import AccountRepository
from infrastructure.ProductRepository import SUBTYPES
from tools.demo_activity import createActivity
from tools.demo_catalogue import EXTRA
from tools.draw_images import drawAll

PASSWORD = "northfield"  # demo accounts only

CATEGORIES = [
    ("plant-indoor", "Indoor plants"), ("plant-hanging", "Hanging plants"),
    ("book-study", "Study and reference"), ("book-fiction", "Fiction"),
    ("plant-succulent", "Cacti and succulents"), ("book-living", "Home and living"),
    ("electronics-audio", "Audio"), ("electronics-power", "Chargers and power"), ("electronics-lighting", "Lighting"),
    ("electronics-accessories", "Accessories"),
    ("furniture-desks", "Desks"), ("furniture-seating", "Chairs"), ("furniture-storage", "Shelves and storage")]

SHOPS = {
    "green@northfield.test": ("Minh Anh", "Green Corner", "12 Lang Ha, Ha Noi"),
    "pages@northfield.test": ("Quoc Bao", "Pages & Co", "45 Dinh Le, Ha Noi"),
    "volt@northfield.test": ("Thu Ha", "Volt House", "88 Thai Ha, Ha Noi"),
    "oak@northfield.test": ("Duc Long", "Oak & Line", "9 De La Thanh, Ha Noi"),
    "corner@northfield.test": ("Lan Chi", "Second Shelf", "3 Nguyen Xi, Ha Noi"),
    "leaf@northfield.test": ("Hai Yen", "Leaf Lane", "27 Hoang Hoa Tham, Ha Noi"),
    "byte@northfield.test": ("Tuan Kiet", "ByteWorks", "61 Le Thanh Nghi, Ha Noi"),
    "nest@northfield.test": ("Bich Ngoc", "Nest Studio", "140 To Huu, Ha Noi")}

P, B, E, F = ProductKind.PLANT, ProductKind.BOOK, ProductKind.ELECTRONICS, ProductKind.FURNITURE

# shop, kind, category, name, description, facts, image, [(sku, options, price, stock)]
CORE = [
    ("green", P, "plant-indoor", "Monstera Deliciosa",
     "A large split-leaf plant that fills an empty corner of a bright living room.",
     dict(plantType="Tropical foliage", lighRequirement="Bright indirect light", waterFrequency="Once a week",
          careLevel="Easy", expectedHeight=150), "monstera",
     [("MON-S", {"Size": "Small, 14 cm pot"}, 180000, 12), ("MON-L", {"Size": "Large, 24 cm pot"}, 450000, 4)]),
    ("green", P, "plant-indoor", "Snake Plant",
     "Low light tolerant and suitable for north-facing rooms. A calm upright plant for a bedroom or office.",
     dict(plantType="Succulent", lighRequirement="Low to bright indirect light", waterFrequency="Every 2 to 4 weeks",
          careLevel="Very easy", expectedHeight=90), "snake-plant",
     [("SNK-M", {"Size": "Medium, 17 cm pot"}, 160000, 15)]),
    ("green", P, "plant-hanging", "Golden Pothos",
     "A trailing plant with gold-marked leaves for a shelf or a hanging pot.",
     dict(plantType="Trailing vine", lighRequirement="Low to medium indirect light", waterFrequency="Every 7 to 10 days",
          careLevel="Very easy", expectedHeight=None), "pothos",
     [("POT-H", {"Pot": "Hanging pot"}, 120000, 3), ("POT-N", {"Pot": "Nursery pot"}, 80000, 20)]),
    ("green", P, "plant-indoor", "Peace Lily", "Glossy leaves and white flowers for a shaded room.",
     dict(plantType="Flowering", lighRequirement="Low to medium indirect light", waterFrequency="Once a week",
          careLevel="Easy", expectedHeight=60), "peace-lily", [("LIL-M", {"Size": "Medium, 17 cm pot"}, 190000, 8)]),
    ("pages", B, "book-study", "Clean Systems",
     "A practical book on programming and software design, with worked examples in Python.",
     dict(isbn="9781000000016", author="M. Arden", publisher="Northgate Press", pageCount=412, language="English",
          edition="2nd edition, 2025"), "book-code",
     [("CS-PB", {"Format": "Paperback"}, 320000, 10), ("CS-HC", {"Format": "Hardcover"}, 520000, 3)]),
    ("corner", B, "book-study", "Clean Systems", "Software design reference. Same edition, offered by Second Shelf.",
     dict(isbn="9781000000016", author="M. Arden", publisher="Northgate Press", pageCount=412, language="English",
          edition="2nd edition, 2025"), "book-code", [("SS-0016", {"Format": "Paperback"}, 295000, 5)]),
    ("pages", B, "book-fiction", "The Quiet Harbour",
     "A novel about two sisters who return to the fishing town they left as children.",
     dict(isbn="9781000000023", author="Lena Moss", publisher="Tidewater", pageCount=288, language="English",
          edition="1st edition, 2024"), "book-novel", [("QH-PB", {"Format": "Paperback"}, 185000, 14)]),
    ("corner", B, "book-study", "Balcony Gardens",
     "Vietnamese guide to growing herbs and flowers on a small city balcony.",
     dict(isbn="9781000000030", author="Tran Mai", publisher="Nha Xanh", pageCount=196, language="Vietnamese",
          edition="1st edition, 2023"), "book-garden", [("SS-0030", {"Format": "Paperback"}, 140000, 9)]),
    ("volt", E, "electronics-audio", "Aura Over-Ear Headphones",
     "Wireless headphones with active noise cancelling and 35 hours of battery life.",
     dict(brand="Aura", model="AH-500NC", warrantyMonths=24, compatibility="Bluetooth 5.3 phones, tablets and laptops"),
     "headphones", [("AH500-BK", {"Colour": "Black"}, 1890000, 7), ("AH500-SD", {"Colour": "Sand"}, 1890000, 2)]),
    ("volt", E, "electronics-audio", "Aura Mini Earbuds", "Pocket-size wireless earbuds with a charging case.",
     dict(brand="Aura", model="AB-120", warrantyMonths=12, compatibility="Bluetooth 5.2 phones and tablets"),
     "earbuds", [("AB120-WH", {"Colour": "White"}, 690000, 18)]),
    ("volt", E, "electronics-power", "Volta 65 W USB-C Charger",
     "Compact two-port wall charger for laptops, tablets and phones.",
     dict(brand="Volta", model="VC-65PD", warrantyMonths=18,
          compatibility="USB-C Power Delivery laptops up to 65 W, phones and tablets"), "charger",
     [("VC65-EU", {"Plug": "EU type C"}, 420000, 25)]),
    ("volt", E, "electronics-accessories", "Tacto Mechanical Keyboard",
     "A 60 percent keyboard with quiet switches for a small desk.",
     dict(brand="Tacto", model="TK-61Q", warrantyMonths=12, compatibility="Windows, macOS and Linux over USB-C"),
     "keyboard", [("TK61-Q", {"Switch": "Quiet"}, 1150000, 6)]),
    ("oak", F, "furniture-desks", "Compact Writing Table",
     "Compact writing table, 90 cm wide, with one drawer. It fits a studio flat.",
     dict(material="Solid oak", widthCm=90, depthCm=50, heightCm=75, weightKg=18.5, assemblyRequired=True,
          finish="Natural oil", assemblyRequirements="Attach four legs with the hex key supplied, about 20 minutes"),
     "desk-oak", [("CWT-OAK", {"Finish": "Natural oak"}, 2450000, 5)]),
    ("oak", F, "furniture-desks", "Walnut Work Desk", "A wide desk with room for two monitors.",
     dict(material="Walnut veneer", widthCm=140, depthCm=70, heightCm=75, weightKg=31, assemblyRequired=True,
          finish="Matt lacquer", assemblyRequirements="Two people and a Phillips screwdriver, about 40 minutes"),
     "desk-walnut", [("WWD-140", {"Width": "140 cm"}, 4350000, 3)]),
    ("oak", F, "furniture-seating", "Linen Desk Chair", "Padded chair in blue-grey fabric on beech legs.",
     dict(material="Beech and linen blend", widthCm=52, depthCm=55, heightCm=82.5, weightKg=7.2, assemblyRequired=True,
          finish="Blue-grey", assemblyRequirements="Screw on four legs by hand"), "chair",
     [("LDC-BG", {"Colour": "Blue-grey"}, 1290000, 10)]),
    ("oak", F, "furniture-storage", "Oak Bookshelf", "Four open shelves in warm oak for books and plants.",
     dict(material="Oak veneer", widthCm=80, depthCm=30, heightCm=180, weightKg=34, assemblyRequired=True,
          finish="Natural oil", assemblyRequirements="Two people and a Phillips screwdriver, about 45 minutes"),
     "bookshelf", [("OBS-180", {"Height": "180 cm"}, 3200000, 4)]),
    ("oak", F, "furniture-storage", "Three-Drawer Unit", "Small storage unit that slides under a desk.",
     dict(material="Painted MDF", widthCm=42, depthCm=48, heightCm=58, weightKg=16, assemblyRequired=False,
          finish="Off-white", assemblyRequirements=None), "drawers",
     [("TDU-WH", {"Colour": "Off-white"}, 1450000, 0)])]


def seed(market: Marketplace, products: list = CORE + EXTRA) -> None:
    accounts = AccountRepository(market.database)
    if accounts.findAll():
        raise SystemExit("The database already has data. Run with --reset to start again.")
    drawAll(market.config.imageRoot)
    register = market.accounts.register

    staff = {}
    for email, name, role in (("admin@northfield.test", "Ngoc Admin", StaffRole.ADMINISTRATOR),
                              ("support@northfield.test", "Huy Support", StaffRole.SUPPORT),
                              ("manager@northfield.test", "Phuong Manager", StaffRole.MANAGER)):
        hashed = market.accounts._service.hashPassword(PASSWORD)
        account = accounts.save(Account(email=email, passwordHash=hashed, displayName=name,
                                        phoneNumber="0240000000", staffAccount=StaffAccount(roleName=role)))
        staff[role] = account.staffAccount.staffAccountId
    admin = staff[StaffRole.ADMINISTRATOR]
    register("customer@northfield.test", PASSWORD, "Linh Customer", "0901234567", "Customer")

    categories = {slug: market.products.saveCategory(Category(slug=slug, name=name)).categoryId
                  for slug, name in CATEGORIES}
    sellers = {}
    for email, (contact, shopName, address) in SHOPS.items():
        sellerId = register(email, PASSWORD, contact, "0912000000", "Seller", contact).seller.sellerId
        shop = market.seller.submitShop(sellerId, Shop(shopName=shopName, contactDetail=email, pickupAddress=address))
        market.moderation.reviewShop(admin, shop.shopId, "Approved", "")
        sellers[email.split("@")[0]] = sellerId

    for shop, kind, category, name, description, facts, image, variants in products:
        sellerId = sellers[shop]
        revision = market.seller.saveRevision(sellerId, ProductRevision(
            product=SUBTYPES[kind](productKind=kind),
            proposedFacts=json.dumps({"name": name, "description": description,
                                      "categoryId": categories[category], **facts}),
            variantChanges=json.dumps([{"sku": sku, "optionValues": options, "price": price}
                                       for sku, options, price, _ in variants]),
            imageReferences=json.dumps([f"{image}.jpg"])))
        market.seller.submitRevision(sellerId, revision.revisionId)
        market.moderation.reviewRevision(admin, revision.revisionId, "Approved", "")
        product = market.products.findById(revision.product.productId)
        for variant, (_, _, _, quantity) in zip(product.productVariant, variants):
            market.seller.updateStock(sellerId, variant.variantId, quantity, "Opening stock")


if __name__ == "__main__":
    from config import Config
    config = Config.fromEnvironment()
    if "--reset" in sys.argv:
        for path in (Path(config.databasePath), Path(config.databasePath).with_suffix(".evidence.db")):
            path.unlink(missing_ok=True)
    market = Marketplace(config)
    seed(market)
    createActivity(market, PASSWORD)
    print(f"Demo data is ready. Every demo account uses the password: {PASSWORD}")
