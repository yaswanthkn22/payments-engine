import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Type
from sqlalchemy.dialects import sqlite

logger = logging.getLogger(__name__)

class D1Scalars:
    def __init__(self, items: List[Any]):
        self._items = items

    def all(self) -> List[Any]:
        return list(self._items)

    def first(self) -> Optional[Any]:
        return self._items[0] if self._items else None


class D1Result:
    def __init__(self, items: List[Any], raw_rows: List[Dict[str, Any]]):
        self._items = items
        self._raw_rows = raw_rows

    def scalars(self) -> D1Scalars:
        return D1Scalars(self._items)

    def scalar_one_or_none(self) -> Optional[Any]:
        if not self._items and not self._raw_rows:
            return None
        return self.scalar()

    def scalar_one(self) -> Any:
        val = self.scalar()
        if val is None:
            raise ValueError("No row was found when one was required.")
        return val

    def scalar(self) -> Optional[Any]:
        if self._items and not isinstance(self._items[0], dict):
            return self._items[0]
        if self._raw_rows:
            first_row = self._raw_rows[0]
            if isinstance(first_row, dict) and first_row:
                return next(iter(first_row.values()))
            return first_row
        return None

    def fetchall(self) -> List[Dict[str, Any]]:
        return list(self._raw_rows)


class D1Session:
    """
    Transparent session adapter for Cloudflare D1 (env.DB).
    Compiles SQLAlchemy statements into native parameterized SQLite queries
    and maps D1 results directly to domain model entities.
    """

    def __init__(self, db_binding: Any):
        self.db = db_binding
        self._pending_adds: List[Any] = []
        self._pending_deletes: List[Any] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self._pending_adds.clear()
            self._pending_deletes.clear()
        else:
            await self.commit()

    def add(self, entity: Any) -> None:
        """Stage an entity to be inserted or updated in D1."""
        if entity not in self._pending_adds:
            self._pending_adds.append(entity)

    async def delete(self, entity: Any) -> None:
        """Stage an entity to be deleted from D1."""
        if entity not in self._pending_deletes:
            self._pending_deletes.append(entity)

    async def flush(self) -> None:
        """Flushes pending changes to D1 immediately."""
        await self._persist_pending()

    async def commit(self) -> None:
        """Commits all pending changes to D1."""
        await self._persist_pending()

    async def rollback(self) -> None:
        """Clears pending operations in memory."""
        self._pending_adds.clear()
        self._pending_deletes.clear()

    async def close(self) -> None:
        pass

    async def execute(self, statement: Any, params: Optional[Dict[str, Any]] = None) -> D1Result:
        """Compiles a SQLAlchemy statement and executes it against Cloudflare D1."""
        # 1. Compile statement using SQLite dialect
        if hasattr(statement, "compile"):
            compiled = statement.compile(dialect=sqlite.dialect())
            sql = str(compiled)
            
            # Extract ordered parameter list for SQLite '?' placeholders
            param_tuple = getattr(compiled, "positiontup", None)
            if param_tuple:
                bound_values = [self._serialize_val(compiled.params.get(k)) for k in param_tuple]
            elif compiled.params:
                bound_values = [self._serialize_val(v) for v in compiled.params.values()]
            else:
                bound_values = []
            
            # Determine target domain model if select(Model)
            entity_class = self._extract_entity_class(statement)
        else:
            # Raw SQL string
            sql = str(statement)
            bound_values = [self._serialize_val(v) for v in (params or {}).values()]
            entity_class = None

        # 2. Execute on Cloudflare D1 binding
        stmt_obj = self.db.prepare(sql)
        if bound_values:
            stmt_obj = stmt_obj.bind(*bound_values)

        res = await stmt_obj.all()

        # Handle Pyodide JSProxy or standard dict
        if hasattr(res, "to_py"):
            data = res.to_py()
        elif isinstance(res, dict):
            data = res
        else:
            data = {"results": list(res)}

        raw_rows = data.get("results", []) if isinstance(data, dict) else list(data)

        # 3. Reconstruct domain models
        if entity_class and raw_rows:
            entities = [self._row_to_entity(entity_class, row) for row in raw_rows]
        else:
            entities = raw_rows

        return D1Result(items=entities, raw_rows=raw_rows)

    async def _persist_pending(self) -> None:
        """Executes staged inserts, updates, and deletes against D1."""
        if not self._pending_adds and not self._pending_deletes:
            return

        statements = []

        # Process additions and updates
        for entity in list(self._pending_adds):
            table = getattr(entity, "__table__", None)
            if table is None:
                continue

            table_name = table.name
            cols = []
            vals = []

            for col in table.columns:
                attr_name = getattr(col, "key", col.name)
                if attr_name == "metadata" and hasattr(entity, "meta_data"):
                    val = getattr(entity, "meta_data", None)
                else:
                    val = getattr(entity, attr_name, None)
                if val is not None:
                    cols.append(col.name)
                    vals.append(self._serialize_val(val))

            if cols:
                col_names = ", ".join(cols)
                placeholders = ", ".join(["?"] * len(cols))
                sql = f"INSERT OR REPLACE INTO {table_name} ({col_names}) VALUES ({placeholders})"
                stmt = self.db.prepare(sql).bind(*vals)
                statements.append((stmt, entity))

        # Process deletions
        for entity in list(self._pending_deletes):
            table = getattr(entity, "__table__", None)
            if table is None:
                continue

            table_name = table.name
            pk_col = next(iter(table.primary_key.columns)).name
            pk_val = getattr(entity, pk_col, None)

            if pk_val is not None:
                sql = f"DELETE FROM {table_name} WHERE {pk_col} = ?"
                stmt = self.db.prepare(sql).bind(pk_val)
                statements.append((stmt, None))

        # Execute on D1
        if hasattr(self.db, "batch") and len(statements) > 1:
            raw_stmts = [s[0] for s in statements]
            await self.db.batch(raw_stmts)
        else:
            for stmt, _ in statements:
                await stmt.run()

        self._pending_adds.clear()
        self._pending_deletes.clear()

    @staticmethod
    def _serialize_val(val: Any) -> Any:
        """Serializes Python datatypes (datetimes, booleans, dicts) into SQLite-compatible types."""
        if isinstance(val, datetime):
            return val.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(val, bool):
            return 1 if val else 0
        if isinstance(val, (dict, list)):
            return json.dumps(val)
        return val

    @staticmethod
    def _extract_entity_class(statement: Any) -> Optional[Type]:
        """Inspects SQLAlchemy select statement to find target ORM entity class."""
        descriptions = getattr(statement, "column_descriptions", None)
        if descriptions:
            first_desc = descriptions[0]
            entity = first_desc.get("entity")
            if entity and isinstance(entity, type):
                return entity
        return None

    @staticmethod
    def _row_to_entity(entity_class: Type, row: Dict[str, Any]) -> Any:
        """Instantiates and populates a domain model entity from a D1 row dictionary."""
        table = getattr(entity_class, "__table__", None)
        kwargs = {}

        for col_name, val in row.items():
            if table is not None and col_name in table.columns:
                col = table.columns[col_name]
                col_type = getattr(col.type, "python_type", None)
                if val is not None:
                    if col_type == datetime and isinstance(val, str):
                        try:
                            val = datetime.fromisoformat(val)
                        except ValueError:
                            pass
                    elif col_type == bool and isinstance(val, (int, str)):
                        val = bool(val)
                    elif (col_type in (dict, list) or getattr(col.type, "__visit_name__", "") == "JSON") and isinstance(val, str):
                        try:
                            val = json.loads(val)
                        except Exception:
                            pass
                attr_name = getattr(col, "key", col_name)
                if attr_name == "metadata" and hasattr(entity_class, "meta_data"):
                    attr_name = "meta_data"
                kwargs[attr_name] = val

        return entity_class(**kwargs)
