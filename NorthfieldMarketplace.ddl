-- Northfield Marketplace: SQLite schema for the 23 persistent classes.
-- Types and nullability follow Table 4.1. Keys and UNIQUE rules follow Table 4.3.
-- Amounts are in the smallest currency unit. Dates are ISO 8601 UTC text.

CREATE TABLE Account (
  accountId    INTEGER PRIMARY KEY AUTOINCREMENT,
  email        TEXT NOT NULL UNIQUE,
  passwordHash TEXT NOT NULL,
  displayName  TEXT NOT NULL,
  phoneNumber  TEXT NOT NULL,
  status       TEXT NOT NULL
);

CREATE TABLE Customer (
  customerId     INTEGER PRIMARY KEY AUTOINCREMENT,
  accountId      INTEGER NOT NULL UNIQUE REFERENCES Account(accountId),
  name           TEXT NOT NULL,
  email          TEXT NOT NULL,
  phone          TEXT,
  defaultAddress TEXT,
  status         TEXT NOT NULL
);

CREATE TABLE Seller (
  sellerId            INTEGER PRIMARY KEY AUTOINCREMENT,
  accountId           INTEGER NOT NULL UNIQUE REFERENCES Account(accountId),
  businessContactName TEXT NOT NULL,
  contactName         TEXT NOT NULL,
  status              TEXT NOT NULL
);

CREATE TABLE StaffAccount (
  staffAccountId INTEGER PRIMARY KEY AUTOINCREMENT,
  accountId      INTEGER NOT NULL UNIQUE REFERENCES Account(accountId),
  roleName       TEXT NOT NULL,
  status         TEXT NOT NULL
);

CREATE TABLE Shop (
  shopId        INTEGER PRIMARY KEY AUTOINCREMENT,
  sellerId      INTEGER NOT NULL UNIQUE REFERENCES Seller(sellerId),
  shopName      TEXT NOT NULL,
  pickupAddress TEXT,
  reviewReason  TEXT,
  contactDetail TEXT NOT NULL,
  status        TEXT NOT NULL,
  createdAt     TEXT NOT NULL,
  saleStatus    TEXT NOT NULL
);

CREATE TABLE Category (
  categoryId INTEGER PRIMARY KEY AUTOINCREMENT,
  slug       TEXT NOT NULL UNIQUE,
  name       TEXT NOT NULL
);

CREATE TABLE Product (
  productId   INTEGER PRIMARY KEY AUTOINCREMENT,
  shopId      INTEGER NOT NULL REFERENCES Shop(shopId),
  categoryId  INTEGER NOT NULL REFERENCES Category(categoryId),
  name        TEXT NOT NULL,
  description TEXT NOT NULL,
  productKind TEXT NOT NULL CHECK (productKind IN ('Plant', 'Book', 'Electronics', 'Furniture')),
  published   INTEGER NOT NULL CHECK (published IN (0, 1)),
  UNIQUE (shopId, productId)
);

CREATE TABLE PlantProduct (
  productId       INTEGER PRIMARY KEY REFERENCES Product(productId),
  plantType       TEXT NOT NULL,
  lighRequirement TEXT NOT NULL,
  waterFrequency  TEXT NOT NULL,
  careLevel       TEXT NOT NULL,
  expectedHeight  REAL
);

CREATE TABLE BookProduct (
  productId INTEGER PRIMARY KEY REFERENCES Product(productId),
  isbn      TEXT,
  author    TEXT NOT NULL,
  publisher TEXT NOT NULL,
  pageCount INTEGER,
  language  TEXT NOT NULL,
  edition   TEXT NOT NULL
);

CREATE TABLE ElectronicsProduct (
  productId      INTEGER PRIMARY KEY REFERENCES Product(productId),
  brand          TEXT NOT NULL,
  model          TEXT NOT NULL,
  warrantyMonths INTEGER,
  compatibility  TEXT
);

CREATE TABLE FurnitureProduct (
  productId            INTEGER PRIMARY KEY REFERENCES Product(productId),
  material             TEXT NOT NULL,
  widthCm              INTEGER,
  depthCm              INTEGER,
  heightCm             REAL,
  weightKg             REAL,
  assemblyRequired     INTEGER CHECK (assemblyRequired IN (0, 1)),
  finish               TEXT NOT NULL,
  assemblyRequirements TEXT
);

CREATE TABLE ProductRevision (
  revisionId             INTEGER PRIMARY KEY AUTOINCREMENT,
  productId              INTEGER NOT NULL REFERENCES Product(productId),
  reviewerStaffAccountId INTEGER REFERENCES StaffAccount(staffAccountId),
  version                INTEGER NOT NULL,
  proposedFacts          TEXT NOT NULL CHECK (json_valid(proposedFacts)),
  variantChanges         TEXT NOT NULL CHECK (json_valid(variantChanges)),
  ImageReferences        TEXT NOT NULL CHECK (json_valid(ImageReferences)),
  status                 TEXT NOT NULL,
  submittedAt            TEXT,
  reviewReasons          TEXT,
  reviewAt               TEXT,
  UNIQUE (productId, version)
);

CREATE TABLE ProductVariant (
  variantId    INTEGER PRIMARY KEY AUTOINCREMENT,
  shopId       INTEGER NOT NULL,
  productId    INTEGER NOT NULL,
  sku          TEXT NOT NULL,
  skuKey       TEXT NOT NULL,
  optionValues TEXT NOT NULL CHECK (json_valid(optionValues)),
  price        REAL NOT NULL CHECK (price >= 0),
  saleStatus   TEXT NOT NULL,
  UNIQUE (shopId, skuKey),
  FOREIGN KEY (shopId, productId) REFERENCES Product(shopId, productId)
);

CREATE TABLE VariantStock (
  stockId      INTEGER PRIMARY KEY AUTOINCREMENT,
  variantId    INTEGER NOT NULL UNIQUE REFERENCES ProductVariant(variantId),
  saleableQty  INTEGER NOT NULL CHECK (saleableQty >= 0),
  heldQty      INTEGER NOT NULL CHECK (heldQty >= 0),
  committedQty INTEGER NOT NULL CHECK (committedQty >= 0),
  updateAt     TEXT NOT NULL,
  CHECK (heldQty + committedQty <= saleableQty)
);

CREATE TABLE Cart (
  cartId     INTEGER PRIMARY KEY AUTOINCREMENT,
  customerId INTEGER NOT NULL UNIQUE REFERENCES Customer(customerId),
  sessionKey TEXT,
  isActive   INTEGER NOT NULL CHECK (isActive IN (0, 1)),
  createdAt  TEXT NOT NULL,
  updatedAt  TEXT NOT NULL
);

CREATE TABLE CartItem (
  cartItemId INTEGER PRIMARY KEY AUTOINCREMENT,
  cartId     INTEGER NOT NULL REFERENCES Cart(cartId),
  variantId  INTEGER NOT NULL REFERENCES ProductVariant(variantId),
  quantity   INTEGER NOT NULL CHECK (quantity > 0),
  UNIQUE (cartId, variantId)
);

CREATE TABLE StockReservation (
  reservationId INTEGER PRIMARY KEY AUTOINCREMENT,
  cartId        INTEGER NOT NULL REFERENCES Cart(cartId),
  customerId    INTEGER NOT NULL REFERENCES Customer(customerId),
  shopId        INTEGER NOT NULL REFERENCES Shop(shopId),
  checkoutRef   TEXT NOT NULL UNIQUE,
  totalMinor    REAL NOT NULL CHECK (totalMinor >= 0),
  currency      TEXT NOT NULL,
  status        TEXT NOT NULL,
  createdAt     TEXT NOT NULL,
  expriresAt    TEXT NOT NULL
);

CREATE TABLE ReservationItem (
  reservationItemId INTEGER PRIMARY KEY AUTOINCREMENT,
  reservationId     INTEGER NOT NULL REFERENCES StockReservation(reservationId),
  stockId           INTEGER NOT NULL REFERENCES VariantStock(stockId),
  quantity          INTEGER NOT NULL CHECK (quantity > 0),
  unitPrice         REAL NOT NULL CHECK (unitPrice >= 0),
  skuSnapshot       TEXT NOT NULL,
  nameSnapshot      TEXT NOT NULL,
  optionSnapshot    TEXT NOT NULL CHECK (json_valid(optionSnapshot)),
  UNIQUE (reservationId, stockId)
);

-- The UML class Order maps to Orders because ORDER is an SQL keyword.
CREATE TABLE Orders (
  orderId          INTEGER PRIMARY KEY AUTOINCREMENT,
  reservationId    INTEGER NOT NULL UNIQUE REFERENCES StockReservation(reservationId),
  customerId       INTEGER NOT NULL REFERENCES Customer(customerId),
  shopId           INTEGER NOT NULL REFERENCES Shop(shopId),
  orderCode        TEXT NOT NULL UNIQUE,
  requestReference TEXT NOT NULL,
  createdAt        TEXT NOT NULL,
  status           TEXT NOT NULL,
  total            REAL NOT NULL CHECK (total >= 0),
  addressSnapshot  TEXT,
  receiverName     TEXT,
  receiverPhone    TEXT
);

CREATE TABLE OrderItem (
  orderItemId       INTEGER PRIMARY KEY AUTOINCREMENT,
  orderId           INTEGER NOT NULL REFERENCES Orders(orderId),
  variantId         INTEGER NOT NULL REFERENCES ProductVariant(variantId),
  reservationItemId INTEGER NOT NULL UNIQUE REFERENCES ReservationItem(reservationItemId),
  skuSnapshot       TEXT NOT NULL,
  nameSnapshot      TEXT NOT NULL,
  quantity          INTEGER NOT NULL CHECK (quantity > 0),
  unitPrice         REAL NOT NULL CHECK (unitPrice >= 0)
);

CREATE TABLE Payment (
  paymentId         INTEGER PRIMARY KEY AUTOINCREMENT,
  reservationId     INTEGER NOT NULL REFERENCES StockReservation(reservationId),
  orderId           INTEGER UNIQUE REFERENCES Orders(orderId),
  method            TEXT NOT NULL,
  amount            REAL,
  status            TEXT NOT NULL,
  providerReference TEXT UNIQUE,
  updatedAt         TEXT NOT NULL
);

CREATE TABLE SupportCase (
  supportCaseId     INTEGER PRIMARY KEY AUTOINCREMENT,
  orderId           INTEGER NOT NULL REFERENCES Orders(orderId),
  reason            TEXT NOT NULL,
  evidenceReference TEXT,
  sellerResponse    TEXT,
  status            TEXT NOT NULL,
  decision          TEXT,
  createdAt         TEXT NOT NULL
);

CREATE TABLE ProductFeedback (
  reviewId    INTEGER PRIMARY KEY AUTOINCREMENT,
  orderItemId INTEGER NOT NULL UNIQUE REFERENCES OrderItem(orderItemId),
  rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment     TEXT,
  createdAt   TEXT NOT NULL
);
