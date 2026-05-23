"""Create a demo DuplicateFileFinder SQLite database.

The real scanner is expected to write metadata about files into origin.sqlite3.
This script creates the same kind of production-like data so the analytical
notebook can be opened and checked even without a real scan.
"""

from __future__ import annotations

import argparse
import hashlib
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path


EXTENSIONS = {
    ".jpg": (80_000, 7_500_000),
    ".png": (50_000, 4_000_000),
    ".pdf": (100_000, 25_000_000),
    ".docx": (20_000, 3_000_000),
    ".xlsx": (10_000, 2_500_000),
    ".zip": (500_000, 80_000_000),
    ".mp4": (8_000_000, 900_000_000),
    ".exe": (1_000_000, 250_000_000),
    ".txt": (100, 150_000),
    ".py": (500, 80_000),
}

ROOTS = [
    r"C:\Work",
    r"C:\Users\Public\Documents",
    r"D:\Archive",
    r"D:\Media",
    r"E:\Backups",
]

DIR_PARTS = [
    "projects",
    "reports",
    "photos",
    "downloads",
    "temp",
    "client_a",
    "client_b",
    "old",
    "new",
    "export",
    "backup",
    "raw",
    "processed",
]


def make_md5(path: str, size: int, salt: str) -> str:
    return hashlib.md5(f"{path}|{size}|{salt}".encode("utf-8")).hexdigest()


def random_path(rng: random.Random, extension: str) -> tuple[str, str, int]:
    root = rng.choice(ROOTS)
    depth = rng.randint(1, 6)
    folders = [rng.choice(DIR_PARTS) for _ in range(depth)]
    filename = f"file_{rng.randint(1, 9999):04d}{extension}"
    directory = "\\".join([root, *folders])
    return f"{directory}\\{filename}", directory, depth


def build_rows(row_count: int, seed: int) -> list[tuple]:
    rng = random.Random(seed)
    rows: list[tuple] = []
    duplicate_pool: list[tuple[int, str, str]] = []
    base_time = datetime(2026, 5, 1)

    for file_id in range(1, row_count + 1):
        extension = rng.choices(
            list(EXTENSIONS),
            weights=[14, 8, 15, 9, 7, 6, 8, 4, 20, 9],
            k=1,
        )[0]
        min_size, max_size = EXTENSIONS[extension]
        size = int(rng.triangular(min_size, max_size, min_size * 2))

        if rng.random() < 0.025:
            size = 0
        if rng.random() < 0.02:
            size *= rng.randint(8, 30)

        path, directory, depth = random_path(rng, extension)

        if duplicate_pool and rng.random() < 0.22:
            size, md5_hash, original_ext = rng.choice(duplicate_pool)
            extension = original_ext
            path, directory, depth = random_path(rng, extension)
        else:
            md5_hash = make_md5(path, size, str(seed))
            if size > 0 and rng.random() < 0.35:
                duplicate_pool.append((size, md5_hash, extension))

        modified_at = base_time - timedelta(days=rng.randint(0, 3_500), minutes=rng.randint(0, 1_440))
        created_at = modified_at - timedelta(days=rng.randint(0, 900))

        if rng.random() < 0.01:
            modified_at = datetime(2030, rng.randint(1, 12), rng.randint(1, 28))
        if rng.random() < 0.01:
            modified_at = datetime(1985, rng.randint(1, 12), rng.randint(1, 28))

        if rng.random() < 0.035:
            md5_hash = None

        computer = f"PC-{rng.randint(1, 8):02d}"
        rows.append(
            (
                file_id,
                computer,
                path,
                directory,
                extension,
                size,
                created_at.isoformat(sep=" "),
                modified_at.isoformat(sep=" "),
                md5_hash,
                depth,
            )
        )

    return rows


def create_database(db_path: Path, rows: list[tuple]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE files (
                id INTEGER PRIMARY KEY,
                computer TEXT NOT NULL,
                path TEXT NOT NULL,
                directory TEXT NOT NULL,
                extension TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                modified_at TEXT NOT NULL,
                md5 TEXT,
                depth INTEGER NOT NULL
            )
            """
        )
        conn.executemany(
            """
            INSERT INTO files
            (id, computer, path, directory, extension, size_bytes, created_at, modified_at, md5, depth)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.execute("CREATE INDEX idx_files_md5 ON files(md5)")
        conn.execute("CREATE INDEX idx_files_directory ON files(directory)")
        conn.execute("CREATE INDEX idx_files_extension ON files(extension)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/origin.sqlite3", help="SQLite database path")
    parser.add_argument("--rows", type=int, default=2_500, help="Number of file metadata rows")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    rows = build_rows(args.rows, args.seed)
    create_database(Path(args.output), rows)
    print(f"Created {args.output} with {len(rows)} rows in table files")


if __name__ == "__main__":
    main()
