"""Small query boundary, independent of HTTP and SQL drivers."""

from contextlib import AbstractContextManager
from datetime import date
from typing import Protocol

from smartsupply.inventory.policy import Signal


class StoreUnavailable(Exception):
    """Connection or query timeout."""


class Store(Protocol):
    snapshot: str

    def ready(self) -> bool: ...
    def page(
        self,
        resource: str,
        limit: int,
        offset: int,
        *,
        start: date | None = None,
        end: date | None = None,
        **filters: str | None,
    ) -> list[dict]: ...
    def models(self) -> list[str]: ...
    def analytics(self, start: date, end: date, sku: str | None) -> dict: ...
    def daily(self, start: date, end: date, sku: str | None) -> dict[date, int]: ...
    def signal(self, sku: str, origin: date) -> Signal | None: ...


class Factory(Protocol):
    def __call__(self) -> AbstractContextManager[Store]: ...
