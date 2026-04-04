# Tech PRD: PetStore Web Application
**PRD ID:** 2 | **Source:** prd/inbox/petstore_prd.md | **Version:** 1.0.1 | **Date:** 2026-04-04

---

## Section 1: Executive Summary

## Problem Statement
An established physical pet store lacks an online sales channel, forcing customers to visit in person for purchases. Staff manage inventory manually via spreadsheets, leading to errors and wasted time. There is no way to reach customers outside the local area.

## Solution
Build PetStore — a full-stack web application enabling online browsing, adoption, and purchase of pets and pet supplies. Three user roles (Customer, Store Staff, Administrator) each have purpose-built interfaces. The platform integrates Stripe for payments, AWS S3 for media, and a CMS-lite for content pages.

## Success Metrics
- SM-001: 500 registered users within 90 days of launch
- SM-002: 100 paid orders per month by month 3
- SM-003: 30% increase in monthly revenue within 6 months of launch
- SM-004: Staff inventory management time reduced by 50% vs current manual process
- SM-005: Page load time (LCP) < 2.5 seconds on 4G mobile (measured via Lighthouse)

---

## Section 2: Scope

## In-Scope (v1.0)
- Pet catalog: browse, search, filter (dogs, cats, fish, birds, reptiles, small animals)
- Pet supplies store with product variants and stock management
- Customer accounts: registration, login, profile, address book, account deletion (GDPR)
- Guest checkout (no registration required)
- Wishlist (registered users) with public sharing
- Shopping cart + checkout: address, shipping method, payment, confirmation
- Payment methods: Stripe (card), PayPal, Cash on Delivery (local orders only)
- Order management: history, status tracking, cancellation (≤1h), refund request (≤7d), PDF invoice
- Staff portal: order management, pet and product listing management, low-stock alerts, customer inquiries
- Admin panel: user/staff management, discount/coupon management, sales reports, system settings, email templates
- In-app and email notifications; optional SMS for shipping events
- Full-text search with autocomplete and recommendations
- Product reviews and ratings (staff-moderated)
- CMS-lite content pages (WYSIWYG editor)
- Mobile-responsive web UI (Next.js/React)

## Out-of-Scope (v1.0)
- Native iOS / Android apps
- Live chat widget
- Vet appointment booking
- Pet insurance integration
- Loyalty / points programme
- Multi-language support
- Multi-currency support
- Marketplace (third-party sellers)

---

## Section 3: Stakeholders & Personas

## Stakeholders
| Role | Goal | Pain Point |
|---|---|---|
| Store Owner | Grow revenue via online channel; reduce staff workload | No online presence; inventory managed by spreadsheet |
| Customer (Guest) | Browse and buy a pet or supply without creating an account | Friction of mandatory registration loses sales |
| Customer (Registered) | Track orders, save wishlist, get notifications | No persistent cart or order history currently |
| Store Staff | Process orders and manage listings efficiently | Manual stock updates cause overselling errors |
| Administrator | Manage the whole platform including users, discounts, and reports | No single dashboard; using separate tools |
| Finance / Legal | Ensure PCI compliance, GDPR data handling, tax collection | No defined compliance posture for online payments |

## Primary Personas

### Persona 1: Maya — Pet Buyer (Registered Customer)
- Age: 28 | Location: Urban | Device: Mobile (70%), Desktop (30%)
- Goal: Adopt a rescue cat and buy starter supplies in one order
- Pain: Wants to filter cats by age and adoption status; frustrated by out-of-stock items in cart at checkout
- Key flows: Browse → Filter → Wishlist → Cart → Checkout with split order (adoption + purchase)

### Persona 2: Carlos — Store Staff Member
- Age: 35 | Location: In-store | Device: Desktop
- Goal: Update pet health status and mark a dog as sold after in-store adoption
- Pain: Currently updates a spreadsheet and forgets to sync the website; customers call about pets already sold
- Key flows: Staff login → Pet listing → Edit availability → Save

### Persona 3: Admin — Store Owner / Manager
- Age: 45 | Device: Desktop
- Goal: See daily sales report and create a 10%-off coupon for the weekend
- Pain: Currently exports data manually to Excel for any reporting
- Key flows: Admin login → Reports → Dashboard → Coupon → Create

---

## Section 4: Functional Requirements

## FR-001: Pet Catalog Browse
**Description:** Customers (guest and registered) must be able to browse pets by category with filtering and pagination.
**Acceptance Criteria:**
- Given the homepage, system displays featured pets and new arrivals (last 14 days)
- Given a category selection, system returns all pets in that category paginated at 20/page
- Given filters (species, age group, price range, availability), system returns filtered results within 500ms
- Age group buckets: Puppy/Kitten (<1yr), Adult (1–7yr), Senior (>7yr)
- Availability filter values: Available for Purchase, Available for Adoption, Sold/Adopted (hidden by default)
- Each listing card shows: photo, name, breed, age, price or 'Free Adoption', availability badge

## FR-002: Pet Detail Page
**Description:** Each pet must have a dedicated detail page with full information.
**Acceptance Criteria:**
- Page displays: all photos (carousel), name, species, breed, age, price, health status, vaccination record summary, description, availability
- If available for adoption → 'Apply to Adopt' CTA; if for purchase → 'Add to Cart' CTA; if sold → 'Notify when similar' CTA
- Related pets section shows ≥3 same-species pets

## FR-003: Pet Supplies Catalog
**Description:** Customers can browse and purchase pet supplies with variants.
**Acceptance Criteria:**
- Product listing shows: image, name, brand, price (lowest variant), rating (if any), stock badge
- Product detail shows all variants (size/weight) with individual prices and stock; selecting variant updates price display
- Out-of-stock variants show 'Out of Stock' and disable Add to Cart

## FR-004: Customer Registration & Login
**Description:** New users can register; existing users can log in and manage their account.
**Acceptance Criteria:**
- Registration requires: email (unique), password (complexity rules per security policy), first name, last name, phone (optional)
- Email verification link sent on registration; account inactive until verified
- Login accepts email + password; returns session token
- Password reset via email link (24h expiry, single use)
- Account deletion removes all PII within 30 days (GDPR Art.17); order records anonymised, not deleted
- Guest checkout allowed without registration; cart is session-scoped (browser session only)

## FR-005: Wishlist
**Description:** Registered users can save and share wishlists.
**Acceptance Criteria:**
- Add/remove pet or product from wishlist; persists across sessions indefinitely
- Wishlist page shows current price and availability status for each saved item
- 'Share' generates a read-only public URL valid for 30 days
- If item price drops by ≥10%, user receives in-app notification

## FR-006: Shopping Cart & Checkout
**Description:** Customers can add items to cart and complete checkout in ≤5 steps.
**Acceptance Criteria:**
- Cart persists 7 days for registered users; session-only for guests
- Cart shows: item thumbnail, name, quantity (products only — pets are qty 1), unit price, line total, cart total
- Coupon code field: valid code applies discount to cart total; invalid code shows descriptive error
- Checkout step 1: Cart review
- Checkout step 2: Shipping address (saved addresses shown for registered users; guest enters manually)
- Checkout step 3: Shipping method — Standard (5–7 days, free over $50), Express (2 days, $12.99), Same-day (local zip codes only, $19.99)
- Checkout step 4: Payment — Stripe card, PayPal, Cash on Delivery (COD only for orders with local delivery address)
- Checkout step 5: Order confirmation page + confirmation email within 60 seconds
- Adoption items checkout as $0 line item; deposit amount configurable per pet by staff

## FR-007: Order Management (Customer)
**Description:** Registered customers and guests can view and manage their orders.
**Acceptance Criteria:**
- Order list shows (registered users): order ID, date, status, item count, total, action buttons
- Order detail shows: all items, shipping address, payment method, tracking info (when available), status timeline
- Cancel order: allowed if status = Pending AND placed within 60 minutes; triggers refund if card payment
- Refund request: allowed within 7 calendar days of delivery; customer selects items and reason; staff reviews
- PDF invoice downloadable from order detail page
- Guest order lookup: guests can retrieve their order via GET /orders/lookup?order_id=<id>&email=<email>; the email must match the guest_email on the order (case-insensitive); returns same order detail view as registered user; no account required
- Guest order lookup rate-limited: max 5 lookup attempts per IP per 10 minutes to prevent enumeration

## FR-008: Staff Portal
**Description:** Staff can manage listings and orders via a separate authenticated portal.
**Acceptance Criteria:**
- Staff login is separate from customer login; same email/password system, different role
- Order queue: filterable by status, date range, assigned staff; bulk status update (up to 50 orders)
- Pet listing management: create/edit/delete pet with all fields including photo upload (≤10 images, each ≤5MB, JPEG/PNG only)
- Product inventory: update stock count, price, variant availability
- Low-stock alert: configurable threshold per product (default: 5 units); alert shown in staff dashboard and sent by email daily
- Customer inquiry inbox: view and reply to messages sent via Contact Us form

## FR-009: Admin Panel
**Description:** Administrators have full platform control beyond staff capabilities.
**Acceptance Criteria:**
- User list: search by email/name, view account status, ban (soft-delete) or permanently delete users
- Staff management: invite by email, assign role (Staff), deactivate account
- Coupon management: create coupon (code, type: percentage/fixed, value, max uses, expiry date); list active/expired coupons; deactivate
- Sales reports: filterable by date range; metrics: gross revenue, orders placed, avg order value, top 10 products, new registrations
- System settings: store name, address, contact email, business hours, tax rate (%), free-shipping threshold
- Email template editor: edit subject and body for each system email type (order confirmation, shipping, etc.)

## FR-010: Notifications
**Description:** System sends timely notifications across channels.
**Acceptance Criteria:**
- Email: order confirmation (immediate), shipping update (on status change to Shipped), delivery confirmation (on Delivered), account verification, password reset, low-stock alert (daily digest to staff)
- In-app: order status changes shown as notification bell; wishlist price drop alerts
- SMS (optional, opt-in): sent on Shipped and Delivered status; uses Twilio (or TBD provider); customer opts in at checkout or profile
- All notification preferences manageable from customer profile settings

## FR-011: Search & Recommendations
**Description:** Customers can find pets and products via search.
**Acceptance Criteria:**
- Search bar on all pages; searches pets and products simultaneously; returns results in ≤500ms
- Autocomplete shows top 5 suggestions after 2 characters typed
- 'Customers also viewed' shows ≤6 items on pet/product detail page (collaborative-filter based, or most-viewed fallback for cold start)
- Recently viewed: last 10 items; session-based for guests, DB-persisted for registered users

## FR-012: Reviews & Ratings
**Description:** Registered customers can review products they have purchased.
**Acceptance Criteria:**
- Only users with a Delivered order containing the product can submit a review
- Review: 1–5 star rating (required), text (optional, max 500 chars), one per user per product
- Reviews visible only after staff approval; staff can reject with a reason (not shown to reviewer)
- Average rating calculated from approved reviews; displayed as star graphic on listing and detail page

## FR-013: Pet Reservation Lock
**Description:** When a customer adds a pet to cart, the system must apply a time-limited reservation lock to prevent simultaneous purchase by another customer.
**Acceptance Criteria:**
- When a pet is added to cart, system creates a pet_reservation record: pet_id, session_id (or user_id), reserved_at, expires_at (reserved_at + 15 minutes)
- While reservation is active, pet status is displayed as 'Reserved' to all other customers; Add to Cart is disabled
- If the reservation expires without checkout completing, the lock is automatically released (background job or DB trigger): pet status reverts to 'available'
- If checkout completes successfully, reservation is converted to a permanent status change (sold/adopted)
- A customer cannot hold more than 1 active reservation on the same pet (idempotent: re-adding refreshes expiry)
- Reservation expiry check runs every 5 minutes; expired reservations released in batch
- pets.status ENUM includes 'reserved' to reflect this state in the data model

---

## Section 5: Non-Functional Requirements

## Performance
- NFR-P01: Homepage LCP (Largest Contentful Paint) < 2.5 seconds on 4G mobile (Lighthouse score ≥ 80)
- NFR-P02: API response p99 < 300ms for catalog/search endpoints under 500 concurrent users, measured at load balancer
- NFR-P03: Checkout flow completion (cart → confirmation) must not exceed 5 seconds end-to-end under normal load
- NFR-P04: Pet/product images served from CDN; original uploaded to S3, CDN-optimised WebP/AVIF served to browser
- NFR-P05: Search results returned within 500ms p95 for queries up to 50 characters

## Security
- NFR-S01: All passwords hashed with bcrypt (cost factor ≥ 12); plaintext never stored or logged
- NFR-S02: Payment card data handled exclusively by Stripe (PCI DSS SAQ-A compliance) — card numbers never touch PetStore servers
- NFR-S03: All HTTP traffic redirected to HTTPS; TLS 1.2+ enforced; TLS 1.0/1.1 disabled
- NFR-S04: JWT or session tokens for authentication; tokens expire after 24h inactivity for customers, 8h for staff/admin
- NFR-S05: Admin and Staff portals require IP allowlisting OR MFA (decision TBD — see OQ-007)
- NFR-S06: OWASP Top-10 mitigations: parameterised queries (SQLi), CSP headers (XSS), CSRF tokens on all state-changing forms
- NFR-S07: File upload validation: MIME type + file header check (not just extension); max 5MB per image; virus scan via ClamAV or equivalent
- NFR-S08: Rate limiting: 60 req/min per IP on public API; 10 req/min on /auth/* endpoints
- NFR-S09: PII at rest encrypted: customer email, phone, address fields encrypted using AES-256 in DB (application-level)
- NFR-S10: Audit log for all admin actions (user ban, staff invite, coupon create/delete) retained 1 year

## Availability & Reliability
- NFR-A01: 99.5% monthly uptime SLA (≤ 3.6 hours downtime/month)
- NFR-A02: RTO (Recovery Time Objective): 2 hours; RPO (Recovery Point Objective): 1 hour
- NFR-A03: Daily automated DB backups retained 30 days; weekly backups retained 6 months
- NFR-A04: Health check endpoint GET /health returns HTTP 200; used by load balancer; response < 100ms

## Scalability
- NFR-SC01: Architecture must support horizontal scaling of API tier (stateless design, sessions in Redis)
- NFR-SC02: DB read replicas provisioned for catalog/search queries; writes go to primary
- NFR-SC03: System must handle 10x traffic spike (Black Friday scenario) via auto-scaling group; scale-out time < 3 minutes

## Accessibility
- NFR-AC01: UI must conform to WCAG 2.1 Level AA
- NFR-AC02: All images must have descriptive alt text; form fields must have associated labels
- NFR-AC03: Keyboard navigation must be fully functional for all checkout steps
- NFR-AC04: Colour contrast ratio ≥ 4.5:1 for all body text
- NFR-AC05: Automated accessibility gate in CI: axe-core integrated into the end-to-end test suite; zero critical or serious violations permitted to merge to main; violation report published as CI artifact on each PR
- NFR-AC06: Manual screen-reader regression test required before each production release: checkout flow (cart → confirmation) tested with NVDA + Chrome and VoiceOver + Safari; pass criteria: all form fields announced correctly, all error messages surfaced by screen reader; sign-off by QA lead documented in release checklist

## Compliance
- NFR-C01: GDPR: user data export on request (Art.20) within 30 days; deletion (Art.17) within 30 days
- NFR-C02: CAN-SPAM / CASL: all marketing emails include unsubscribe link; opt-out processed within 10 business days
- NFR-C03: Cookie consent banner required; analytics cookies opt-in only (GDPR Art.6)

---

## Section 6: Data Requirements

## Core Entities

### users
| Field | Type | Constraints | PII | Encrypted |
|---|---|---|---|---|
| id | UUID | PK | No | No |
| email | VARCHAR(320) | UNIQUE, NOT NULL, indexed | Yes | Yes |
| password_hash | VARCHAR(60) | NOT NULL | No | No |
| first_name | VARCHAR(100) | NOT NULL | Yes | Yes |
| last_name | VARCHAR(100) | NOT NULL | Yes | Yes |
| phone | VARCHAR(20) | NULLABLE | Yes | Yes |
| role | ENUM(customer,staff,admin) | NOT NULL, DEFAULT customer | No | No |
| is_verified | BOOLEAN | DEFAULT false | No | No |
| is_banned | BOOLEAN | DEFAULT false | No | No |
| deleted_at | TIMESTAMP | NULLABLE (soft delete) | No | No |
| created_at | TIMESTAMP | DEFAULT NOW() | No | No |

### pets
| Field | Type | Constraints | PII |
|---|---|---|---|
| id | UUID | PK | No |
| name | VARCHAR(100) | NOT NULL | No |
| species | ENUM(dog,cat,fish,bird,reptile,small_animal) | NOT NULL | No |
| breed | VARCHAR(100) | NULLABLE | No |
| age_months | INTEGER | NOT NULL | No |
| price_cents | INTEGER | NOT NULL, DEFAULT 0 (adoption) | No |
| listing_type | ENUM(purchase,adoption) | NOT NULL | No |
| status | ENUM(available,reserved,sold,adopted) | NOT NULL, DEFAULT available | No |
| health_status | TEXT | NULLABLE | No |
| vaccination_summary | TEXT | NULLABLE | No |
| description | TEXT | NULLABLE | No |
| created_by | UUID | FK → users.id | No |
| created_at | TIMESTAMP | DEFAULT NOW() | No |

### pet_reservations
| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | UUID | PK | |
| pet_id | UUID | FK → pets.id, UNIQUE (only 1 active reservation per pet) | Unique constraint enforces single-holder lock |
| user_id | UUID | FK → users.id, NULLABLE | NULL for guest reservations |
| session_id | VARCHAR(128) | NULLABLE | Guest session token; set when user_id is NULL |
| reserved_at | TIMESTAMP | NOT NULL, DEFAULT NOW() | |
| expires_at | TIMESTAMP | NOT NULL | reserved_at + 15 minutes |
| released_at | TIMESTAMP | NULLABLE | Set when reservation expires or checkout completes |
| status | ENUM(active,expired,converted) | NOT NULL, DEFAULT active | converted = checkout completed |

**Notes:**
- DB-level UNIQUE constraint on (pet_id) WHERE status = 'active' prevents race conditions (partial unique index)
- Reservation release job: cron every 5 minutes; sets status = 'expired', released_at = NOW() for all rows where expires_at < NOW() AND status = 'active'; updates pets.status back to 'available'
- On successful checkout: UPDATE pet_reservations SET status = 'converted'; UPDATE pets SET status = 'sold' (or 'adopted')

### products
| Field | Type | Constraints | PII |
|---|---|---|---|
| id | UUID | PK | No |
| name | VARCHAR(200) | NOT NULL | No |
| category | VARCHAR(100) | NOT NULL, indexed | No |
| brand | VARCHAR(100) | NULLABLE | No |
| description | TEXT | NULLABLE | No |
| base_price_cents | INTEGER | NOT NULL | No |
| is_active | BOOLEAN | DEFAULT true | No |

### product_variants
| Field | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| product_id | UUID | FK → products.id |
| label | VARCHAR(100) | NOT NULL (e.g. '5kg bag') |
| price_cents | INTEGER | NOT NULL |
| stock_count | INTEGER | NOT NULL, DEFAULT 0 |
| sku | VARCHAR(100) | UNIQUE |

### orders
| Field | Type | Constraints | PII |
|---|---|---|---|
| id | UUID | PK | No |
| user_id | UUID | FK → users.id NULLABLE (guest) | No |
| guest_email | VARCHAR(320) | NULLABLE | Yes (encrypted) |
| guest_email_lookup_hash | VARCHAR(64) | NULLABLE | No (SHA-256 of normalised email — used for guest order lookup without decrypting PII) |
| status | ENUM(pending,confirmed,preparing,shipped,delivered,cancelled,refunded) | NOT NULL | No |
| subtotal_cents | INTEGER | NOT NULL | No |
| discount_cents | INTEGER | DEFAULT 0 | No |
| shipping_cents | INTEGER | NOT NULL | No |
| tax_cents | INTEGER | NOT NULL | No |
| total_cents | INTEGER | NOT NULL | No |
| payment_method | ENUM(stripe,paypal,cod) | NOT NULL | No |
| stripe_payment_intent_id | VARCHAR(100) | NULLABLE | No |
| placed_at | TIMESTAMP | NOT NULL | No |
| cancelled_at | TIMESTAMP | NULLABLE | No |

**Guest order lookup:** orders.guest_email_lookup_hash stores SHA-256(lowercase(guest_email)). The lookup endpoint matches on (id, guest_email_lookup_hash) — no PII decryption required for the match check.

### addresses
| Field | Type | PII | Encrypted |
|---|---|---|---|
| id | UUID | No | No |
| user_id | UUID | No | No |
| label | VARCHAR(50) | No | No |
| line1 | VARCHAR(200) | Yes | Yes |
| line2 | VARCHAR(200) | Yes | Yes |
| city | VARCHAR(100) | Yes | Yes |
| state | VARCHAR(100) | Yes | Yes |
| postal_code | VARCHAR(20) | Yes | Yes |
| country_code | CHAR(2) | No | No |
| is_default | BOOLEAN | No | No |

## Retention Policy
- users (active): indefinite; soft-deleted users: PII purged after 30 days, anonymised record kept for audit
- orders: retained indefinitely (financial records); PII columns anonymised if user deletes account
- pet_reservations: hard-deleted 7 days after released_at or expires_at (whichever is later); active reservations retained
- pet_images / product_images (S3): retained while listing is active; purged 90 days after deletion
- audit_log: 1 year (NFR-S10)
- session data (Redis): expires with token (24h customer / 8h staff)

## PII Summary
- Encrypted at rest (AES-256 application-level): email, first_name, last_name, phone, address fields, guest_email
- Hashed (bcrypt): password
- Hashed (SHA-256, non-reversible): guest_email_lookup_hash (used for guest order lookup only)
- Never stored: card numbers, CVV, full PAN (Stripe tokenises)

---

## Section 7: Integration Requirements

## INT-001: Stripe (Payment Processing)
- **Direction:** Outbound (PetStore backend → Stripe API)
- **SDK:** Stripe Node.js SDK v14+
- **PCI Scope Declaration (SAQ-A):** PetStore qualifies for PCI DSS SAQ-A because: (1) card fields rendered exclusively via Stripe.js/Elements in a Stripe-hosted iframe; (2) no card data transits PetStore servers; (3) server only receives PaymentIntent IDs and webhook events — never card numbers, CVV, or expiry
- **Cardholder Data Flow:**
  Browser (Stripe.js) → Stripe servers (card tokenisation) → PetStore backend receives only: payment_intent_id, status
  PetStore backend → Stripe API (create/confirm PaymentIntent using intent ID only)
- **Webhook Logging Rule:** Stripe webhook payloads MUST be logged with card_* fields redacted before writing to any log sink. Code review checklist item: grep for card_ in logging calls
- **Flows:**
  - Card payment: create PaymentIntent → confirm on client via Stripe.js → webhook confirms server-side
  - Refund: create Refund object linked to PaymentIntent
- **Webhook Events:** payment_intent.succeeded, payment_intent.payment_failed, charge.refunded
- **Keys:** Publishable key in frontend env var; Secret key in AWS Secrets Manager; Webhook signing secret stored separately in Secrets Manager
- **Failure Mode:** PaymentIntent failure → order stays Pending; customer shown Stripe error code mapped to human-readable message (card_declined, insufficient_funds, etc.); retry allowed

## INT-002: PayPal (Alternative Payment) — OQ-009 to confirm if v1.0
- **Direction:** Redirect flow (customer → PayPal approval → return with token)
- **API:** PayPal Orders API v2
- **Flow:** Create Order → redirect to PayPal approval URL → capture on return
- **Failure Mode:** Timeout or cancellation → order stays Pending; customer returned to checkout step 4

## INT-003: AWS S3 (File Storage)
- **Direction:** Outbound upload; frontend reads via CloudFront CDN
- **Usage:** Pet images, product images, PDF invoices, exported reports
- **Bucket Policy:** Private; reads via CloudFront signed cookies (TTL 1h)
- **Image Pipeline:** On upload → resize to: thumbnail (200×200), card (600×400), full (1200×900); store all three; serve WebP with JPEG fallback via CloudFront
- **Max object size:** 5MB per image (enforced server-side before S3 upload, after virus scan passes)

## INT-004: Email Provider (Transactional)
- **Provider:** TBD — see OQ-005 (candidates: AWS SES, SendGrid, Postmark)
- **Abstract Interface:** { to, subject, body_text, body_html, template_id? }
- **Events:** order_confirmation, shipping_update, delivery_confirmation, account_verification, password_reset, low_stock_digest, refund_confirmation
- **SLA:** Delivery within 60 seconds p95; retry 3× exponential backoff; non-blocking on failure

## INT-005: Twilio (Optional SMS)
- **Direction:** Outbound; opt-in only; OTP verification required before first SMS
- **Trigger:** Order Shipped, Order Delivered
- **Failure Mode:** Non-blocking; no retry (duplicate SMS risk); log failure

## INT-006: PostgreSQL 15+ (Primary DB)
- **Connection:** PgBouncer pool; max 100 connections to primary; 1 read replica for catalog/search

## INT-007: Redis 7+ (Session & Cache)
- **Usage:** Session storage, search cache (5-min TTL), recently-viewed items
- **Failure Mode:** Fall back to stateless JWT; cache miss → DB query

## INT-008: Virus Scanner (ClamAV)
- **Deployment:** ClamAV running as a sidecar container on the upload service (or async Lambda for serverless deployments)
- **Trigger:** Every file upload before it is persisted to S3
- **Latency Budget:** Scan must complete in < 3 seconds; if timeout → treat as failed (reject upload)
- **On Clean:** Proceed with S3 upload and image pipeline
- **On Infected:** File quarantined to s3://petstore-quarantine/ bucket (not deleted — retained for forensics, 90-day lifecycle); upload API returns HTTP 422 with error: 'File failed security scan'
- **Signature Updates:** ClamAV definitions updated daily via freshclam daemon; alert if definitions > 48 hours old

---

## Section 8: Constraints & Risks

## Technical Constraints
- TC-001: Frontend must be Next.js (SSR/SSG for SEO on catalog pages); React for SPA sections
- TC-002: Backend must be Node.js REST API; GraphQL not in scope for v1.0
- TC-003: Database is PostgreSQL 15+; no NoSQL substitutes for primary data store
- TC-004: All payments via Stripe or PayPal — no custom card processing; PCI SAQ-A compliance required
- TC-005: Image storage on AWS S3 + CloudFront CDN; local file storage not permitted in production
- TC-006: Deployment on AWS (region TBD — see OQ-006); no other cloud providers for v1.0
- TC-007: API Versioning Strategy
  - All REST endpoints prefixed with /api/v1/; no unversioned public endpoints
  - Versioning is URL-path based (not header-based) for simplicity and cacheability
  - Additive changes (new optional fields, new endpoints) are allowed within v1 without a new version
  - Breaking changes (removed fields, changed field types, changed status codes) require a new version (/api/v2/)
  - When v2 is released: v1 is supported for a minimum of 12 months from v2 GA date
  - Deprecation notice: Sunset header returned on all v1 responses starting 90 days before v1 end-of-life
  - Version lifecycle documented at GET /api/versions (returns: version, status: active|deprecated|sunset, sunset_date)

## Business Constraints
- BC-001: Launch target Q3 2026 — hard deadline tied to seasonal peak (back-to-school pet adoption drive)
- BC-002: Stripe account must be fully verified (KYB) before payment processing can go live — timeline unknown
- BC-003: GDPR and CAN-SPAM compliance mandatory before launch; legal review of Privacy Policy and ToS pending
- BC-004: Cash on Delivery only available for orders with delivery addresses within defined local zip codes (list TBD — see OQ-003)
- BC-005: Staff maximum 10 concurrent users in v1.0; admin maximum 3 concurrent users

## Risk Register
| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Stripe KYB approval delayed past launch date | Medium | Critical | Start Stripe application immediately; have PayPal as fallback payment method |
| Pet inventory overselling (two users buy same pet simultaneously) | High | High | DB-level reservation lock via pet_reservations table (FR-013); partial unique index on pet_id WHERE status='active' prevents race at DB level |
| S3 image upload costs spike from large uploads | Low | Medium | Enforce 5MB server-side limit; compress images in pipeline; set S3 lifecycle rules |
| GDPR non-compliance at launch | Medium | Critical | Engage legal counsel now; build data export and deletion workflows in sprint 1 |
| Search performance degrades at scale | Medium | High | Use PostgreSQL full-text search with GIN index for v1.0; plan Elasticsearch migration for v1.1 |
| Staff portal security breach via compromised staff account | Low | Critical | Enforce MFA or IP allowlisting for staff/admin portal (NFR-S05); audit log all actions |
| Payment fraud (card testing attacks) | Medium | High | Enable Stripe Radar fraud rules; rate-limit /checkout endpoint; CAPTCHA on guest checkout |
| Q3 2026 deadline slippage | Medium | High | Define MVP feature set that can be descoped (SMS, recommendations, review moderation) if timeline is at risk |
| Guest order lookup used to enumerate orders | Medium | Medium | Rate-limit lookup endpoint (max 5 attempts per IP per 10 min); match on (order_id + email hash) — neither alone is sufficient |

---

## Section 9: Open Questions

| # | Question | Owner | Due Date |
|---|---|---|---|
| OQ-001 | What is the exact list of pet species and sub-categories supported at launch? The source PRD lists 6 but does not define sub-breeds or age validation rules per species. | Product Manager | 2026-04-18 |
| OQ-002 | What is the adoption deposit amount? FR-006 says 'configurable per pet by staff' but no default or range is specified. This affects the data model and UI. | Store Owner | 2026-04-11 |
| OQ-003 | What zip codes are eligible for Same-day delivery and Cash on Delivery? This list is needed before shipping/checkout logic can be built. | Store Owner | 2026-04-11 |
| OQ-004 | Which tax jurisdictions apply? Source PRD says 'tax rates configurable' but does not specify whether tax is per-product, per-state, or per-country. Tax engine complexity varies greatly. | Finance / Legal | 2026-04-25 |
| OQ-005 | Which transactional email provider will be used (AWS SES, SendGrid, Postmark)? Credentials and account needed before INT-004 adapter can be built. | DevOps Lead | 2026-04-18 |
| OQ-006 | Which AWS region will host the application? Affects data residency for GDPR (EU customers), latency, and DR strategy. | DevOps Lead | 2026-04-18 |
| OQ-007 | Will Staff/Admin portal use MFA or IP allowlisting (NFR-S05)? MFA adds implementation effort; IP allowlisting is simpler but less flexible for remote staff. | Store Owner + Security | 2026-04-18 |
| OQ-008 | What is the review moderation SLA? FR-012 says staff must approve reviews but no time SLA is defined — affects customer expectation setting. | Product Manager | 2026-04-25 |
| OQ-009 | Is PayPal required for v1.0 or is it a v1.1 feature? Stripe alone covers most users; PayPal adds significant integration complexity. | Store Owner | 2026-04-11 |
| OQ-010 | What are the photography guidelines for pet listings? Staff will upload images; without standards, image quality will be inconsistent and could harm conversion rates. | Marketing / Store Owner | 2026-04-25 |

---

## Section 10: Revision History

| Date | Version | Author | Summary |
|---|---|---|---|
| 2026-04-04 | 1.0.0 | PO-1 (automated) | Initial Tech PRD created from source PRD: prd/inbox/petstore_prd.md (963 words). Covers 12 FRs, 25 NFRs, 7 integrations, 8 risks, 10 open questions. |

---
