"""SQLite persistence operations for plan groups, plans, and purchase links."""

from __future__ import annotations

import sqlite3

from ngkos_cli.domain.models import (
    NewPlan,
    Plan,
    PlanFilter,
    PlanGroup,
    PlanGroupSummary,
    PlanLink,
)
from ngkos_cli.exceptions import (
    DatabaseError,
    DuplicateRecordError,
    PlanGroupNotFoundError,
    PlanLinkNotFoundError,
    PlanNotFoundError,
)
from ngkos_cli.storage.sqlite.connection import SqliteConnectionManager
from ngkos_cli.storage.sqlite.mappers import (
    row_to_plan,
    row_to_plan_group,
    row_to_plan_group_summary,
    row_to_plan_link,
)

__all__ = ("SqlitePlanStore",)


class SqlitePlanStore:
    """SQLite store for purchase plan groups, plans, and links."""

    def __init__(self, db: SqliteConnectionManager) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Plan Groups
    # ------------------------------------------------------------------

    def list_plan_groups(self, include_archived: bool = False) -> list[PlanGroup]:
        """List purchase plan groups ordered by archive state, sort order, and name."""
        where = "" if include_archived else "WHERE is_archived = 0"
        with self._db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT id, name, description, target_month, is_archived,
                       sort_order, created_at, updated_at
                FROM plan_groups
                {where}
                ORDER BY is_archived ASC, sort_order ASC, name ASC
                """
            ).fetchall()
        return [row_to_plan_group(row) for row in rows]

    def list_plan_group_summaries(self, include_archived: bool = False) -> list[PlanGroupSummary]:
        """List plan groups with aggregated item counts and budget totals."""
        where = "" if include_archived else "WHERE is_archived = 0"
        with self._db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    group_id, group_name, description, target_month,
                    is_archived, sort_order, total_items,
                    planned_count, bought_count, skipped_count,
                    planned_min_total, planned_max_total, actual_spent_total
                FROM v_plan_groups_summary
                {where}
                """
            ).fetchall()
        return [row_to_plan_group_summary(row) for row in rows]

    def get_plan_group(self, group_id: int) -> PlanGroup:
        """Fetch a plan group by ID."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT id, name, description, target_month, is_archived,
                       sort_order, created_at, updated_at
                FROM plan_groups
                WHERE id = ?
                """,
                (group_id,),
            ).fetchone()
        if row is None:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return row_to_plan_group(row)

    def create_plan_group(
        self,
        name: str,
        *,
        description: str = "",
        target_month: str | None = None,
        sort_order: int = 0,
    ) -> PlanGroup:
        """Create a new plan group."""
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO plan_groups (name, description, target_month, sort_order)
                    VALUES (?, ?, ?, ?)
                    """,
                    (name.strip(), description.strip(), target_month, sort_order),
                )
                group_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DuplicateRecordError(f"Grup plan '{name}' sudah ada.") from err
        if group_id is None:
            raise DatabaseError("Failed to create plan group.")
        return self.get_plan_group(int(group_id))

    def update_plan_group(
        self,
        group_id: int,
        *,
        name: str,
        description: str,
        target_month: str | None,
        sort_order: int,
    ) -> PlanGroup:
        """Update metadata for an existing plan group."""
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE plan_groups
                    SET name = ?, description = ?, target_month = ?, sort_order = ?
                    WHERE id = ?
                    """,
                    (
                        name.strip(),
                        description.strip(),
                        target_month,
                        sort_order,
                        group_id,
                    ),
                )
        except sqlite3.IntegrityError as err:
            raise DuplicateRecordError(f"Grup plan '{name}' sudah ada.") from err
        if cursor.rowcount == 0:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return self.get_plan_group(group_id)

    def toggle_plan_group_archive(self, group_id: int) -> PlanGroup:
        """Toggle `is_archived` flag on a plan group."""
        with self._db.connection() as conn:
            cursor = conn.execute(
                "UPDATE plan_groups "
                "SET is_archived = CASE WHEN is_archived = 1 THEN 0 ELSE 1 END "
                "WHERE id = ?",
                (group_id,),
            )
        if cursor.rowcount == 0:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return self.get_plan_group(group_id)

    def delete_plan_group(self, group_id: int) -> PlanGroup:
        """Delete a plan group (plans inside remain ungrouped with NULL `group_id`)."""
        existing = self.get_plan_group(group_id)
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM plan_groups WHERE id = ?", (group_id,))
        if cursor.rowcount == 0:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return existing

    # ------------------------------------------------------------------
    # Plans
    # ------------------------------------------------------------------

    def list_plans(self, filters: PlanFilter | None = None) -> list[Plan]:
        """List purchase plans filtered by group, status, priority, or search text."""
        f = filters or PlanFilter()
        clauses: list[str] = []
        params: list[object] = []

        if not f.include_archived_groups and f.group_id is None:
            clauses.append("(v.group_id IS NULL OR COALESCE(pg.is_archived, 0) = 0)")
        if f.group_id is not None:
            clauses.append("v.group_id = ?")
            params.append(f.group_id)
        if f.status is not None:
            clauses.append("v.status = ?")
            params.append(f.status)
        if f.priority is not None:
            clauses.append("v.priority = ?")
            params.append(f.priority)
        if f.search:
            like = f"%{f.search.strip()}%"
            clauses.append("(v.name LIKE ? OR v.note LIKE ? OR COALESCE(v.group_name, '') LIKE ?)")
            params.extend((like, like, like))

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT v.*
                FROM v_plans_detail v
                LEFT JOIN plan_groups pg ON pg.id = v.group_id
                {where}
                ORDER BY
                    CASE v.status
                        WHEN 'planned' THEN 0
                        WHEN 'bought' THEN 1
                        ELSE 2
                    END ASC,
                    CASE v.priority
                        WHEN 'high' THEN 0
                        WHEN 'medium' THEN 1
                        ELSE 2
                    END ASC,
                    v.id DESC
                """,
                params,
            ).fetchall()
        return [row_to_plan(row) for row in rows]

    def get_plan(self, plan_id: int) -> Plan:
        """Fetch a single purchase plan detail row by ID."""
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM v_plans_detail WHERE id = ?",
                (plan_id,),
            ).fetchone()
        if row is None:
            raise PlanNotFoundError(f"Plan #{plan_id} not found.")
        return row_to_plan(row)

    def create_plan(self, data: NewPlan) -> Plan:
        """Create a new purchase plan."""
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO plans (
                        group_id, name, quantity, min_budget, max_budget,
                        actual_price, status, priority, category_id, account_id,
                        transaction_id, target_date, purchased_at, note
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.group_id,
                        data.name.strip(),
                        data.quantity,
                        data.min_budget,
                        data.max_budget,
                        data.actual_price,
                        data.status,
                        data.priority,
                        data.category_id,
                        data.account_id,
                        data.transaction_id,
                        None if data.target_date is None else data.target_date.isoformat(),
                        None if data.purchased_at is None else data.purchased_at.isoformat(),
                        data.note.strip(),
                    ),
                )
                plan_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to create plan: {err}") from err
        if plan_id is None:
            raise DatabaseError("Failed to create plan.")
        return self.get_plan(int(plan_id))

    def update_plan(self, plan_id: int, data: NewPlan) -> Plan:
        """Update an existing purchase plan."""
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE plans
                    SET group_id = ?, name = ?, quantity = ?, min_budget = ?, max_budget = ?,
                        actual_price = ?, status = ?, priority = ?, category_id = ?,
                        account_id = ?, transaction_id = ?, target_date = ?,
                        purchased_at = ?, note = ?
                    WHERE id = ?
                    """,
                    (
                        data.group_id,
                        data.name.strip(),
                        data.quantity,
                        data.min_budget,
                        data.max_budget,
                        data.actual_price,
                        data.status,
                        data.priority,
                        data.category_id,
                        data.account_id,
                        data.transaction_id,
                        None if data.target_date is None else data.target_date.isoformat(),
                        None if data.purchased_at is None else data.purchased_at.isoformat(),
                        data.note.strip(),
                        plan_id,
                    ),
                )
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to update plan: {err}") from err
        if cursor.rowcount == 0:
            raise PlanNotFoundError(f"Plan #{plan_id} not found.")
        return self.get_plan(plan_id)

    def delete_plan(self, plan_id: int) -> Plan:
        """Delete a purchase plan and its cascade-linked URLs."""
        existing = self.get_plan(plan_id)
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        if cursor.rowcount == 0:
            raise PlanNotFoundError(f"Plan #{plan_id} not found.")
        return existing

    # ------------------------------------------------------------------
    # Plan Links
    # ------------------------------------------------------------------

    def list_plan_links(self, plan_id: int) -> list[PlanLink]:
        """List purchase links attached to a plan, primary first."""
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, plan_id, title, url, listed_price, is_primary, created_at
                FROM plan_links
                WHERE plan_id = ?
                ORDER BY is_primary DESC, id ASC
                """,
                (plan_id,),
            ).fetchall()
        return [row_to_plan_link(row) for row in rows]

    def get_plan_link(self, link_id: int) -> PlanLink:
        """Fetch a single purchase link by ID."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT id, plan_id, title, url, listed_price, is_primary, created_at
                FROM plan_links
                WHERE id = ?
                """,
                (link_id,),
            ).fetchone()
        if row is None:
            raise PlanLinkNotFoundError(f"Plan link #{link_id} not found.")
        return row_to_plan_link(row)

    def add_plan_link(
        self,
        plan_id: int,
        url: str,
        *,
        title: str = "",
        listed_price: int | None = None,
        is_primary: bool = False,
    ) -> PlanLink:
        """Add a purchase link to a plan, enforcing single primary link per plan."""
        try:
            with self._db.connection() as conn:
                if is_primary:
                    conn.execute(
                        "UPDATE plan_links SET is_primary = 0 WHERE plan_id = ?",
                        (plan_id,),
                    )
                cursor = conn.execute(
                    """
                    INSERT INTO plan_links (plan_id, title, url, listed_price, is_primary)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        plan_id,
                        title.strip(),
                        url.strip(),
                        listed_price,
                        1 if is_primary else 0,
                    ),
                )
                link_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to add plan link: {err}") from err
        if link_id is None:
            raise DatabaseError("Failed to add plan link.")
        return self.get_plan_link(int(link_id))

    def set_primary_plan_link(self, link_id: int) -> PlanLink:
        """Mark a purchase link as the primary link for its plan."""
        link = self.get_plan_link(link_id)
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE plan_links SET is_primary = 0 WHERE plan_id = ?",
                (link.plan_id,),
            )
            conn.execute(
                "UPDATE plan_links SET is_primary = 1 WHERE id = ?",
                (link_id,),
            )
        return self.get_plan_link(link_id)

    def delete_plan_link(self, link_id: int) -> PlanLink:
        """Delete a purchase link by ID."""
        existing = self.get_plan_link(link_id)
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM plan_links WHERE id = ?", (link_id,))
        if cursor.rowcount == 0:
            raise PlanLinkNotFoundError(f"Plan link #{link_id} not found.")
        return existing
