# 🏢 ThinkRealty Ownership Transfer System

This project is a backend implementation of a real estate ownership transfer system for ThinkRealty, a Dubai-based platform. It is designed to handle complex real estate scenarios like joint ownership, corporate ownership, inheritance transfers, and court-ordered transactions.

---

## 📌 Features

- Ownership transfer with business rule enforcement
- Emirates ID format validation
- Historical ownership tracking (audit-safe)
- Redis caching for performance
- Joint ownership handling
- FastAPI-based RESTful APIs
- PostgreSQL database with Alembic migrations
- Dockerized for easy local setup

---

## ⚙️ Tech Stack

- **Backend**: FastAPI (Python 3.11)
- **Database**: PostgreSQL 15
- **Cache**: Redis 7
- **ORM**: SQLAlchemy + Alembic
- **Containerization**: Docker + Docker Compose

---

## 🚀 Setup Instructions

### 1. 📁 Clone the Repository

```bash
git clone https://github.com/Maham-Wajid/ownership-transfer-system.git
cd thinkrealty-backend
```

### 2. 📦 Create `.env` File

```env
# .env
POSTGRES_USER=thinkrealty
POSTGRES_PASSWORD=thinkrealtypass
POSTGRES_DB=thinkrealty
DATABASE_URL=postgresql://thinkrealty:thinkrealtypass@db:5432/thinkrealty
REDIS_URL=redis://redis:6379/0
```

### 3. 🐳 Start the Application

```bash
docker-compose up --build
```

- FastAPI runs on: `http://localhost:8000`
- Swagger docs: `http://localhost:8000/docs`

---

## 📄 Migrations (Using Alembic)

To generate a new migration:

```bash
docker-compose exec -it ownership-transfer-system alembic revision --autogenerate -m "Your message"
```

To apply migrations:

```bash
docker-compose exec -it ownership-transfer-system alembic upgrade head
```

---

## 🔌 API Endpoints

### Ownership Transfer
``` POST /api/v1/ownership/transfers/initiate ```
Handles ownership transfer execution with all business validations, audit logging, and caching.

``` POST /api/v1/ownership/validate-transfer ```
Dry-run validation endpoint that checks transfer payload and returns errors/suggestions without committing changes.

### Portfolio
``` GET /api/v1/owners/{owner_id}/portfolio ```
Returns owner portfolio summary with estimated values, joint owners, holding days, and ROI.
Cached in Redis for performance.

### Joint Ownership Manager
``` POST /api/v1/joint/split ```
Splits one owner’s share into multiple owners’ shares.

``` POST /api/v1/joint/consolidate ```
Consolidates multiple owners’ shares into a single owner.

``` POST /api/v1/joint/redistribute ```
Redistributes shares among existing owners.

---

## 🗃️ Database Tables

- `units` – Real estate units
- `owners` – Individuals or corporates
- `ownership_history` – Current + historical ownership records
- `ownership_transfers` – Transfer events
- `transfer_documents` – Legal docs for transfers
- `audit_logs` – System-level change history

---

## 🧪 Testing

Tests are located in the `tests/` directory. You can run them with:

```bash
docker exec -it ownership-transfer-system pytest
```

---

## 🔁 Redis Caching

Used to cache:
- Owner portfolio views
- Transfer status
- Ownership validation results

Cache keys follow the structure:
- Keys used:
``` owner:portfolio:{owner_id}:{filters} – Cached portfolio response ```
> **Note:** `{filters}` represents any filter parameters applied to the portfolio endpoint, such as `property_type`, `status`, or `date_range`. These are typically encoded as a query string (e.g., `property_type=apartment&status=active`). If no filters are used, this part is left empty or set to `all`.

``` transfer:status:{transfer_id} – Transfer processing status ```
``` validation:{hash} – Cached validation results ```

- Cache invalidation:
Portfolio cache is cleared for affected owners on every transfer
Transfer status expires after 1 hour

---

## 📑 Documentation

Once running, visit:  
📚 `http://localhost:8000/docs` (Swagger UI)

---

## 📂 Project Structure

```
app/
├── router/               # FastAPI routers
├── db/                   # DB session, base, migrations
├── models/               # SQLAlchemy models
├── schemas/              # Pydantic request/response schemas
├── services/             # Business logic
├── core/                 # Config, constants, utilities
└── main.py               # FastAPI entrypoint
```

---

## 🧠 Notes

- All ownership transitions maintain historical traceability.
- All validations follow UAE real estate standards (as per assessment).
- Redis is optional but boosts performance for read-heavy endpoints.

---

## 🧑‍💻 Author

**Maham Wajid** – Software Engineer  
GitHub: [@Maham-Wajid](https://github.com/Maham-Wajid)

---

## ✅ Assessment Coverage

- [x] Task 1 – Database schema + migrations + validations
- [x] Task 2 – API endpoints with business logic
- [x] Task 3 – Joint ownership handling (split, consolidate, redistribute)
- [ ] Task 4 – Advanced queries for audit and analytics
