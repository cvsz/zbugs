# Backup and Restore

## Data in scope

PostgreSQL data, object/media metadata and objects, required configuration metadata, and operational records needed to reconcile orders/payments. Secrets are backed up only through the approved secret-management process, never bundled into application dumps.

## Controls

- Encrypt backups in transit and at rest.
- Restrict backup access separately from application runtime access.
- Define retention, deletion, and legal hold policies before production.
- Use PostgreSQL-consistent backups and include WAL/PITR if the agreed RPO requires it.
- Version object storage and test object recovery.
- Monitor backup age, completion, and storage capacity.
- Keep at least one recovery copy isolated from production credentials.

## Restore drill

1. Restore into an isolated environment.
2. Verify schema/migration version and row counts.
3. Verify media references and object availability.
4. Reconcile sample order/payment/shipment histories.
5. Run application smoke tests and authorization checks.
6. Record achieved RPO/RTO, gaps, operator, and exact artifact/database versions.

No RPO/RTO values are claimed until agreed and demonstrated by a restore exercise.
