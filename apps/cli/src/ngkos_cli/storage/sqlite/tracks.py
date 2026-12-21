"""SQLite persistence operations for transaction tracks and category links."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Sequence

from ngkos_cli.domain.models import Category, Track
from ngkos_cli.exceptions import DatabaseError, DuplicateRecordError, TrackNotFoundError
from ngkos_cli.storage.sqlite.connection import SqliteConnectionManager
from ngkos_cli.storage.sqlite.mappers import row_to_category, row_to_track

__all__ = ("SqliteTrackStore",)


class SqliteTrackStore:
    """SQLite store for virtual transaction tracks and their linked categories."""

    def __init__(self, db: SqliteConnectionManager) -> None:
        self._db = db

    def list_tracks(self) -> list[Track]:
        """List all tracks ordered by sort order and name, including linked category IDs."""
        with self._db.connection() as conn:
            track_rows = conn.execute(
                """
                SELECT id, name, description, sort_order, created_at, updated_at
                FROM tracks
                ORDER BY sort_order ASC, name ASC
                """
            ).fetchall()
            link_rows = conn.execute(
                """
                SELECT tc.track_id, tc.category_id
                FROM track_categories tc
                JOIN categories c ON c.id = tc.category_id
                ORDER BY c.type ASC, c.name ASC
                """
            ).fetchall()

        links_by_track: defaultdict[int, list[int]] = defaultdict(list)
        for link in link_rows:
            links_by_track[int(link["track_id"])].append(int(link["category_id"]))

        return [
            row_to_track(row, tuple(links_by_track.get(int(row["id"]), ()))) for row in track_rows
        ]

    def get_track(self, track_id: int) -> Track:
        """Fetch a single track by ID along with its linked category IDs."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT id, name, description, sort_order, created_at, updated_at
                FROM tracks
                WHERE id = ?
                """,
                (track_id,),
            ).fetchone()
            if row is None:
                raise TrackNotFoundError(f"Track #{track_id} not found.")
            link_rows = conn.execute(
                """
                SELECT tc.category_id
                FROM track_categories tc
                JOIN categories c ON c.id = tc.category_id
                WHERE tc.track_id = ?
                ORDER BY c.type ASC, c.name ASC
                """,
                (track_id,),
            ).fetchall()

        category_ids = tuple(int(link["category_id"]) for link in link_rows)
        return row_to_track(row, category_ids)

    def create_track(
        self,
        name: str,
        *,
        description: str = "",
        sort_order: int = 0,
        category_ids: Sequence[int] = (),
    ) -> Track:
        """Create a new track and attach the specified categories atomically."""
        cleaned_name = name.strip()
        cleaned_description = description.strip()
        unique_category_ids = tuple(dict.fromkeys(int(cat_id) for cat_id in category_ids))
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO tracks (name, description, sort_order)
                    VALUES (?, ?, ?)
                    """,
                    (cleaned_name, cleaned_description, int(sort_order)),
                )
                track_id = cursor.lastrowid
                if track_id is None:
                    raise DatabaseError("Failed to create track.")
                if unique_category_ids:
                    conn.executemany(
                        "INSERT INTO track_categories (track_id, category_id) VALUES (?, ?)",
                        [(int(track_id), cat_id) for cat_id in unique_category_ids],
                    )
        except sqlite3.IntegrityError as err:
            if "UNIQUE" in str(err).upper():
                raise DuplicateRecordError(f"Track '{cleaned_name}' already exists.") from err
            raise DatabaseError(f"Failed to create track: {err}") from err
        return self.get_track(int(track_id))

    def update_track(
        self,
        track_id: int,
        *,
        name: str,
        description: str,
        sort_order: int,
        category_ids: Sequence[int],
    ) -> Track:
        """Update track metadata and replace its category links atomically."""
        cleaned_name = name.strip()
        cleaned_description = description.strip()
        unique_category_ids = tuple(dict.fromkeys(int(cat_id) for cat_id in category_ids))
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE tracks
                    SET name = ?, description = ?, sort_order = ?
                    WHERE id = ?
                    """,
                    (cleaned_name, cleaned_description, int(sort_order), track_id),
                )
                if cursor.rowcount == 0:
                    raise TrackNotFoundError(f"Track #{track_id} not found.")
                conn.execute("DELETE FROM track_categories WHERE track_id = ?", (track_id,))
                if unique_category_ids:
                    conn.executemany(
                        "INSERT INTO track_categories (track_id, category_id) VALUES (?, ?)",
                        [(track_id, cat_id) for cat_id in unique_category_ids],
                    )
        except sqlite3.IntegrityError as err:
            if "UNIQUE" in str(err).upper():
                raise DuplicateRecordError(f"Track '{cleaned_name}' already exists.") from err
            raise DatabaseError(f"Failed to update track: {err}") from err
        return self.get_track(track_id)

    def delete_track(self, track_id: int) -> Track:
        """Delete a track without modifying any transactions or categories."""
        existing = self.get_track(track_id)
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM tracks WHERE id = ?", (track_id,))
        if cursor.rowcount == 0:
            raise TrackNotFoundError(f"Track #{track_id} not found.")
        return existing

    def list_track_categories(self, track_id: int | None = None) -> dict[int, list[Category]]:
        """Map track IDs to their linked `Category` objects (including inactive ones)."""
        query = """
            SELECT tc.track_id, c.id, c.name, c.type, c.is_active
            FROM track_categories tc
            JOIN categories c ON c.id = tc.category_id
        """
        params: list[object] = []
        if track_id is not None:
            query += " WHERE tc.track_id = ?"
            params.append(track_id)
        query += " ORDER BY c.type ASC, c.name ASC"

        with self._db.connection() as conn:
            rows = conn.execute(query, params).fetchall()

        grouped: defaultdict[int, list[Category]] = defaultdict(list)
        for row in rows:
            grouped[int(row["track_id"])].append(row_to_category(row))
        return dict(grouped)
