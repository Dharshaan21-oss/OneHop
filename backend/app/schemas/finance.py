from decimal import Decimal
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORM, Currency, Money, NonNegMoney, PositiveMoney, http_url

EXPENSE_CATEGORIES = ["Food", "Accommodation", "Transport", "Activities", "Shopping", "Other"]


class SplitShare(BaseModel):
    user_id: uuid.UUID
    share_amount: NonNegMoney


class SplitSpec(BaseModel):
    """equal: split among participant_ids (default: all accepted members). custom: explicit shares."""
    split_type: Literal["equal", "custom"] = "equal"
    participant_ids: list[uuid.UUID] | None = None
    splits: list[SplitShare] | None = None

    @model_validator(mode="after")
    def _shape(self):
        if self.split_type == "custom" and not self.splits:
            raise ValueError("custom split requires 'splits'.")
        if self.split_type == "equal" and self.participant_ids is not None and not self.participant_ids:
            raise ValueError("participant_ids cannot be empty.")
        return self


class ExpenseCreate(SplitSpec):
    title: str = Field(min_length=1, max_length=180)
    category: str = Field(min_length=1, max_length=80)
    amount: PositiveMoney
    paid_by: uuid.UUID | None = None  # default: the caller
    expense_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    currency: Currency = "INR"


class ExpensePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    amount: PositiveMoney | None = None
    paid_by: uuid.UUID | None = None
    expense_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    split: SplitSpec | None = None


class SplitOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    share_amount: Money
    is_settled: bool
    settled_at: datetime | None


class ExpenseOut(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    title: str
    category: str
    amount: Money
    currency: str
    paid_by: uuid.UUID
    paid_by_name: str
    created_by: uuid.UUID | None
    expense_date: date
    notes: str | None
    created_at: datetime
    splits: list[SplitOut]


class SplitPatch(BaseModel):
    is_settled: bool


class MemberBalance(BaseModel):
    user_id: uuid.UUID
    full_name: str
    total_paid: Money
    total_share: Money
    net_balance: Money  # unsettled amounts only: >0 is owed to them, <0 they owe


class Transfer(BaseModel):
    from_user_id: uuid.UUID
    from_name: str
    to_user_id: uuid.UUID
    to_name: str
    amount: Money


class ExpenseSummary(BaseModel):
    currency: str
    total_budget: Money
    total_spent: Money
    budget_remaining: Money
    over_budget: bool
    by_category: dict[str, Money]
    balances: list[MemberBalance]
    suggested_settlements: list[Transfer]


BookingCategory = Literal["flight", "hotel", "transport", "activity", "other"]
BookingStatus = Literal["confirmed", "pending", "cancelled", "completed"]


class BookingIn(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    category: BookingCategory
    provider: str | None = Field(default=None, max_length=180)
    booking_reference: str | None = Field(default=None, max_length=120)
    amount: NonNegMoney = Decimal("0")
    currency: Currency = "INR"
    booking_date: date | None = None
    start_datetime: datetime | None = None
    end_datetime: datetime | None = None
    status: BookingStatus = "pending"
    provider_url: str | None = None
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("provider_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return http_url(v)

    @model_validator(mode="after")
    def _dt(self):
        if self.start_datetime and self.end_datetime and self.end_datetime < self.start_datetime:
            raise ValueError("end_datetime must not be before start_datetime.")
        return self


class BookingPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    category: BookingCategory | None = None
    provider: str | None = None
    booking_reference: str | None = None
    amount: NonNegMoney | None = None
    booking_date: date | None = None
    start_datetime: datetime | None = None
    end_datetime: datetime | None = None
    status: BookingStatus | None = None
    provider_url: str | None = None
    notes: str | None = None

    @field_validator("provider_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return http_url(v)


class BookingOut(ORM):
    id: uuid.UUID
    trip_id: uuid.UUID
    title: str
    category: str
    provider: str | None
    booking_reference: str | None
    amount: Money
    currency: str
    booking_date: date | None
    start_datetime: datetime | None
    end_datetime: datetime | None
    status: str
    provider_url: str | None
    notes: str | None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    # Honest labelling: this is a record someone typed in. OneHop has NOT confirmed it with an airline/hotel/etc.
    record_type: str = "internal_record"
    externally_verified: bool = False
    confirmation_note: str = "User-entered record. Not verified with the provider."
