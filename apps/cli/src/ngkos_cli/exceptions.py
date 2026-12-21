"""Custom exception hierarchy for the ngkos application."""

from __future__ import annotations

__all__ = (
    "AccountNotFoundError",
    "BillNotFoundError",
    "BudgetNotFoundError",
    "CategoryNotFoundError",
    "DatabaseError",
    "DatabaseVersionError",
    "DuplicateRecordError",
    "InvalidInputError",
    "NgkosError",
    "ParentAmountExceededError",
    "PlanGroupNotFoundError",
    "PlanLinkNotFoundError",
    "PlanNotFoundError",
    "RecordNotFoundError",
    "TrackNotFoundError",
    "TransactionNotFoundError",
)


class NgkosError(Exception):
    """Base exception for all ngkos application errors."""


class InvalidInputError(NgkosError):
    """Raised when user input cannot be parsed or violates business rules."""


class ParentAmountExceededError(NgkosError):
    """Raised when adding or updating a child pushes total details above the parent amount."""

    def __init__(
        self,
        parent_id: int,
        parent_amount: int,
        new_allocated_amount: int,
    ) -> None:
        self.parent_id = parent_id
        self.parent_amount = parent_amount
        self.new_allocated_amount = new_allocated_amount
        self.excess_amount = new_allocated_amount - parent_amount
        formatted_new = f"Rp {new_allocated_amount:,}".replace(",", ".")
        formatted_parent = f"Rp {parent_amount:,}".replace(",", ".")
        formatted_excess = f"Rp {self.excess_amount:,}".replace(",", ".")
        super().__init__(
            f"Total detail ({formatted_new}) melebihi nominal induk #{parent_id} "
            f"({formatted_parent}) sebesar {formatted_excess}."
        )


class RecordNotFoundError(NgkosError):
    """Raised when a requested entity does not exist."""


class TransactionNotFoundError(RecordNotFoundError):
    """Raised when a transaction with a specific ID does not exist."""

    def __init__(self, transaction_id: int) -> None:
        super().__init__(f"Transaction #{transaction_id} not found.")
        self.transaction_id = transaction_id


class AccountNotFoundError(RecordNotFoundError):
    """Raised when an account cannot be found."""


class CategoryNotFoundError(RecordNotFoundError):
    """Raised when a category cannot be found."""


class BillNotFoundError(RecordNotFoundError):
    """Raised when a recurring bill cannot be found."""


class BudgetNotFoundError(RecordNotFoundError):
    """Raised when a budget entry cannot be found."""


class PlanGroupNotFoundError(RecordNotFoundError):
    """Raised when a plan group cannot be found."""


class PlanNotFoundError(RecordNotFoundError):
    """Raised when a purchase plan cannot be found."""


class PlanLinkNotFoundError(RecordNotFoundError):
    """Raised when a plan purchase link cannot be found."""


class TrackNotFoundError(RecordNotFoundError):
    """Raised when a transaction track cannot be found."""


class DuplicateRecordError(NgkosError):
    """Raised when inserting or updating creates a unique constraint conflict."""


class DatabaseError(NgkosError):
    """Raised when a database constraint or operation fails."""


class DatabaseVersionError(DatabaseError):
    """Raised when the database schema version is incompatible with this app."""
