
from services.database import Database


def main():

    database = Database()

    permissions = database.query("""
        SELECT
            n.nspname AS schema_name,
            c.relname AS resource,
            has_table_privilege(
                current_user, c.oid, 'SELECT'
            ) AS can_read,
            has_table_privilege(
                current_user, c.oid, 'INSERT'
            ) AS can_insert,
            has_table_privilege(
                current_user, c.oid, 'UPDATE'
            ) AS can_update,
            has_table_privilege(
                current_user, c.oid, 'DELETE'
            ) AS can_delete,
            has_table_privilege(
                current_user, c.oid, 'TRUNCATE'
            ) AS can_truncate,
            has_table_privilege(
                current_user, c.oid, 'TRIGGER'
            ) AS can_create_trigger
        FROM pg_class c
        JOIN pg_namespace n
            ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
            AND c.relkind IN ('r', 'v', 'p', 'm')
        ORDER BY c.relname;
    """)

    print("\n=== DATABASE RESOURCE PERMISSIONS ===")

    print(permissions.to_string(index=False))

    expected_resources = {
        "emails",
        "processing_runs",
        "action_logs",
        "action_attempts",
        "system_alerts",
        "stale_pending_actions",
    }

    assert expected_resources.issubset(
        set(permissions["resource"])
    ), "Expected database resources are missing"

    required = permissions[
        permissions["resource"].isin(
            expected_resources
        )
    ]

    assert required["can_read"].all(), (
        "Required read permission is missing"
    )

    write_permissions = [
        "can_insert",
        "can_update",
        "can_delete",
        "can_truncate",
        "can_create_trigger",
    ]

    for permission in write_permissions:

        assert not permissions[permission].any(), (
            f"Unexpected permission: {permission}"
        )

    role = database.query("""
        SELECT
            rolsuper,
            rolcreaterole,
            rolcreatedb,
            rolreplication,
            rolbypassrls
        FROM pg_roles
        WHERE rolname = current_user;
    """).iloc[0]

    print("\n=== DATABASE ROLE PRIVILEGES ===")

    print(role.to_dict())

    assert not role.any(), (
        "Dashboard role has elevated privileges"
    )

    schema = database.query("""
        SELECT
            has_schema_privilege(
                current_user, 'public', 'CREATE'
            ) AS can_create_objects;
    """).iloc[0]

    assert not schema["can_create_objects"], (
        "Dashboard can create objects in public schema"
    )

    functions = database.query("""
        SELECT
            p.proname AS function_name
        FROM pg_proc p
        JOIN pg_namespace n
            ON n.oid = p.pronamespace
        WHERE n.nspname = 'public'
            AND p.prosecdef = TRUE
            AND has_function_privilege(
                current_user, p.oid, 'EXECUTE'
            );
    """)

    assert functions.empty, (
        "Dashboard can execute SECURITY DEFINER functions"
    )

    print("\nALL DATABASE PERMISSION CHECKS PASSED")


if __name__ == "__main__":
    main()
