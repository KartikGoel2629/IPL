---
description: Scaffold or review a database migration. Use when the user asks to add/change a database table, column, or index, or write a migration script.
---

# Database Migration Skill

Procedural playbook for writing or reviewing schema migrations safely. Invoke with
`/db-migration` or it loads automatically when the task involves schema changes.

## Steps

1. **Identify the migration tool in use** (Alembic, Django migrations, Prisma Migrate,
   Flyway, etc.) by checking the project's existing migration folder — never assume a tool or
   invent migration file syntax; look at an existing migration file as the template.

2. **Classify the change:**
   - **Additive** (new table, new nullable column, new index) — generally safe to deploy
     without coordination.
   - **Backward-incompatible** (dropping a column, renaming a column, changing a column's
     type, adding a `NOT NULL` constraint without a default) — requires a multi-step rollout.

3. **For backward-incompatible changes, use the expand/contract pattern:**
   - **Expand:** add the new column/table alongside the old one; deploy code that writes to
     both.
   - **Migrate:** backfill data; deploy code that reads from the new column/table.
   - **Contract:** once all code paths and deployed instances use the new shape, drop the old
     column/table in a later migration.
   
   Never combine "add new column" and "drop old column" in a single migration deployed
   atomically with the code change — see `07-api-design.mdc` §8 and `15-ci-cd.mdc` §5 for why
   this breaks zero-downtime deploys.

4. **Check for locking/performance impact on large tables:**
   - Adding a column with a non-null default, or adding an index, can lock/rewrite a large
     table depending on the database engine. Check whether the DB supports a non-blocking
     variant (e.g. `CREATE INDEX CONCURRENTLY` in Postgres) and use it for tables above a
     trivial size.
   - Flag any migration that could lock a high-traffic table for more than a couple of
     seconds — this needs a maintenance window or an online-schema-change tool
     (gh-ost, pt-online-schema-change), not a silent midday migration.

5. **Write both `up` and `down` (or reversible) migrations** where the tool supports it, so a
   migration can be rolled back — unless the change is genuinely irreversible (e.g. data
   deletion), in which case say so explicitly.

6. **Never write raw destructive SQL against a live database from chat** — per
   `12-guardrails.mdc` §1, migrations go through the project's migration tool and version
   control, not an ad hoc `DELETE`/`DROP` run directly.

## Review checklist for an existing migration

- [ ] Is the change additive, or does it need expand/contract?
- [ ] Could this lock a large/high-traffic table?
- [ ] Is there a rollback path?
- [ ] Does application code deploying alongside this migration still work against the
      pre-migration schema during rollout (backward compatibility)?
- [ ] Are indexes added for any new foreign keys or frequently-queried columns (see
      `11-performance.mdc` §2)?

## Output format

State the classification and rollout plan explicitly before writing the migration file:

```markdown
**Change:** Add `orders.fulfillment_status` (backward-incompatible — replaces boolean
`is_fulfilled`)

**Plan:** Expand/contract, 3 migrations across 2 deploys:
1. Add nullable `fulfillment_status` column + backfill from `is_fulfilled` (this PR)
2. Switch application code to read/write `fulfillment_status` (follow-up PR)
3. Drop `is_fulfilled` once step 2 is deployed everywhere (follow-up PR, next release)
```