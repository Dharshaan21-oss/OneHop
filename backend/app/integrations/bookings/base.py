"""Booking provider adapters.

OneHop currently keeps *booking records* that people type in. Nothing here reserves anything.
To add a real provider later (a hotel/flight/activity API), implement `BookingProvider`, register it in
`PROVIDERS`, and keep the credentials in environment variables. Until a provider is configured, calling its
reservation methods raises ProviderNotConfigured instead of pretending to book.
"""
from dataclasses import dataclass
from typing import Protocol


class ProviderNotConfigured(Exception):
    pass


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    kind: str  # record_keeping | flights | hotels | activities
    supports_reservations: bool
    configured: bool


class BookingProvider(Protocol):
    info: ProviderInfo

    def create_reservation(self, **details) -> dict: ...
    def cancel_reservation(self, reference: str) -> None: ...


class InternalRecordProvider:
    """The only provider today: the user enters details, OneHop stores them. No external confirmation exists."""
    info = ProviderInfo(name="internal", kind="record_keeping", supports_reservations=False, configured=True)

    def create_reservation(self, **details) -> dict:
        raise ProviderNotConfigured("OneHop does not make real reservations. Book with the provider, then save the details here.")

    def cancel_reservation(self, reference: str) -> None:
        raise ProviderNotConfigured("OneHop cannot cancel with an external provider. Cancel with the provider, then mark the record cancelled.")


PROVIDERS: dict[str, BookingProvider] = {"internal": InternalRecordProvider()}
