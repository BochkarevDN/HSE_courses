"""Модуль системы проката оборудования (ДЗ1)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import wraps
from typing import Any, Callable, TypeVar, cast


def _require_non_empty(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Поле '{field_name}' должно быть непустой строкой.")
    return value.strip()


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str = "EUR"

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal) or not self.amount.is_finite():
            raise TypeError("Поле 'amount' должно быть конечным числом Decimal.")
        _require_non_empty(self.currency, "currency")

    def __add__(self, other: object) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        if self.currency != other.currency:
            raise ValueError(
                f"Нельзя складывать суммы в разных валютах: {self.currency} и {other.currency}."
            )
        return Money(self.amount + other.amount, self.currency)

    def __mul__(self, multiplier: object) -> Money:
        if isinstance(multiplier, bool) or not isinstance(multiplier, int):
            return NotImplemented
        if multiplier < 0:
            raise ValueError("Множитель (количество дней) не может быть отрицательным.")
        return Money(self.amount * multiplier, self.currency)

    __rmul__ = __mul__

    def __str__(self) -> str:
        return f"{self.amount:.2f} {self.currency}"


EQUIPMENT_TYPES: dict[str, type[Equipment]] = {}


class Equipment(ABC):
    def __init__(self, *, equipment_id: str, name: str, daily_rate: Money) -> None:
        self._equipment_id = _require_non_empty(equipment_id, "equipment_id")
        self._name = _require_non_empty(name, "name")
        if not isinstance(daily_rate, Money):
            raise TypeError("Поле 'daily_rate' должно быть экземпляром Money.")
        if daily_rate.amount <= Decimal("0"):
            raise ValueError("Дневная ставка должна быть положительной.")
        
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
            f"({self.specifications()}) — {self._daily_rate}/day"
        )

    def mark_rented(self) -> None:
        if not self._is_available:
            raise ValueError(f"Оборудование '{self._equipment_id}' уже выдано в прокат.")
        self._is_available = False

    def mark_returned(self) -> None:
        if self._is_available:
            raise ValueError(f"Оборудование '{self._equipment_id}' не находится в прокате.")
        self._is_available = True


class WarrantyMixin:
    def __init__(self, *, warranty_months: int, **kwargs: Any) -> None:
        if isinstance(warranty_months, bool) or not isinstance(warranty_months, int):
            raise TypeError("Срок гарантии должен быть целым числом.")
        if warranty_months < 0:
            raise ValueError("Срок гарантии не может быть отрицательным.")
        self._warranty_months = warranty_months
        super().__init__(**kwargs)

    @property
    def warranty_months(self) -> int:
        return self._warranty_months

    def details(self) -> str:
        return f"{super().details()} | Warranty: {self._warranty_months} mo"  # type: ignore[misc]


class InventoryTagMixin:
    def __init__(self, *, inventory_tag: str, **kwargs: Any) -> None:
        self._inventory_tag = _require_non_empty(inventory_tag, "inventory_tag")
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
        if not issubclass(cls, Equipment):
            raise TypeError("Регистрировать можно только наследников Equipment.")
        EQUIPMENT_TYPES[key] = cls
        return cls

    return decorator


@register_equipment("camera")
class Camera(WarrantyMixin, InventoryTagMixin, Equipment):
    def __init__(self, *, sensor: str, **kwargs: Any) -> None:
        self._sensor = _require_non_empty(sensor, "sensor")
        super().__init__(**kwargs)

    @property
    def sensor(self) -> str:
        return self._sensor

    def specifications(self) -> str:
        return f"Sensor: {self._sensor}"


@register_equipment("laptop")
class Laptop(InventoryTagMixin, Equipment):
    def __init__(self, *, model: str, **kwargs: Any) -> None:
        self._model = _require_non_empty(model, "model")
        super().__init__(**kwargs)

    @property
    def model(self) -> str:
        return self._model

    def specifications(self) -> str:
        return f"Model: {self._model}"


def create_equipment(kind: str, **kwargs: Any) -> Equipment:
    if not isinstance(kind, str):
        raise ValueError("Тип оборудования должен быть строкой.")
    key = kind.strip().lower()
    equipment_cls = EQUIPMENT_TYPES.get(key)
    if equipment_cls is None:
        raise ValueError(f"Неизвестный тип оборудования: '{kind}'.")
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
        self._rental_id = _require_non_empty(rental_id, "rental_id")
        if not isinstance(customer, Customer):
            raise TypeError("Клиент должен быть экземпляром Customer.")
        if not isinstance(equipment, Equipment):
            raise TypeError("Оборудование должно быть экземпляром Equipment.")
        if planned_return_date < start_date:
            raise ValueError("Плановая дата возврата не может быть раньше даты начала.")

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
            raise ValueError(f"Прокат '{self._rental_id}' уже закрыт.")
        if returned_on < self._start_date:
            raise ValueError("Фактическая дата возврата не может быть раньше даты начала.")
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
            raise ValueError(f"Клиент '{customer.customer_id}' уже зарегистрирован.")
        self._customers[customer.customer_id] = customer

    def add_equipment(self, equipment: Equipment) -> None:
        if equipment.equipment_id in self._equipment:
            raise ValueError(f"Оборудование '{equipment.equipment_id}' уже добавлено.")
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
            raise ValueError(f"Прокат '{rental_id}' уже существует.")
        customer = self._customers.get(customer_id)
        if customer is None:
            raise ValueError(f"Клиент '{customer_id}' не найден.")
        equipment = self._equipment.get(equipment_id)
        if equipment is None:
            raise ValueError(f"Оборудование '{equipment_id}' не найдено.")
        if not equipment.is_available:
            raise ValueError(f"Оборудование '{equipment_id}' недоступно для проката.")

        rental = Rental(
            rental_id=rental_id,
            customer=customer,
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
        rental = self._rentals.get(rental_id)
        if rental is None:
            raise ValueError(f"Прокат '{rental_id}' не найден.")
        return rental

    def customer_rentals(self, customer_id: str) -> tuple[Rental, ...]:
        if customer_id not in self._customers:
            raise ValueError(f"Клиент '{customer_id}' не найден.")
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
    print(camera.details(), "| Стоимость:", rental.total_cost)
    print("Camera MRO:", Camera.__mro__)
