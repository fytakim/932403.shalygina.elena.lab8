import math
import sqlite3
from typing import Optional

DB_PATH = "gallery.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS albums (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                album_id INTEGER,
                filename TEXT NOT NULL,
                caption TEXT NOT NULL DEFAULT '',
                tags TEXT NOT NULL DEFAULT '',
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (album_id) REFERENCES albums(id) ON DELETE SET NULL
            )
            """
        )
        albums_count = conn.execute("SELECT COUNT(*) FROM albums").fetchone()[0]
        photos_count = conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
        if albums_count == 0 and photos_count == 0:
            conn.execute("INSERT INTO albums (name) VALUES ('Природа'), ('Город')")
            conn.execute(
                """
                INSERT INTO photos (album_id, filename, caption, tags) VALUES
                (1, 'forest_morning.svg', 'Утро в лесу', 'лес, природа, утро'),
                (1, 'mountain_lake.svg', 'Горное озеро', 'горы, озеро, природа'),
                (2, 'night_street.svg', 'Ночная улица', 'город, ночь, огни')
                """
            )


def _album_to_dict(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "name": row["name"]}


def _photo_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "album_id": row["album_id"],
        "album_name": row["album_name"],
        "filename": row["filename"],
        "caption": row["caption"],
        "tags": row["tags"],
        "created_at": row["created_at"],
    }


# --- Альбомы ---

def get_albums() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name FROM albums ORDER BY id ASC").fetchall()
        return [_album_to_dict(row) for row in rows]


def create_album(name: str) -> dict:
    with get_connection() as conn:
        cursor = conn.execute("INSERT INTO albums (name) VALUES (?)", (name,))
        row = conn.execute(
            "SELECT id, name FROM albums WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return _album_to_dict(row)


def update_album(album_id: int, name: str) -> Optional[dict]:
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE albums SET name = ? WHERE id = ?", (name, album_id)
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT id, name FROM albums WHERE id = ?", (album_id,)
        ).fetchone()
        return _album_to_dict(row)


def delete_album(album_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM albums WHERE id = ?", (album_id,))
        return cursor.rowcount > 0


# --- Фотографии ---

def get_photos(
    album_id: Optional[int] = None,
    tag: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    limit: int = 6,
) -> dict:
    where = "WHERE 1=1"
    params: list = []

    if album_id is not None:
        where += " AND p.album_id = ?"
        params.append(album_id)

    if tag:
        where += " AND p.tags LIKE ?"
        params.append(f"%{tag}%")

    order = "ASC" if sort == "oldest" else "DESC"
    offset = (page - 1) * limit

    with get_connection() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM photos p {where}", params
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT p.id, p.album_id, a.name AS album_name,
                   p.filename, p.caption, p.tags, p.created_at
            FROM photos p
            LEFT JOIN albums a ON p.album_id = a.id
            {where}
            ORDER BY p.created_at {order}, p.id {order}
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

        pages = max(1, math.ceil(total / limit))
        return {
            "items": [_photo_to_dict(row) for row in rows],
            "total": total,
            "page": page,
            "limit": limit,
            "pages": pages,
        }


def get_photo(photo_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT p.id, p.album_id, a.name AS album_name,
                   p.filename, p.caption, p.tags, p.created_at
            FROM photos p
            LEFT JOIN albums a ON p.album_id = a.id
            WHERE p.id = ?
            """,
            (photo_id,),
        ).fetchone()
        return _photo_to_dict(row) if row else None


def create_photo(
    filename: str,
    caption: str = "",
    tags: str = "",
    album_id: Optional[int] = None,
) -> dict:
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO photos (album_id, filename, caption, tags) VALUES (?, ?, ?, ?)",
            (album_id, filename, caption, tags),
        )
        new_id = cursor.lastrowid
    return get_photo(new_id)


def update_photo(
    photo_id: int,
    filename: Optional[str] = None,
    caption: Optional[str] = None,
    tags: Optional[str] = None,
    album_id: Optional[int] = None,
    album_id_provided: bool = False,
) -> Optional[dict]:
    existing = get_photo(photo_id)
    if not existing:
        return None

    new_filename = filename if filename is not None else existing["filename"]
    new_caption = caption if caption is not None else existing["caption"]
    new_tags = tags if tags is not None else existing["tags"]
    new_album_id = album_id if album_id_provided else existing["album_id"]

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE photos
            SET filename = ?, caption = ?, tags = ?, album_id = ?
            WHERE id = ?
            """,
            (new_filename, new_caption, new_tags, new_album_id, photo_id),
        )
    return get_photo(photo_id)


def delete_photo(photo_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
        return cursor.rowcount > 0
