"""
Row-Level Security for a table that holds only the person's own rows (the
pattern of ADR-0006): migrations of new apps use these statements.
"""


def forward(table: str) -> list[str]:
    return [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"""CREATE POLICY subject_isolation ON {table}
            USING (subject_id = kindly_current_subject_id())
            WITH CHECK (subject_id = kindly_current_subject_id())""",
    ]


def backward(table: str) -> list[str]:
    return [
        f"DROP POLICY IF EXISTS subject_isolation ON {table}",
        f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
    ]


# --- Same person (ADR-0006, DA-05) ---------------------------------------------------------------
#
# Foreign key checks bypass Row-Level Security (PostgreSQL, 5.9): a row of one
# person could point at a row of another as soon as a code path takes an id
# unchecked. A composite foreign key (column, subject_id) -> (id, subject_id)
# makes the database refuse it. Migrations of new apps use these statements;
# a migration that builds the unique index CONCURRENTLY sets atomic = False.
# tests/test_architecture.py reports every foreign key between two tables with
# subject_id that does not hold subject_id too.


def subject_key(table: str) -> tuple[list[str], list[str]]:
    """UNIQUE (id, subject_id) on a target table, built without blocking writes."""
    name = f"{table}_id_subject"
    return (
        [
            f"CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {table} (id, subject_id)",
            f"ALTER TABLE {table} ADD CONSTRAINT {name} UNIQUE USING INDEX {name}",
        ],
        [f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}"],
    )


def same_subject(child: str, column: str, parent: str, on_delete: str = "CASCADE") -> tuple[list[str], list[str]]:
    """``child.column`` may only point at a row of the same person. Added NOT VALID, then validated,
    so no long lock; ``on_delete`` as the single-column key ("CASCADE" or "SET NULL")."""
    name = f"{child}_{column.removesuffix('_id')}_same_subject"
    rule = f"SET NULL ({column})" if on_delete == "SET NULL" else on_delete
    return (
        [
            f"""ALTER TABLE {child} ADD CONSTRAINT {name} FOREIGN KEY ({column}, subject_id)
                 REFERENCES {parent} (id, subject_id) ON DELETE {rule} NOT VALID""",
            f"ALTER TABLE {child} VALIDATE CONSTRAINT {name}",
        ],
        [f"ALTER TABLE {child} DROP CONSTRAINT IF EXISTS {name}"],
    )


def statements(*pairs) -> tuple[list[str], list[str]]:
    """Forward statements in order, backward statements in reverse."""
    forward, backward = [], []
    for f, b in pairs:
        forward += f
        backward = b + backward
    return forward, backward
