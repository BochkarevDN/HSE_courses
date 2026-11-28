"""Реализация системы проката оборудования (ДЗ1)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import wraps
from typing import Any, Callable, TypeVar, cast


def _require_non_empty(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str = "EUR"

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal) or not self.amount.is_finite():
            raise TypeError("amount must be a finite Decimal")
        _require_non_empty(self.currency, "currency")

    def __add__(self, other: object) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        if self.currency != other.currency:
            raise ValueError(
                f"Cannot add amounts in different currencies: "
                f"{self.currency} and {other.currency}"
            )
        return Money(self.amount + other.amount, self.currency)

    def __mul__(self, multiplier: object) -> Money:
        if isinstance(multiplier, bool) or not isinstance(multiplier, int):
            return NotImplemented
        if multiplier < 0:
            raise ValueError("Multiplier must be a non-negative integer")
        return Money(self.amount * multiplier, self.currency)

    __rmul__ = __mul__

    def __str__(self) -> str:
        return f"{self.amount:.2f} {self.currency}"


EQUIPMENT_TYPES: dict[str, type[Equipment]] = {}


class Equipment(ABC):
    def __init__(self, *, equipment_id: str, name: str, daily_rate: Money) -> None:
        _require_non_empty(equipment_id, "equipment_id")
        _require_non_empty(name, "name")
        if not isinstance(daily_rate, Money):
            raise TypeError("daily_rate must be a Money instance")
        if daily_rate.amount <= 0:
            raise ValueError("daily_rate must be positive")

        self._equipment_id = equipment_id
        self._name = name
        self._daily_rate = daily_rate
        self._is_available = True

    @property
    def equipment_id(self) -> str:
        return self._equipment_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def daily_rate(self) -> Money:
        return self._daily_rate

    @property
    def is_available(self) -> bool:
        return self._is_available

    @abstractmethod
    def specifications(self) -> str:
        raise NotImplementedError

    def details(self) -> str:
        return (
            f"{self._name} [{self._equipment_id}] "
            f"({self.specifications()}) - {self._daily_rate}/day"
        )

    def mark_rented(self) -> None:
        if not self._is_available:
            raise ValueError(f"Equipment {self._equipment_id} is already rented")
        self._is_available = False

    def mark_returned(self) -> None:
        if self._is_available:
            raise ValueError(f"Equipment {self._equipment_id} is not currently rented")
        self._is_available = True


class WarrantyMixin:
    def __init__(self, *, warranty_months: int, **kwargs: Any) -> None:
        if isinstance(warranty_months, bool) or not isinstance(warranty_months, int):
            raise TypeError("warranty_months must be an integer")
        if warranty_months < 0:
            raise ValueError("warranty_months must be non-negative")
        self._warranty_months = warranty_months
        super().__init__(**kwargs)

    @property
    def warranty_months(self) -> int:
        return self._warranty_months

    def details(self) -> str:
        return f"{super().details()} | Warranty: {self._warranty_months} mo"  # type: ignore[misc]


class InventoryTagMixin:
    def __init__(self, *, inventory_tag: str, **kwargs: Any) -> None:
        _require_non_empty(inventory_tag, "inventory_tag")
        self._inventory_tag = inventory_tag
        super().__init__(**kwargs)

    @property
    def inventory_tag(self) -> str:
        return self._inventory_tag

    def details(self) -> str:
        return f"{super().details()} | Tag: {self._inventory_tag}"  # type: ignore[misc]


E = TypeVar("E", bound=type[Equipment])


def register_equipment(kind: str) -> Callable[[E], E]:
    key = _require_non_empty(kind, "kind").strip().lower()

    def decorator(cls: E) -> E:
        EQUIPMENT_TYPES[key] = cls
        return cls

    return decorator


@register_equipment("camera")
class Camera(WarrantyMixin, InventoryTagMixin, Equipment):
    def __init__(self, *, sensor: str, **kwargs: Any) -> None:
        _require_non_empty(sensor, "sensor")
        self._sensor = sensor
        super().__init__(**kwargs)

    @property
    def sensor(self) -> str:
        return self._sensor

    def specifications(self) -> str:
        return f"Sensor: {self._sensor}"


@register_equipment("laptop")
class Laptop(InventoryTagMixin, Equipment):
    def __init__(self, *, model: str, **kwargs: Any) -> None:
        _require_non_empty(model, "model")
        self._model = model
        super().__init__(**kwargs)

    @property
    def model(self) -> str:
        return self._model

    def specifications(self) -> str:
        return f"Model: {self._model}"


def create_equipment(kind: str, **kwargs: Any) -> Equipment:
    if not isinstance(kind, str):
        raise ValueError(f"Unknown equipment type: {kind!r}")
    key = kind.strip().lower()
    equipment_cls = EQUIPMENT_TYPES.get(key)
    if equipment_cls is None:
        raise ValueError(f"Unknown equipment type: {kind!r}")
    return equipment_cls(**kwargs)


F = TypeVar("F", bound=Callable[..., Any])


def log_operation(func: F) -> F:
    @wraps(func)
    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        result = func(self, *args, **kwargs)
        self._operation_log.append(func.__name__)
        return result

    return cast(F, wrapper)


@dataclass(frozen=True)
class Customer:
    customer_id: str
    name: str
    email: str

    def __post_init__(self) -> None:
        _require_non_empty(self.customer_id, "customer_id")
        _require_non_empty(self.name, "name")
        _require_non_empty(self.email, "email")


class Rental:
    def __init__(
        self,
        rental_id: str,
        customer: Customer,
        equipment: Equipment,
        start_date: date,
        planned_return_date: date,
    ) -> None:
        _require_non_empty(rental_id, "rental_id")
        if planned_return_date < start_date:
            raise ValueError("planned_return_date cannot be earlier than start_date")

        self._rental_id = rental_id
        self._customer = customer
        self._equipment = equipment
        self._start_date = start_date
        self._planned_return_date = planned_return_date
        self._actual_return_date: date | None = None

    @property
    def rental_id(self) -> str:
        return self._rental_id

    @property
    def customer(self) -> Customer:
        return self._customer

    @property
    def equipment(self) -> Equipment:
        return self._equipment

    @property
    def is_closed(self) -> bool:
        return self._actual_return_date is not None

    @property
    def rental_days(self) -> int:
        end_date = (
            self._actual_return_date
            if self._actual_return_date is not None
            else self._planned_return_date
        )
        return max(1, (end_date - self._start_date).days)

    @property
    def total_cost(self) -> Money:
        return self._equipment.daily_rate * self.rental_days

    def close(self, returned_on: date) -> None:
        if self.is_closed:
            raise ValueError(f"Rental {self._rental_id} is already closed")
        if returned_on < self._start_date:
            raise ValueError("returned_on cannot be earlier than start_date")
        self._actual_return_date = returned_on


class RentalService:
    def __init__(self) -> None:
        self._customers: dict[str, Customer] = {}
        self._equipment: dict[str, Equipment] = {}
        self._rentals: dict[str, Rental] = {}
        self._operation_log: list[str] = []

    @property
    def operation_log(self) -> tuple[str, ...]:
        return tuple(self._operation_log)

    def register_customer(self, customer: Customer) -> None:
        if customer.customer_id in self._customers:
            raise ValueError(f"Customer {customer.customer_id} is already registered")
        self._customers[customer.customer_id] = customer

    def add_equipment(self, equipment: Equipment) -> None:
        if equipment.equipment_id in self._equipment:
            raise ValueError(f"Equipment {equipment.equipment_id} is already registered")
        self._equipment[equipment.equipment_id] = equipment

    @log_operation
    def create_rental(
        self,
        rental_id: str,
        customer_id: str,
        equipment_id: str,
        start_date: date,
        planned_return_date: date,
    ) -> Rental:
        if rental_id in self._rentals:
            raise ValueError(f"Rental {rental_id} already exists")
        if customer_id not in self._customers:
            raise ValueError(f"Unknown customer: {customer_id}")
        if equipment_id not in self._equipment:
            raise ValueError(f"Unknown equipment: {equipment_id}")

        equipment = self._equipment[equipment_id]
        if not equipment.is_available:
            raise ValueError(f"Equipment {equipment_id} is not available")

        rental = Rental(
            rental_id=rental_id,
            customer=self._customers[customer_id],
            equipment=equipment,
            start_date=start_date,
            planned_return_date=planned_return_date,
        )
        equipment.mark_rented()
        self._rentals[rental_id] = rental
        return rental

    @log_operation
    def return_rental(self, rental_id: str, returned_on: date) -> Rental:
        rental = self.get_rental(rental_id)
        rental.close(returned_on)
        rental.equipment.mark_returned()
        return rental

    def get_rental(self, rental_id: str) -> Rental:
        if rental_id not in self._rentals:
            raise ValueError(f"Unknown rental: {rental_id}")
        return self._rentals[rental_id]

    def customer_rentals(self, customer_id: str) -> tuple[Rental, ...]:
        if customer_id not in self._customers:
            raise ValueError(f"Unknown customer: {customer_id}")
        return tuple(
            rental
            for rental in self._rentals.values()
            if rental.customer.customer_id == customer_id
        )


if __name__ == "__main__":
    service = RentalService()
    customer = Customer("C-001", "Alex Smith", "alex@example.org")
    camera = create_equipment(
        "camera",
        equipment_id="EQ-001",
        name="Mirrorless camera",
        daily_rate=Money(Decimal("25.00")),
        sensor="APS-C",
        warranty_months=24,
        inventory_tag="INV-001",
    )
    service.register_customer(customer)
    service.add_equipment(camera)
    rental = service.create_rental(
        "R-001", "C-001", "EQ-001", date(2026, 11, 20), date(2026, 11, 23)
    )
    print(camera.details(), "| Total:", rental.total_cost)
    print("Camera MRO:", Camera.__mro__)
