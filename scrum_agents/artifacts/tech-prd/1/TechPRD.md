# Tech PRD: User Authentication System
**PRD ID:** 1 | **Source:** prd/inbox/test.txt | **Version:** 1.0.0 | **Date:** 2026-04-04

---

## Section 1: Executive Summary

### Problem Statement
User authentication is a foundational capability missing from the current system. Users cannot securely register accounts, authenticate sessions, or recover access — creating a security gap and blocking all user-specific features.

### Solution
Implement a stateless JWT-based authentication service supporting email/password registration, login, and self-service password reset via email link.

### Success Metrics
- SM-001: 99.9% uptime for the auth service (measured monthly)
- SM-002: API p99 latency < 200ms under 1,000 concurrent users
- SM-003: Zero credential storage in plaintext (verified by security scan)

---

## Section 2: Scope

### In-Scope
- User registration via email and password
- User login returning a signed JWT access token
- Password reset via time-limited email link (24-hour expiry)
- Server-side token validation middleware
- bcrypt password hashing at rest

### Out-of-Scope
- OAuth / social login (Google, GitHub, etc.)
- Multi-factor authentication (MFA)
- Role-based access control (RBAC)
- Session management or refresh tokens
- Account deletion or GDPR data erasure
- Admin user management UI

---

## Section 3: Stakeholders & Personas

### Stakeholders
| Role | Goal | Pain Point |
|---|---|---|
| End User | Register and log in to access the app | Currently no way to create or authenticate an account |
| Backend Engineer | Integrate auth middleware into existing services | No standard auth contract defined yet |
| Security Team | Ensure credentials are stored and transmitted safely | Risk of plaintext storage or weak hashing |
| Product Manager | Ship user-facing features gated behind login | All user-specific features are blocked until auth exists |

### Primary Persona: Registered User
- **Name:** Alex (any end user)
- **Goal:** Access the application with a personal account
- **Pain:** Cannot save preferences, history, or personalised data without an identity

---

## Section 4: Functional Requirements

### FR-001: User Registration
**Description:** The system must allow a new user to register using a unique email address and a password meeting complexity rules.
**Acceptance Criteria:**
- Given a POST /auth/register with valid email and password (≥8 chars), the system creates the account and returns HTTP 201
- Given an email already registered, the system returns HTTP 409 Conflict
- Given a password shorter than 8 characters, the system returns HTTP 422 with a descriptive error
- Password is stored as a bcrypt hash (cost factor ≥ 12); plaintext is never persisted

### FR-002: User Login
**Description:** Registered users must be able to authenticate with email and password and receive a signed JWT.
**Acceptance Criteria:**
- Given valid credentials via POST /auth/login, system returns HTTP 200 with `{ token: <JWT> }`
- JWT payload contains: user_id, email, iat, exp (24h expiry)
- Given invalid credentials, system returns HTTP 401 with generic message (no user enumeration)
- Given 5 consecutive failed logins within 10 minutes, the account is temporarily locked for 15 minutes

### FR-003: Password Reset
**Description:** Users must be able to request a password reset link sent to their registered email.
**Acceptance Criteria:**
- Given POST /auth/reset-request with a registered email, system sends a reset email within 60 seconds
- Reset link is valid for exactly 24 hours; after expiry returns HTTP 410 Gone
- Given POST /auth/reset-confirm with valid token and new password, password is updated and old token is invalidated
- Given an unregistered email, system returns HTTP 200 (no user enumeration) but sends no email

---

## Section 5: Non-Functional Requirements

### Performance
- NFR-P01: API p99 response latency < 200ms for /auth/login and /auth/register under 1,000 RPS, measured at the load balancer
- NFR-P02: Password hashing (bcrypt cost 12) must complete in < 500ms on a single vCPU

### Security
- NFR-S01: All passwords stored as bcrypt hashes with cost factor ≥ 12; no plaintext or reversible encoding permitted
- NFR-S02: JWT signed with RS256 (asymmetric); private key stored in secrets manager, not in source code
- NFR-S03: All endpoints served over HTTPS/TLS 1.2+; HTTP requests redirected to HTTPS
- NFR-S04: Reset tokens are single-use, cryptographically random (≥ 128 bits), and expire after 24 hours
- NFR-S05: No user enumeration via login or reset responses (uniform error messages)
- NFR-S06: Rate limiting: max 10 requests/minute per IP on /auth/login and /auth/register

### Availability
- NFR-A01: 99.9% monthly uptime SLA for the auth service (≤ 43.8 minutes downtime/month)
- NFR-A02: Auth service must be horizontally scalable — no sticky sessions

### Scalability
- NFR-SC01: Service must handle 10,000 registered users at launch without schema changes
- NFR-SC02: Stateless JWT design allows horizontal scaling without shared session store

---

## Section 6: Data Requirements

### Entity: users
| Field | Type | Constraints | PII |
|---|---|---|---|
| id | UUID | PRIMARY KEY | No |
| email | VARCHAR(320) | UNIQUE, NOT NULL, indexed | Yes |
| password_hash | VARCHAR(60) | NOT NULL | No (hashed) |
| is_locked | BOOLEAN | DEFAULT false | No |
| failed_login_count | INTEGER | DEFAULT 0 | No |
| locked_until | TIMESTAMP | NULLABLE | No |
| created_at | TIMESTAMP | DEFAULT NOW() | No |
| updated_at | TIMESTAMP | DEFAULT NOW() | No |

### Entity: password_reset_tokens
| Field | Type | Constraints | PII |
|---|---|---|---|
| id | UUID | PRIMARY KEY | No |
| user_id | UUID | FK → users.id, indexed | No |
| token_hash | VARCHAR(64) | UNIQUE, NOT NULL | No (hashed) |
| expires_at | TIMESTAMP | NOT NULL | No |
| used_at | TIMESTAMP | NULLABLE | No |
| created_at | TIMESTAMP | DEFAULT NOW() | No |

### Retention Policy
- users: retained indefinitely (account exists until deleted by user or admin)
- password_reset_tokens: hard-deleted 30 days after expiry

### PII Notes
- users.email is PII — must be encrypted at rest in production
- No other PII fields in this service

---

## Section 7: Integration Requirements

### INT-001: Email Delivery Service
- **System:** Transactional email provider (e.g. SendGrid, AWS SES — TBD, see OQ-001)
- **Direction:** Outbound (auth service → email provider)
- **Protocol:** HTTPS REST API
- **Trigger:** Password reset request (FR-003)
- **Request Payload:**
  ```json
  POST /v3/mail/send
  {
    "to": "user@example.com",
    "subject": "Reset your password",
    "body": "Click here: https://app.example.com/reset?token=<token>"
  }
  ```
- **Contract:** Provider must guarantee delivery within 60 seconds (p95)
- **Failure Mode:** Log failure, return HTTP 200 to caller; retry 3x internally

### INT-002: Consuming Services (Auth Middleware)
- **Direction:** Inbound — other backend services validate JWTs against the auth service
- **Protocol:** In-process library or HTTP /auth/validate endpoint
- **Request:** `Authorization: Bearer <JWT>`
- **Response:** HTTP 200 + `{ user_id, email }` on valid token; HTTP 401 on invalid/expired
- **Key Distribution:** Public key served at GET /auth/.well-known/jwks.json (JWKS format)

### INT-003: Database
- **System:** PostgreSQL 15+
- **Direction:** Internal (auth service → DB)
- **Protocol:** TCP/TLS via connection pool (PgBouncer or equivalent)
- **Tables:** users, password_reset_tokens (see Section 6)

---

## Section 8: Constraints & Risks

### Technical Constraints
- TC-001: Must use bcrypt for password hashing (not MD5, SHA-1, or SHA-256 alone)
- TC-002: JWT must use RS256; symmetric HS256 is not permitted (key rotation risk)
- TC-003: Auth service must be stateless — no in-memory session state
- TC-004: TLS 1.2 minimum; TLS 1.0/1.1 must be disabled at load balancer

### Business Constraints
- BC-001: Password reset emails must comply with CAN-SPAM and GDPR Article 6
- BC-002: Account lockout must not permanently lock users — auto-unlock after 15 minutes

### Risk Register
| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Email provider downtime blocks password reset | Medium | High | Implement retry queue; fall back to secondary provider |
| bcrypt cost factor too low — brute-force risk | Low | Critical | Enforce cost ≥ 12 in code; audit quarterly |
| JWT private key leaked | Low | Critical | Store in secrets manager; rotate on any suspected exposure |
| User enumeration via timing attack on login | Medium | Medium | Add artificial delay to normalize response times |
| Database unavailable — auth blocks entire app | Medium | Critical | Auth service health check; circuit breaker pattern |

---

## Section 9: Open Questions

| # | Question | Owner | Due Date |
|---|---|---|---|
| OQ-001 | Which email provider will be used (SendGrid, AWS SES, Mailgun)? Contract and credentials needed before INT-001 can be completed. | Product Manager | 2026-04-18 |
| OQ-002 | What is the JWT access token expiry? Source PRD does not specify. Default assumed: 24h. Confirm or override. | Backend Lead | 2026-04-11 |
| OQ-003 | Is refresh token support required? Out-of-scope currently — if needed, FR-004 and data model changes required. | Product Manager | 2026-04-18 |
| OQ-004 | What is the target deployment environment (AWS, GCP, on-prem)? Impacts secrets manager choice for JWT private key (NFR-S02). | DevOps Lead | 2026-04-11 |
| OQ-005 | Is email-as-username the final design or will a separate username field be added? Affects users schema and FR-001. | Product Manager | 2026-04-11 |

---

## Section 10: Revision History

| Date | Version | Author | Summary |
|---|---|---|---|
| 2026-04-04 | 1.0.0 | PO-1 (automated) | Initial Tech PRD created from source PRD: prd/inbox/test.txt |
