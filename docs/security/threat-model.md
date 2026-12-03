# Security Threat Model

## Assets

Customer PII and addresses; account credentials/sessions; order and payment references; financial adjustments/refunds; inventory/preorder allocations; provider secrets; admin privileges; audit records; backups and media.

## Threat scenarios

| Threat | Required control |
|---|---|
| Forged payment success | Signed raw-body webhook verification and server-side reconciliation |
| Duplicate/replayed webhook | Event-ID uniqueness, timestamp/replay controls, idempotent handlers |
| Cart/price tampering | Server-side catalog/pricing/tax/shipping calculation |
| Overselling under concurrency | Transactional reservation and conditional updates |
| Unauthorized order access | Authenticated ownership or scoped high-entropy token |
| Admin privilege escalation | MFA, RBAC, object-level authorization, audit |
| Refund abuse | Captured-amount ceiling, policy validation, approval and idempotency |
| XSS/CSRF/SQL injection | Output encoding/CSP, CSRF protection, parameterized queries, input schemas |
| Credential/PII leakage | Secret manager, log redaction, encryption, minimization |
| Malicious uploads/SSRF | MIME/size allowlists, isolated storage, outbound allowlists, URL validation |
| Supply-chain compromise | Pinned Actions, dependency review, lockfiles, SBOM and vulnerability scanning |
| Backup compromise | Encryption, access separation, retention controls, restore drills |

## Security gates

Before live commerce: threat review, dependency and secret scans, auth/session review, RBAC tests, webhook signature/replay tests, payment/refund idempotency tests, concurrency tests, privacy/retention review, backup restore, and incident response ownership.
