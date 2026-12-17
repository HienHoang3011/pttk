"""The code must keep every class, attribute and operation of the class diagrams."""

import dataclasses
import importlib
import inspect
import json
import re
import unittest
from pathlib import Path

from infrastructure.Database import Database

DESIGN = json.loads((Path(__file__).parent / "design_signatures.json").read_text())
TABLES = """Account StaffAccount Customer Seller Shop Category Product PlantProduct BookProduct ElectronicsProduct
FurnitureProduct ProductVariant VariantStock ProductRevision Cart CartItem StockReservation ReservationItem Payment
Orders OrderItem SupportCase ProductFeedback""".split()


def camel(name):
    return re.sub(r"_(\w)", lambda m: m.group(1).upper(), name.strip("_"))


class DesignConformance(unittest.TestCase):

    def testClassesAndOperations(self):
        for name, design in DESIGN.items():
            with self.subTest(name):
                cls = getattr(importlib.import_module(design["module"]), name)
                if design.get("base"):
                    self.assertEqual(cls.__mro__[1].__name__, design["base"])
                for operation, parameters in design["operations"].items():
                    actual = [p for p in inspect.signature(getattr(cls, operation)).parameters if p != "self"]
                    wanted = [camel(p) for p in parameters]
                    self.assertEqual(actual[:len(wanted)], wanted, operation)

    def testDomainAttributes(self):
        for name, design in DESIGN.items():
            if not design["module"].startswith("domain"):
                continue
            cls = getattr(importlib.import_module(design["module"]), name)
            fields = {f.name for f in dataclasses.fields(cls)}
            for attribute in list(design["attributes"]) + list(design["associations"]):
                with self.subTest(f"{name}.{attribute}"):
                    self.assertIn(camel(attribute), fields)

    def testSchemaHasTheTwentyThreeTables(self):
        database = Database(":memory:")
        database.createSchema()
        rows = database.query("SELECT name FROM main.sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite%'")
        self.assertEqual({r["name"].lower() for r in rows}, {t.lower() for t in TABLES})

    def testLayersPointDownwards(self):
        forbidden = {"domain": ("application", "infrastructure", "presentation"),
                     "application": ("presentation",), "infrastructure": ("presentation",)}
        for layer, others in forbidden.items():
            for path in Path(layer).rglob("*.py"):
                for other in others:
                    self.assertNotRegex(path.read_text(), rf"(?m)^\s*(from|import) {other}\b", str(path))
