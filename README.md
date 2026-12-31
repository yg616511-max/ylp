# YLPay - Crypto Payment Platform

A full-stack payment platform supporting fiat (CNY) and crypto (USDT/USDC) transactions with exchange integration, secure card/wallet management, and automated order processing.

## 🏗 Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Flutter App   │────▶│   Nginx Proxy   │────▶│  FastAPI Backend│
│  (iOS/Android/  │     │  (SSL/Rate      │     │  (Python 3.12)  │
│   Web/Desktop)  │     │   Limiting)     │     │                 │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                    ┌─────────────────┐                 │
                    │   PostgreSQL    │◀────────────────┘
                    │   (Primary DB)  │
                    └─────────────────┘
                    ┌─────────────────┐
                    │     Redis       │
                    │  (Cache/Queue)  │
                    └─────────────────┘
                    ┌─────────────────┐
                    │   Celery        │
                    │  (Async Tasks)  │
                    └─────────────────┘
```

## 🚀 Tech Stack

### Backend
- **FastAPI** - Modern, fast web framework
- **SQLAlchemy 2.0** - Async ORM with PostgreSQL
- **Alembic** - Database migrations
- **Pydantic v2** - Data validation & serialization
- **python-jose / passlib** - JWT auth & bcrypt hashing
- **cryptography** - AES-256-GCM encryption
- **httpx / aiohttp** - Async HTTP clients for exchanges
- **Celery + Redis** - Async task queue
- **structlog** - Structured logging

### Frontend
- **Flutter 3.22+** - Cross-platform UI
- **Riverpod** - State management
- **go_router** - Declarative routing
- **Dio + Retrofit** - Type-safe networking
- **Freezed** - Immutable data classes
- **Hive** - Local storage

### Infrastructure
- **Docker Compose** - Local development
- **Nginx** - Reverse proxy, SSL, rate limiting
- **PostgreSQL 16** - Primary database
- **Redis 7** - Cache & message broker
- **GitHub Actions** - CI/CD pipeline

## 🔐 Security Features

| Feature | Implementation |
|---------|---------------|
| **Password Hashing** | bcrypt (cost=12) |
| **JWT Auth** | HS256, 30min access tokens |
| **Card Encryption** | AES-256-GCM (full PAN encrypted) |
| **Card Hashing** | HMAC-SHA256 (for duplicate detection) |
| **Wallet Encryption** | AES-256-GCM (provider_user_id) |
| **API Rate Limiting** | Token bucket (per-user, per-endpoint) |
| **Webhook Verification** | HMAC-SHA256 (Binance/Huobi), RSA-SHA256 (WeChat/Alipay/UnionPay) |
| **Idempotency** | Client-generated keys + server validation |
| **Audit Logging** | All state transitions recorded |

## 📦 Core Domain Models

### Crypto Order State Machine
```
CREATED → SUBMITTING → SUBMITTED → PENDING → PARTIALLY_FILLED → FILLED
                                                            │
                                              WITHDRAWING → WITHDRAWAL_PENDING → WITHDRAWAL_COMPLETED → COMPLETED
```

Valid transitions enforced at database and application level with audit trail.

### Payment Methods
- **Bank Cards** - Debit/Credit/Prepaid (encrypted storage, last4 display)
- **Digital Wallets** - WeChat Pay, Alipay, UnionPay (encrypted provider_user_id)

### Exchange Integration
- **Binance** - Spot MARKET/LIMIT orders, withdrawal automation
- **Huobi/HTX** - Spot MARKET/LIMIT orders, withdrawal automation
- **Auto-transfer** - Filled orders → withdrawal to configured deposit address

## 🛠 Local Development

### Prerequisites
- Docker & Docker Compose v2
- Python 3.12+ (for local backend dev)
- Flutter 3.22+ (for frontend dev)

### Quick Start
```bash
# 1. Clone and configure
git clone <repo>
cd YLPay
cp .env.example .env
# Edit .env with your API keys

# 2. Start all services
docker-compose up -d

# 3. Verify services
curl http://localhost:8000/config/health
# {"status":"healthy"}

# 4. Run database migrations (if needed)
docker-compose exec backend alembic upgrade head
```

### Backend Development
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run with auto-reload
uvicorn app.main:app --reload --port 8000

# Run tests
pytest tests/ -v --cov=app

# Run migrations
alembic revision --autogenerate -m "description"
alembic upgrade head
```

### Frontend Development
```bash
cd frontend
flutter pub get
flutter pub run build_runner build --delete-conflicting-outputs

# Run on device/emulator
flutter run -d chrome          # Web
flutter run -d android         # Android
flutter run -d ios             # iOS (macOS only)

# Build releases
flutter build web --release
flutter build apk --release
flutter build ios --release    # macOS only
```

## 🔧 Configuration

### Environment Variables
See `.env.example` for all configurable options. Key categories:

| Category | Variables |
|----------|-----------|
| Database | `POSTGRES_*`, `DATABASE_URL` |
| Auth | `JWT_SECRET_KEY`, `JWT_*` |
| Encryption | `AES_KEY`, `AES_SALT`, `*_HASH_SECRET` |
| Exchanges | `BINANCE_*`, `HUOBI_*` |
| Payments | `WECHAT_*`, `ALIPAY_*`, `UNIONPAY_*` |

### Exchange API Setup
1. **Binance**: Create API key with "Spot Trading" + "Withdraw" permissions
2. **Huobi**: Create API key with "Trade" + "Withdraw" permissions
3. **IP Whitelist**: Add your server IPs to exchange API restrictions

### Payment Provider Setup
1. **WeChat Pay**: Apply for merchant account, configure JSAPI/Native/App payment
2. **Alipay**: Apply for merchant account, generate RSA2 key pair
3. **UnionPay**: Apply for merchant account, obtain certificates

## 📡 API Endpoints

### Authentication
```
POST   /api/v1/auth/register     # Register new user
POST   /api/v1/auth/login        # Login (username/email + password)
GET    /api/v1/auth/me           # Get current user profile
POST   /api/v1/auth/refresh      # Refresh access token
POST   /api/v1/auth/logout       # Logout
POST   /api/v1/auth/change-password
PATCH  /api/v1/auth/me           # Update profile
```

### Bank Cards
```
POST   /api/v1/cards/bind        # Bind new card
GET    /api/v1/cards/list        # List user's cards
GET    /api/v1/cards/{id}        # Get card details
PUT    /api/v1/cards/{id}        # Update card metadata
POST   /api/v1/cards/{id}/set-default
DELETE /api/v1/cards/{id}        # Soft delete
POST   /api/v1/cards/{id}/verify # Verify card
```

### Digital Wallets
```
POST   /api/v1/wallets/bind      # Bind wallet
GET    /api/v1/wallets/list      # List wallets
GET    /api/v1/wallets/{id}
PUT    /api/v1/wallets/{id}
POST   /api/v1/wallets/{id}/set-default
DELETE /api/v1/wallets/{id}
POST   /api/v1/wallets/{id}/verify
```

### Crypto Orders
```
POST   /api/v1/crypto/orders              # Create buy order
GET    /api/v1/crypto/orders              # List orders (with filters)
GET    /api/v1/crypto/orders/{id}         # Get order details
POST   /api/v1/crypto/orders/{id}/retry   # Retry failed order
POST   /api/v1/crypto/orders/{id}/cancel  # Cancel order
GET    /api/v1/crypto/orders/{id}/audit   # Get audit trail
GET    /api/v1/crypto/balances            # Get exchange balances
GET    /api/v1/crypto/deposit-address     # Get deposit address
```

### Callbacks (Webhooks)
```
POST   /api/v1/crypto/callbacks/binance
POST   /api/v1/crypto/callbacks/huobi
POST   /api/v1/crypto/callbacks/wechat
POST   /api/v1/crypto/callbacks/alipay
POST   /api/v1/crypto/callbacks/unionpay
```

### Fiat Transactions
```
POST   /api/v1/orders/transactions        # Create transaction
GET    /api/v1/orders/transactions        # List with filters
GET    /api/v1/orders/transactions/{id}
POST   /api/v1/orders/transactions/{id}/cancel
```

### Configuration
```
GET    /api/v1/config/deposit-address     # Get deposit address
GET    /api/v1/config/system-config       # Public system config
GET/PUT /api/v1/config/preferences        # User preferences
GET    /api/v1/config/health              # Health check
GET    /api/v1/config/status              # System status
```

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest tests/ -v --cov=app --cov-report=html

# Frontend tests
cd frontend
flutter test --coverage
genhtml coverage/lcov.info -o coverage/html
```

## 🚀 Deployment

### Staging
```bash
# Automatic on push to develop branch
# Via GitHub Actions
```

### Production
```bash
# Automatic on GitHub release publish
# Or manual:
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Production Checklist
- [ ] Strong `JWT_SECRET_KEY` (64+ chars)
- [ ] Strong `AES_KEY` (32 bytes)
- [ ] Real exchange API keys with IP restrictions
- [ ] Real payment provider credentials
- [ ] SSL certificates in `./ssl/`
- [ ] PostgreSQL with connection pooling (PgBouncer)
- [ ] Redis with persistence (AOF/RDB)
- [ ] Monitoring (Prometheus + Grafana)
- [ ] Log aggregation (ELK/Loki)
- [ ] Backup strategy for PostgreSQL
- [ ] Rate limiting tuned for production traffic

## 📁 Project Structure

```
YLPay/
├── backend/
│   ├── app/
│   │   ├── api/v1/           # API routes (auth, cards, wallets, crypto, orders, config)
│   │   ├── core/
│   │   │   ├── auth.py       # JWT authentication
│   │   │   ├── security.py   # Password hashing, rate limiting
│   │   │   ├── utils/crypto.py   # AES-256-GCM encryption
│   │   │   ├── exchanges.py  # Binance/Huobi clients
│   │   │   ├── order_state.py # State machine
│   │   │   ├── callbacks.py  # Webhook verification
│   │   │   ├── retry.py      # Retry + circuit breaker
│   │   │   ├── celery_app.py # Celery configuration
│   │   │   └── db.py         # Database session
│   │   ├── models.py         # SQLAlchemy models
│   │   ├── services/         # Business logic
│   │   └── main.py           # FastAPI app
│   ├── alembic/              # Migrations
│   ├── tests/                # Pytest tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── lib/
│   │   ├── config/           # App configuration
│   │   ├── core/             # Theme, router, auth, API
│   │   ├── features/         # Feature modules (auth, cards, wallets, crypto, orders, settings)
│   │   └── shared/           # Shared widgets
│   ├── assets/
│   ├── pubspec.yaml
│   └── Dockerfile
├── nginx/
│   ├── nginx.conf
│   ├── conf.d/
│   └── Dockerfile
├── db/
│   └── schema.sql            # Raw SQL schema
├── ghost-billing-lab/        # Billing engine experiment
├── docker-compose.yml
├── .github/workflows/        # CI/CD
├── .env.example
└── README.md
```

## 📄 License

MIT License - see LICENSE file for details.

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## 📞 Support

- Issues: GitHub Issues
- Discussions: GitHub Discussions
- Email: support@ylpay.example.com