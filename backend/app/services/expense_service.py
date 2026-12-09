import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session, selectinload

from app.core.exceptions import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.security import utcnow
from app.database.models import Expense, ExpenseSplit, Trip, TripMember, User
from app.schemas.finance import (ExpenseCreate, ExpenseOut, ExpensePatch, ExpenseSummary, MemberBalance, SplitOut, SplitSpec, Transfer)
from app.services.access import ROLE_RANK, accepted_member_ids, get_trip_access
from app.services.money import allocate, q, settle_suggestions
from app.services.notification_service import notify
from app.websockets.hub import emit_trip

_LOAD = (selectinload(Expense.splits).selectinload(ExpenseSplit.user), selectinload(Expense.payer))


def expense_out(e: Expense) -> ExpenseOut:
    return ExpenseOut(
        id=e.id, trip_id=e.trip_id, title=e.title, category=e.category, amount=e.amount, currency=e.currency, paid_by=e.paid_by,
        paid_by_name=e.payer.full_name, created_by=e.created_by, expense_date=e.expense_date, notes=e.notes, created_at=e.created_at,
        splits=[SplitOut(id=s.id, user_id=s.user_id, full_name=s.user.full_name, share_amount=s.share_amount,
                         is_settled=s.is_settled, settled_at=s.settled_at) for s in e.splits])


def _resolve_shares(db: Session, trip_id: uuid.UUID, amount: Decimal, spec: SplitSpec) -> list[tuple[uuid.UUID, Decimal]]:
    members = accepted_member_ids(db, trip_id)
    if spec.split_type == "equal":
        ids = list(dict.fromkeys(spec.participant_ids or members))
        bad = [i for i in ids if i not in members]
        if bad:
            raise ValidationFailed("Every participant must be an accepted member of this trip.")
        return list(zip(ids, allocate(amount, [Decimal(1)] * len(ids))))
    shares = spec.splits or []
    ids = [s.user_id for s in shares]
    if len(set(ids)) != len(ids):
        raise ValidationFailed("A member appears twice in the split.")
    if any(i not in members for i in ids):
        raise ValidationFailed("Every participant must be an accepted member of this trip.")
    total = sum((q(s.share_amount) for s in shares), Decimal(0))
    if total != q(amount):
        raise ValidationFailed(f"Shares add up to {total} but the expense is {q(amount)}.", code="split_mismatch")
    return [(s.user_id, q(s.share_amount)) for s in shares]


def _rebuild(e: Expense, shares: list[tuple[uuid.UUID, Decimal]]) -> None:
    """Replace all splits. The payer's own share needs no settling, so it starts settled."""
    if any(s.is_settled and s.user_id != e.paid_by for s in e.splits):
        raise Conflict("Some shares are already settled. Mark them unsettled before changing the split.", code="has_settled_shares")
    e.splits.clear()
    object_session(e).flush()  # delete old rows before inserting new ones (unique expense_id+user_id)
    for uid, share in shares:
        mine = uid == e.paid_by
        e.splits.append(ExpenseSplit(user_id=uid, share_amount=share, is_settled=mine, settled_at=utcnow() if mine else None))


def _load(db: Session, expense_id: uuid.UUID) -> Expense:
    e = db.scalar(select(Expense).where(Expense.id == expense_id).options(*_LOAD))
    if e is None:
        raise NotFound("Expense not found.")
    return e


def _can_modify(member: TripMember, e: Expense, user: User) -> bool:
    # Owner: any expense. Editor: only expenses they created or paid. Viewer: none.
    return member.role == "owner" or (member.role == "editor" and user.id in (e.created_by, e.paid_by))


def _access_for(db: Session, user: User, e: Expense, *, write: bool) -> TripMember:
    _, member = get_trip_access(db, e.trip_id, user, "viewer")
    if write and not _can_modify(member, e, user):
        raise Forbidden("You can only change expenses you created or paid for (the owner can change any).")
    return member


def create_expense(db: Session, user: User, trip_id: uuid.UUID, data: ExpenseCreate) -> ExpenseOut:
    trip, _ = get_trip_access(db, trip_id, user, "editor")
    payer = data.paid_by or user.id
    if payer not in accepted_member_ids(db, trip_id):
        raise ValidationFailed("The payer must be an accepted member of this trip.")
    shares = _resolve_shares(db, trip_id, data.amount, data)
    e = Expense(trip_id=trip_id, paid_by=payer, created_by=user.id, title=data.title.strip(), category=data.category,
                amount=q(data.amount), currency=trip.currency, notes=data.notes)
    if data.expense_date:
        e.expense_date = data.expense_date
    db.add(e)
    db.flush()
    _rebuild(e, shares)  # single transaction: expense + all splits commit together
    for uid, share in shares:
        if uid != user.id:
            notify(db, uid, "expenses", "New expense", f"{user.full_name} added “{e.title}”. Your share: {trip.currency} {share}.", trip_id, f"/trips/{trip_id}/expenses")
    emit_trip(db, trip_id, "expense.changed", user.id)
    db.commit()
    return expense_out(_load(db, e.id))


def list_expenses(db: Session, user: User, trip_id: uuid.UUID, category: str | None, paid_by: uuid.UUID | None) -> list[ExpenseOut]:
    get_trip_access(db, trip_id, user)
    stmt = select(Expense).where(Expense.trip_id == trip_id).options(*_LOAD).order_by(Expense.expense_date.desc(), Expense.created_at.desc())
    if category:
        stmt = stmt.where(Expense.category == category)
    if paid_by:
        stmt = stmt.where(Expense.paid_by == paid_by)
    return [expense_out(e) for e in db.scalars(stmt)]


def get_expense(db: Session, user: User, expense_id: uuid.UUID) -> ExpenseOut:
    e = _load(db, expense_id)
    _access_for(db, user, e, write=False)
    return expense_out(e)


def update_expense(db: Session, user: User, expense_id: uuid.UUID, data: ExpensePatch) -> ExpenseOut:
    e = _load(db, expense_id)
    _access_for(db, user, e, write=True)
    ch = data.model_dump(exclude_unset=True, exclude={"split"})
    for k in ("title", "category", "amount", "paid_by", "expense_date"):
        if k in ch and ch[k] is None:
            raise ValidationFailed(f"{k} cannot be empty.")
    if "paid_by" in ch and ch["paid_by"] not in accepted_member_ids(db, e.trip_id):
        raise ValidationFailed("The payer must be an accepted member of this trip.")
    old_amount, old_payer = e.amount, e.paid_by
    for k, v in ch.items():
        setattr(e, k, q(v) if k == "amount" else v)
    if data.split is not None:
        _rebuild(e, _resolve_shares(db, e.trip_id, e.amount, data.split))
    elif e.amount != old_amount or e.paid_by != old_payer:
        weights = [s.share_amount for s in e.splits]  # keep everyone's proportion, re-fit to the new total
        _rebuild(e, list(zip([s.user_id for s in e.splits], allocate(e.amount, weights))))
    emit_trip(db, e.trip_id, "expense.changed", user.id)
    db.commit()
    return expense_out(_load(db, e.id))


def delete_expense(db: Session, user: User, expense_id: uuid.UUID) -> None:
    e = _load(db, expense_id)
    _access_for(db, user, e, write=True)
    emit_trip(db, e.trip_id, "expense.changed", user.id)
    db.delete(e)
    db.commit()


def replace_splits(db: Session, user: User, expense_id: uuid.UUID, spec: SplitSpec) -> ExpenseOut:
    e = _load(db, expense_id)
    _access_for(db, user, e, write=True)
    _rebuild(e, _resolve_shares(db, e.trip_id, e.amount, spec))
    emit_trip(db, e.trip_id, "expense.changed", user.id)
    db.commit()
    return expense_out(_load(db, e.id))


def _split_for(db: Session, user: User, split_id: uuid.UUID) -> tuple[ExpenseSplit, Expense]:
    s = db.get(ExpenseSplit, split_id)
    if s is None:
        raise NotFound("Split not found.")
    e = _load(db, s.expense_id)
    _access_for(db, user, e, write=False)
    return s, e


def set_settled(db: Session, user: User, split_id: uuid.UUID, settled: bool) -> ExpenseOut:
    s, e = _split_for(db, user, split_id)
    _, member = get_trip_access(db, e.trip_id, user)
    # Only the person who was paid (or the trip owner) can confirm a repayment.
    if user.id != e.paid_by and member.role != "owner":
        raise Forbidden("Only the person who paid, or the trip owner, can change settlement status.")
    if s.user_id == e.paid_by:
        raise ValidationFailed("The payer's own share is always settled.")
    s.is_settled, s.settled_at = settled, utcnow() if settled else None
    if settled and s.user_id != user.id:
        notify(db, s.user_id, "expenses", "Share settled", f"{user.full_name} marked your share of “{e.title}” as settled.", e.trip_id, f"/trips/{e.trip_id}/expenses")
    emit_trip(db, e.trip_id, "expense.changed", user.id)
    db.commit()
    return expense_out(_load(db, e.id))


def list_splits(db: Session, user: User, expense_id: uuid.UUID) -> list[SplitOut]:
    return get_expense(db, user, expense_id).splits


def summary(db: Session, user: User, trip_id: uuid.UUID) -> ExpenseSummary:
    trip, _ = get_trip_access(db, trip_id, user)
    expenses = list(db.scalars(select(Expense).where(Expense.trip_id == trip_id).options(*_LOAD)))
    paid, share, net = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
    by_cat: dict[str, Decimal] = defaultdict(Decimal)
    names: dict[uuid.UUID, str] = {}
    for e in expenses:
        paid[e.paid_by] += e.amount
        by_cat[e.category] += e.amount
        names[e.paid_by] = e.payer.full_name
        for s in e.splits:
            share[s.user_id] += s.share_amount
            names[s.user_id] = s.user.full_name
            if not s.is_settled and s.user_id != e.paid_by:  # an unsettled debt: s.user owes the payer
                net[s.user_id] -= s.share_amount
                net[e.paid_by] += s.share_amount
    for uid, n in db.execute(select(User.id, User.full_name).where(User.id.in_(accepted_member_ids(db, trip_id)))).all():
        names[uid] = n
    total = sum((e.amount for e in expenses), Decimal(0))
    balances = [MemberBalance(user_id=u, full_name=names[u], total_paid=paid[u], total_share=share[u], net_balance=net[u]) for u in names]
    transfers = [Transfer(from_user_id=a, from_name=names[a], to_user_id=b, to_name=names[b], amount=amt)
                 for a, b, amt in settle_suggestions({u: net[u] for u in names})]
    return ExpenseSummary(currency=trip.currency, total_budget=trip.total_budget, total_spent=total, budget_remaining=trip.total_budget - total,
                          over_budget=total > trip.total_budget > 0, by_category=dict(by_cat), balances=balances, suggested_settlements=transfers)
