# Azure Database for PostgreSQL Roles & Superuser Limits

## 1. Why `azuresu` Is the Only Superuser

On Azure Database for PostgreSQL (managed PaaS), Microsoft reserves true PostgreSQL `SUPERUSER` (`rolsuper = true`) for its internal service role (`azuresu`).

Customer accounts—including the server administrator (such as `pgadminuser`) and `azure_pg_admin`—do not have `rolsuper = true`.

This restriction protects host stability, underlying storage, control-plane operations, and multi-tenant/managed isolation.

As a result, actions and views strictly gated behind PostgreSQL `SUPERUSER` (such as `pg_hba_file_rules` or arbitrary `CREATE EXTENSION` outside allowlisted extensions) are restricted unless Azure exposes an alternative setting or view.

## 2. How to "Create Superuser Permissions" (What You Can Actually Grant)

You cannot create a new role with true `SUPERUSER` (`CREATE ROLE ... SUPERUSER` is blocked/restricted on managed Azure PostgreSQL). Instead, create an admin-equivalent role using `CREATEROLE`, `CREATEDB`, and `azure_pg_admin`:

```sql
CREATE ROLE app_admin_role WITH LOGIN CREATEROLE CREATEDB PASSWORD 'StrongPasswordHere';
GRANT azure_pg_admin TO app_admin_role;
```

To grant admin capabilities to an existing user:

```sql
ALTER ROLE existing_user WITH CREATEROLE CREATEDB;
GRANT azure_pg_admin TO existing_user;
```

**Verification:** Run `SELECT rolname, rolsuper, rolcreaterole, rolcreatedb FROM pg_roles WHERE rolname = 'app_admin_role';` and confirm `rolsuper` is `false` while `rolcreaterole`, `rolcreatedb`, and membership in `azure_pg_admin` are present.

## 3. Default & System Roles in This Cluster

Based on your earlier `pg_roles` output on this instance, roles fall into four groups:

- **Managed Superuser:** `azuresu` (`rolsuper = true`)
- **Customer Admin / Replication / App Login Roles** (`rolsuper = false`): `pgadminuser`, `replication`, `rt_auth_user`, `rt_hnl_qa_stat_user`
- **Azure Admin Group Role** (`rolsuper = false`): `azure_pg_admin`
- **Standard PostgreSQL Predefined Roles** (`rolsuper = false`, `rolcanlogin = false`): `pg_checkpoint`, `pg_create_subscription`, `pg_database_owner`, `pg_execute_server_program`, `pg_maintain`, `pg_monitor`, `pg_read_all_data`, `pg_read_all_settings`, `pg_read_all_stats`, `pg_read_server_files`, `pg_signal_autovacuum_worker`, `pg_signal_backend`, `pg_stat_scan_tables`, `pg_use_reserved_connections`, `pg_write_all_data`, `pg_write_server_files`

> **Note:** PostgreSQL 18 also includes built-in predefined roles in general—such as `pg_read_all_data`, `pg_write_all_data`, `pg_monitor`—and any additional roles you see in `pg_roles` can be listed anytime using the query from the previous step.