"""Автоматические тесты для системы проката оборудования (ДЗ1)."""
from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from dz1_starter import (
    EQUIPMENT_TYPES,
    Camera,
    Customer,
    Equipment,
    InventoryTagMixin,
    Laptop,
    Money,
    RentalService,
    WarrantyMixin,
    create_equipment,
)


class TestMoney(unittest.TestCase):
    def test_str_and_addition(self) -> None:
        m1 = Money(Decimal("25.00"), "EUR")
        m2 = Money(Decimal("10.50"), "EUR")
        self.assertEqual(str(m1), "25.00 EUR")
        self.assertEqual(m1 + m2, Money(Decimal("35.50"), "EUR"))

    def test_addition_different_currencies_raises(self) -> None:
        with self.assertRaises(ValueError):
            _ = Money(Decimal("10.00"), "EUR") + Money(Decimal("10.00"), "USD")

    def test_addition_invalid_type_returns_not_implemented(self) -> None:
        m = Money(Decimal("10.00"))
        with self.assertRaises(TypeError):
            _ = m + 5  # type: ignore[operator]

    def test_multiplication_both_sides(self) -> None:
        rate = Money(Decimal("25.00"), "EUR")
        self.assertEqual(rate * 3, Money(Decimal("75.00"), "EUR"))
        self.assertEqual(3 * rate, Money(Decimal("75.00"), "EUR"))
        self.assertEqual(rate * 0, Money(Decimal("0.00"), "EUR"))

    def test_multiplication_invalid_values(self) -> None:
        rate = Money(Decimal("25.00"), "EUR")
        with self.assertRaises(ValueError):
            _ = rate * -2
        with self.assertRaises(TypeError):
            _ = rate * 1.5  # type: ignore[operator]
        with self.assertRaises(TypeError):
            _ = rate * True  # type: ignore[operator]


class TestEquipmentAndMRO(unittest.TestCase):
    def test_cannot_instantiate_abc(self) -> None:
        with self.assertRaises(TypeError):
            Equipment(  # type: ignore[abstract]
                equipment_id="EQ-0",
                name="Base",
                daily_rate=Money(Decimal("10.00")),
            )

    def test_registry_and_factory(self) -> None:
        self.assertIn("camera", EQUIPMENT_TYPES)
        self.assertIn("laptop", EQUIPMENT_TYPES)

        cam = create_equipment(
            "camera",
            equipment_id="EQ-1",
            name="Sony A7",
            daily_rate=Money(Decimal("40.00")),
            sensor="Full Frame",
            warranty_months=24,
            inventory_tag="INV-101",
        )
        self.assertIsInstance(cam, Camera)
        self.assertIn("Sensor: Full Frame", cam.details())
        self.assertIn("Tag: INV-101", cam.details())
        self.assertIn("Warranty: 24 mo", cam.details())

        lap = create_equipment(
            "laptop",
            equipment_id="EQ-2",
            name="Workstation",
            daily_rate=Money(Decimal("30.00")),
            model="ThinkPad X1",
            inventory_tag="INV-102",
        )
        self.assertIsInstance(lap, Laptop)
        self.assertIn("Model: ThinkPad X1", lap.details())

    def test_unknown_equipment_type_raises(self) -> None:
        with self.assertRaises(ValueError):
            create_equipment("drone", equipment_id="EQ-9", name="DJI", daily_rate=Money(Decimal("50.00")))

    def test_camera_mro_order(self) -> None:
        self.assertEqual(
            Camera.__mro__[:4],
            (Camera, WarrantyMixin, InventoryTagMixin, Equipment),
        )

    def test_invalid_equipment_fields(self) -> None:
        with self.assertRaises(ValueError):
            create_equipment(
                "laptop",
                equipment_id="",
                name="Laptop",
                daily_rate=Money(Decimal("10.00")),
                model="M1",
                inventory_tag="INV-1",
            )
        with self.assertRaises(ValueError):
            create_equipment(
                "laptop",
                equipment_id="EQ-3",
                name="Laptop",
                daily_rate=Money(Decimal("0.00")),
                model="M1",
                inventory_tag="INV-1",
            )


class TestRentalService(unittest.TestCase):
    def setUp(self) -> None:
        self.service = RentalService()
        self.customer = Customer("C-1", "Alice", "alice@example.org")
        self.camera = create_equipment(
            "camera",
            equipment_id="EQ-1",
            name="Mirrorless",
            daily_rate=Money(Decimal("25.00")),
            sensor="APS-C",
            warranty_months=12,
            inventory_tag="INV-1",
        )
        self.service.register_customer(self.customer)
        self.service.add_equipment(self.camera)

    def test_customer_validation_and_duplicates(self) -> None:
        with self.assertRaises(ValueError):
            Customer("", "Bob", "bob@example.org")
        with self.assertRaises(ValueError):
            self.service.register_customer(self.customer)
        with self.assertRaises(ValueError):
            self.service.add_equipment(self.camera)

    def test_rental_lifecycle_cost_and_logging(self) -> None:
        self.assertTrue(self.camera.is_available)

        rental = self.service.create_rental(
            "R-1", "C-1", "EQ-1", date(2026, 11, 20), date(2026, 11, 23)
        )
        self.assertFalse(self.camera.is_available)
        self.assertEqual(rental.rental_days, 3)
        self.assertEqual(rental.total_cost, Money(Decimal("75.00")))
        self.assertFalse(rental.is_closed)

        self.service.return_rental("R-1", date(2026, 11, 25))
        self.assertTrue(rental.is_closed)
        self.assertTrue(self.camera.is_available)
        self.assertEqual(rental.rental_days, 5)
        self.assertEqual(rental.total_cost, Money(Decimal("125.00")))

        self.assertEqual(self.service.operation_log, ("create_rental", "return_rental"))
        self.assertEqual(self.service.create_rental.__name__, "create_rental")
        self.assertEqual(self.service.customer_rentals("C-1"), (rental,))

    def test_same_day_rental_charges_one_day(self) -> None:
        rental = self.service.create_rental(
            "R-2", "C-1", "EQ-1", date(2026, 11, 20), date(2026, 11, 20)
        )
        self.assertEqual(rental.rental_days, 1)
        self.assertEqual(rental.total_cost, Money(Decimal("25.00")))

    def test_edge_cases(self) -> None:
        with self.assertRaises(ValueError):
            self.service.create_rental("R-X", "C-999", "EQ-1", date(2026, 11, 20), date(2026, 11, 21))
        with self.assertRaises(ValueError):
            self.service.create_rental("R-X", "C-1", "EQ-999", date(2026, 11, 20), date(2026, 11, 21))

        with self.assertRaises(ValueError):
            self.service.create_rental("R-X", "C-1", "EQ-1", date(2026, 11, 20), date(2026, 11, 19))

        self.service.create_rental("R-1", "C-1", "EQ-1", date(2026, 11, 20), date(2026, 11, 22))

        with self.assertRaises(ValueError):
            self.service.create_rental("R-2", "C-1", "EQ-1", date(2026, 11, 21), date(2026, 11, 23))

        with self.assertRaises(ValueError):
            self.service.create_rental("R-1", "C-1", "EQ-1", date(2026, 11, 21), date(2026, 11, 23))

        with self.assertRaises(ValueError):
            self.service.return_rental("R-1", date(2026, 11, 19))

        self.service.return_rental("R-1", date(2026, 11, 22))
        with self.assertRaises(ValueError):
            self.service.return_rental("R-1", date(2026, 11, 22))


if __name__ == "__main__":
    unittest.main()
