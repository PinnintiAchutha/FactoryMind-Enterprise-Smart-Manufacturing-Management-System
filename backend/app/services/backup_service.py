"""Database backup, restore, and CSV bulk export/import helpers."""

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base


def create_json_backup(db: Session, label: str = "manual") -> Dict[str, Any]:
    """Export all relational tables into a timestamped JSON snapshot file."""
    settings = get_settings()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"factorymind_backup_{label}_{timestamp}.json"
    backup_path = Path(settings.BACKUP_DIR) / filename

    snapshot: Dict[str, Any] = {
        "metadata": {
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "label": label,
        },
        "tables": {},
    }

    total_rows = 0
    for table_name, table in Base.metadata.tables.items():
        rows = db.execute(table.select()).mappings().all()
        serialized = []
        for row in rows:
            item = {}
            for k, v in row.items():
                if isinstance(v, datetime):
                    item[k] = v.isoformat()
                elif hasattr(v, "isoformat"):
                    item[k] = v.isoformat()
                else:
                    item[k] = v
            serialized.append(item)
        snapshot["tables"][table_name] = serialized
        total_rows += len(serialized)

    backup_path.write_text(json.dumps(snapshot, indent=2, default=str), encoding="utf-8")
    return {
        "filename": filename,
        "path": str(backup_path),
        "table_count": len(snapshot["tables"]),
        "total_rows": total_rows,
        "created_at": snapshot["metadata"]["created_at"],
    }


def list_backups() -> List[Dict[str, Any]]:
    """List available backup snapshots sorted newest first."""
    settings = get_settings()
    backup_dir = Path(settings.BACKUP_DIR)
    backup_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for file in sorted(backup_dir.glob("factorymind_backup_*.json"), reverse=True):
        stat = file.stat()
        items.append(
            {
                "filename": file.name,
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            }
        )
    return items


def restore_json_backup(db: Session, filename: str) -> Dict[str, Any]:
    """Validate and restore records from a JSON backup snapshot (safe non-destructive upsert summary or full restore)."""
    settings = get_settings()
    safe_name = Path(filename).name
    backup_path = Path(settings.BACKUP_DIR) / safe_name
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file '{safe_name}' not found")

    payload = json.loads(backup_path.read_text(encoding="utf-8"))
    tables_data: Dict[str, List[dict]] = payload.get("tables", {})
    inspector = inspect(db.bind)
    existing_tables = set(inspector.get_table_names())

    restored_counts: Dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables or table.name not in tables_data:
            continue
        rows = tables_data[table.name]
        if not rows:
            restored_counts[table.name] = 0
            continue
        # Only insert rows whose primary key does not already exist to maintain integrity
        pk_cols = [c.name for c in table.primary_key.columns]
        existing_pks = set()
        if pk_cols:
            pk_col_objs = [table.c[c] for c in pk_cols]
            existing_pks = {tuple(r) for r in db.execute(table.select().with_only_columns(*pk_col_objs)).all()}
        inserted = 0
        for row in rows:
            pk_tuple = tuple(row.get(c) for c in pk_cols) if pk_cols else None
            if pk_tuple is not None and pk_tuple in existing_pks:
                continue
            cleaned = {}
            for col in table.columns:
                if col.name not in row:
                    continue
                val = row[col.name]
                col_type_upper = str(col.type).upper()
                if val is not None and ("DATETIME" in col_type_upper or "TIMESTAMP" in col_type_upper):
                    try:
                        val = datetime.fromisoformat(str(val))
                    except ValueError:
                        pass
                elif val is not None and col_type_upper == "DATE":
                    from datetime import date

                    try:
                        val = date.fromisoformat(str(val)[:10])
                    except ValueError:
                        pass
                cleaned[col.name] = val
            db.execute(table.insert().values(**cleaned))
            if pk_tuple is not None:
                existing_pks.add(pk_tuple)
            inserted += 1
        restored_counts[table.name] = inserted

    db.commit()
    return {
        "filename": safe_name,
        "restored_rows": sum(restored_counts.values()),
        "tables": restored_counts,
    }


def rows_to_csv_bytes(headers: List[str], rows: List[List[Any]]) -> bytes:
    """Convert tabular rows into UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")
