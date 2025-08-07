"""Added validation triggers

Revision ID: 38d524d37532
Revises: 1ce9618ad873
Create Date: 2025-08-06 17:55:11.366787

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "38d524d37532"
down_revision: Union[str, Sequence[str], None] = "1ce9618ad873"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION check_total_ownership()
        RETURNS TRIGGER AS $$
        DECLARE
            total FLOAT;
        BEGIN
            SELECT COALESCE(SUM(ownership_percentage), 0)
            INTO total
            FROM ownership_history
            WHERE unit_id = NEW.unit_id
              AND deleted_at IS NULL
              AND (end_date IS NULL OR end_date >= CURRENT_DATE)
              AND history_id != NEW.history_id;

            total := total + NEW.ownership_percentage;

            IF total > 100 THEN
                RAISE EXCEPTION 'Total ownership for unit % exceeds 100%%', NEW.unit_id;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_check_total_ownership
        BEFORE INSERT OR UPDATE ON ownership_history
        FOR EACH ROW EXECUTE FUNCTION check_total_ownership();
    """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION check_ownership_overlap()
        RETURNS TRIGGER AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM ownership_history
                WHERE owner_id = NEW.owner_id
                  AND unit_id = NEW.unit_id
                  AND deleted_at IS NULL
                  AND history_id != NEW.history_id
                  AND (
                      (start_date <= NEW.end_date OR NEW.end_date IS NULL)
                      AND (end_date IS NULL OR end_date >= NEW.start_date)
                  )
            ) THEN
                RAISE EXCEPTION 'Ownership period overlaps for unit % and owner %', NEW.unit_id, NEW.owner_id;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_check_ownership_overlap
        BEFORE INSERT OR UPDATE ON ownership_history
        FOR EACH ROW EXECUTE FUNCTION check_ownership_overlap();
    """
    )

    op.execute(
        """
        ALTER TABLE owners ADD CONSTRAINT check_emirates_id_format
        CHECK (
            owner_type != 'individual' OR
            emirates_id ~ '^784-\\d{4}-\\d{7}-\\d$'
        );
    """
    )

    for table in ["ownership_history", "owners", "units", "ownership_transfers"]:
        op.execute(
            f"""
            CREATE OR REPLACE FUNCTION prevent_delete_{table}()
            RETURNS TRIGGER AS $$
            BEGIN
                RAISE EXCEPTION 'Hard deletes are not allowed. Use soft delete (update deleted_at)';
            END;
            $$ LANGUAGE plpgsql;

            CREATE TRIGGER trg_prevent_delete_{table}
            BEFORE DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION prevent_delete_{table}();
        """
        )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_check_total_ownership ON ownership_history;")
    op.execute("DROP FUNCTION IF EXISTS check_total_ownership;")

    op.execute("DROP TRIGGER IF EXISTS trg_check_ownership_overlap ON ownership_history;")
    op.execute("DROP FUNCTION IF EXISTS check_ownership_overlap;")

    op.execute("ALTER TABLE owners DROP CONSTRAINT IF EXISTS check_emirates_id_format;")

    for table in ["ownership_history", "owners", "units", "ownership_transfers"]:
        op.execute(f"DROP TRIGGER IF EXISTS trg_prevent_delete_{table} ON {table};")
        op.execute(f"DROP FUNCTION IF EXISTS prevent_delete_{table};")
