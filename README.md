# ShopStream

**An Event-Driven E-Commerce Platform Built with Python Microservices**

ShopStream is a containerized, event-driven e-commerce backend built using Python, FastAPI, PostgreSQL, Apache Kafka, Redis, and Docker.

The platform follows a microservices architecture in which independent services handle authentication, products, orders, payments, notifications, and AI-powered product assistance.

Services communicate through REST APIs and asynchronous Kafka events. The platform also implements Saga-based order processing, transactional outbox patterns, background workers, and an NGINX API Gateway.

---

## Architecture

```text
                         CLIENT
                            |
                            v
                    NGINX API GATEWAY
                       Port: 8080
                            |
          +-----------------+-----------------+
          |        |        |        |        |
          v        v        v        v        v
        AUTH    PRODUCTS   ORDERS  PAYMENTS  NOTIFICATIONS
       :8001     :8002     :8003    :8004       :8005
          |        |        |        |            |
          +--------+--------+--------+------------+
                            |
                            v
                     AI ASSISTANT
                        :8006
                            |
             +--------------+--------------+
             |              |              |
             v              v              v
         PostgreSQL       Kafka           Redis
         + pgvector     Event Broker      Cache
             |
             v
       Separate Service Databases

                 KAFKA EVENT FLOW
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
     Product Worker  Payment Worker  Order Worker
          |              |              |
          +--------------+--------------+
                         |
                  Notification Worker
                         |
                    AI Worker

               TRANSACTIONAL OUTBOX
                         |
          +--------------+--------------+
          |                             |
          v                             v
      Outbox Relay              Product Outbox Relay
```

### Architecture overview

- **Microservices:** Independent FastAPI services for different business responsibilities.
- **API Gateway:** NGINX provides a single entry point for client requests.
- **Event-driven communication:** Kafka handles asynchronous communication between services.
- **Database isolation:** Services use separate PostgreSQL databases.
- **Background processing:** Dedicated workers consume Kafka events.
- **Caching:** Redis supports caching-related operations.
- **AI integration:** LangGraph, LangChain, Groq, and pgvector support the AI product assistant.
- **Transactional reliability:** Outbox relays publish events recorded by business services.

---

## Services

### API Services

| Service | Port | Responsibility |
|---|---:|---|
| Auth | 8001 | User registration, login, authentication |
| Products | 8002 | Product creation and management |
| Orders | 8003 | Order creation, retrieval, cancellation |
| Payments | 8004 | Payment processing and status |
| Notifications | 8005 | User notifications |
| AI Assistant | 8006 | AI-powered product assistance |
| NGINX Gateway | 8080 | API routing and request handling |

### Background Services

| Worker | Responsibility |
|---|---|
| Product Worker | Inventory reservation and product-related event processing |
| Payment Worker | Asynchronous payment processing |
| Order Worker | Order status updates and event handling |
| Notification Worker | Notification event processing |
| AI Worker | AI-related product event processing |
| Outbox Relay | Publishes events from the order outbox |
| Product Outbox Relay | Publishes events from the product outbox |

### Infrastructure

| Component | Purpose |
|---|---|
| PostgreSQL | Persistent relational data storage |
| pgvector | Vector storage and similarity search |
| Apache Kafka | Event streaming and asynchronous messaging |
| Redis | Caching |
| Docker Compose | Container orchestration |
| NGINX | API Gateway |

---

## Technology Stack

### Backend
- Python
- FastAPI
- SQLAlchemy
- Alembic
- Pydantic

### Databases and Messaging
- PostgreSQL
- pgvector
- Apache Kafka
- Redis

### AI and Retrieval
- LangChain
- LangGraph
- Groq
- Sentence Transformers
- all-MiniLM-L6-v2

### Infrastructure and DevOps
- Docker
- Docker Compose
- NGINX
- Git and GitHub
- GitHub Actions

### Testing
- Pytest

---

## Key Features

### 1. Microservices Architecture

The application is divided into independent services, each responsible for a specific business domain.

This separation improves maintainability and allows services to be developed and deployed independently.

### 2. Event-Driven Communication with Kafka

Kafka is used for asynchronous communication between services.

Instead of requiring every service to communicate synchronously, business events are published to Kafka and consumed by the relevant background workers.

The event envelope includes:

- `event_id`
- `event_type`
- `occurred_at`
- `correlation_id`
- `order_id`
- `version`
- `data`

This provides a consistent structure for event communication and correlation.

### 3. Saga-Based Order Workflow

ShopStream implements an event-driven order processing workflow.

The main successful flow is:

```text
       Order Created
             |
             v
      Inventory Reservation
             |
             v
       Inventory Reserved
             |
             v
       Payment Processing
             |
        +----+----+
        |         |
        v         v
     Success    Failure
        |         |
        v         v
   Order       Inventory
  Confirmed     Released
                  |
                  v
             Order Cancelled
```

The workflow coordinates inventory reservation, payment processing, and order status updates through Kafka events.

Relevant events include:

- `order.created`
- `inventory.reserved`
- `inventory.rejected`
- `payment.completed`
- `payment.failed`
- `inventory.released`
- `order.confirmed`
- `order.cancelled`

### 4. Transactional Outbox Pattern

The transactional outbox pattern is implemented for order and product event publishing.

Instead of relying on a direct database write followed by an independent Kafka publish, the application records events in an outbox as part of the database transaction.

Dedicated relay services poll the outbox and publish pending events to Kafka.

This helps address the database-and-message-broker dual-write problem.

### 5. Redis Caching

Redis is integrated into the Products and Orders services for caching-related operations.

It helps reduce repeated database access for supported operations.

### 6. AI-Powered Product Assistant

The AI Assistant combines:

- LangGraph for agent workflow orchestration
- LangChain for LLM and retrieval integrations
- Groq for language model inference
- Sentence Transformers for text embeddings
- PostgreSQL with pgvector for vector storage and retrieval

The embedding model is:

`all-MiniLM-L6-v2`

The configured embedding dimension is `384`.

The assistant exposes a chat endpoint through the API Gateway.

### 7. NGINX API Gateway

NGINX acts as the public entry point for the backend services.

Gateway capabilities include:

- Reverse proxy routing
- Request ID propagation
- API rate limiting
- Separate login rate limiting
- JSON response handling for gateway errors
- Gzip compression for supported responses
- Docker service-name resolution

---

## API Reference

All endpoints below are exposed through the NGINX Gateway.

**Base URL:**

```text
http://localhost:8080
```

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Register a user |
| POST | `/api/auth/login` | Authenticate a user |
| GET | `/api/auth/me` | Retrieve authenticated user details |

### Products

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/products/` | List products |
| GET | `/api/products/{product_id}` | Retrieve a product |
| POST | `/api/products/` | Create a product |
| PUT | `/api/products/{product_id}` | Update a product |
| DELETE | `/api/products/{product_id}` | Delete a product |

### Orders

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/orders/` | Create an order |
| GET | `/api/orders/` | List orders |
| GET | `/api/orders/{order_id}` | Retrieve an order |
| POST | `/api/orders/{order_id}/cancel` | Cancel an order |

### Payments

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/payments/` | Initiate payment processing |
| GET | `/api/payments/{order_id}` | Retrieve payment information |

### Notifications

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/notifications/` | Retrieve notifications |

### AI Assistant

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/assistant/chat` | Chat with the AI product assistant |

### Health Checks

Each API service exposes a health endpoint through the gateway.

| Service | Health Endpoint |
|---|---|
| Auth | `/api/auth/health` |
| Products | `/api/products/health` |
| Orders | `/api/orders/health` |
| Payments | `/api/payments/health` |
| Notifications | `/api/notifications/health` |
| AI Assistant | `/api/assistant/health` |

---

## Project Structure

```text
ShopStream/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── db/
│   └── init.sql
│
├── docs/
│   └── decisions.md
│
├── gateway/
│   └── nginx.conf
│
├── scripts/
│   └── create_topics.sh
│
├── services/
│   ├── auth/
│   │   ├── app/
│   │   ├── tests/
│   │   ├── Dockerfile
│   │   └── .dockerignore
│   │
│   ├── products/
│   │   ├── app/
│   │   ├── tests/
│   │   ├── Dockerfile
│   │   └── .dockerignore
│   │
│   ├── orders/
│   │   ├── app/
│   │   ├── tests/
│   │   ├── Dockerfile
│   │   └── .dockerignore
│   │
│   ├── payments/
│   │   ├── app/
│   │   ├── Dockerfile
│   │   └── .dockerignore
│   │
│   ├── notifications/
│   │   ├── app/
│   │   ├── Dockerfile
│   │   └── .dockerignore
│   │
│   └── ai_assistant/
│       ├── app/
│       ├── Dockerfile
│       └── .dockerignore
│
├── tests/
│
├── .dockerignore
├── .env.example
├── .gitignore
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## Getting Started

### Prerequisites

Install the following tools:

- Git
- Docker Engine
- Docker Compose
- Groq API key for AI Assistant functionality

Ensure Docker Engine is running before starting the application.

### 1. Clone the repository

```bash
git clone https://github.com/vineelkoushik/ShopStream.git

cd ShopStream
```

### 2. Configure root environment variables

Create the root environment file:

```bash
cp .env.example .env
```

Update the values in `.env`:

```dotenv
POSTGRES_USER=app
POSTGRES_PASSWORD=your_secure_password
JWT_SECRET=your_long_random_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

Use secure values for your environment.

Do not commit `.env` or other files containing secrets.

### 3. Configure the AI Assistant

Create:

```text
services/ai_assistant/.env
```

Add your Groq API key:

```dotenv
GROQ_API_KEY=your_groq_api_key
```

The AI Assistant uses the configured embedding model and database settings from its application configuration.

### 4. Configure payment simulation (optional)

Create:

```text
services/payments/.env
```

Optional settings:

```dotenv
PAYMENT_MAX_AMOUNT=10000.0
PAYMENT_FAIL_RATE=0.0
```

- `PAYMENT_MAX_AMOUNT` controls the maximum simulated payment amount.
- `PAYMENT_FAIL_RATE` controls the simulated payment failure rate.

Keep the failure rate at `0.0` for normal operation.

### 5. Build and start the application

From the project root:

```bash
docker compose up -d --build
```

This builds the application images and starts the configured services.

### 6. Verify running containers

```bash
docker compose ps
```

Follow all service logs:

```bash
docker compose logs -f
```

Follow logs for an individual service:

```bash
docker compose logs -f auth
```

### 7. Verify API health

Run:

```bash
for endpoint in auth products orders payments notifications assistant
do
    echo "Checking $endpoint"

    curl -sS -i \
      "http://localhost:8080/api/$endpoint/health"
done
```

A successful health check should return HTTP 200.

---

## Kafka Topics

ShopStream uses Kafka topics for communication between services.

The topic creation script is available at:

```text
scripts/create_topics.sh
```

The script creates the following topics:

| Topic | Purpose |
|---|---|
| `order.created` | New order events |
| `order.confirmed` | Confirmed order events |
| `order.cancelled` | Cancelled order events |
| `inventory.reserved` | Successful inventory reservation |
| `inventory.rejected` | Failed inventory reservation |
| `inventory.released` | Released inventory |
| `payment.completed` | Successful payment |
| `payment.failed` | Failed payment |
| `payment.refunded` | Payment refund events |
| `product.created` | Product creation events |
| `product.updated` | Product update events |
| `product.deleted` | Product deletion events |

Create the topics after Kafka is running:

```bash
bash scripts/create_topics.sh
```

The script currently references the default Compose Kafka container name:

```text
shopstream-kafka-1
```

If you change the Compose project name, update the container reference in the script accordingly.

---

## Database

ShopStream uses PostgreSQL with separate databases for service-level data isolation.

The initialization script is:

```text
db/init.sql
```

It creates:

- `auth_db`
- `product_db`
- `order_db`
- `payment_db`
- `notification_db`
- `ai_db`

The AI database enables the pgvector extension:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

The extension supports vector storage and similarity search for the AI Assistant.

---

## Testing

The project uses Pytest for automated testing.

Run the available tests using:

```bash
pytest
```

Run a particular service's tests:

```bash
pytest services/auth/tests/
```

```bash
pytest services/orders/tests/
```

```bash
pytest services/products/tests/
```

Python syntax compilation can be checked with:

```bash
python -m compileall services tests scripts
```

---

## Continuous Integration

ShopStream uses GitHub Actions for continuous integration.

Workflow location:

```text
.github/workflows/ci.yml
```

The workflow includes:

- Python syntax compilation
- Authentication service tests
- Orders service tests
- Products service tests

It is configured to run on pushes and pull requests targeting the `main` branch, as well as manual workflow dispatch.

---

## Useful Docker Commands

### Start all services

```bash
docker compose up -d
```

### Rebuild and start all services

```bash
docker compose up -d --build
```

### Stop all services

```bash
docker compose down
```

### View running containers

```bash
docker compose ps
```

### View logs

```bash
docker compose logs -f
```

### View logs for one service

```bash
docker compose logs -f products
```

### Restart a service

```bash
docker compose restart auth
```

### Rebuild one service

```bash
docker compose up -d --build auth
```

### Stop containers and remove volumes

```bash
docker compose down -v
```

**Warning:** The last command removes Compose-managed volumes, including persistent database data. Use it only when you intentionally want to reset the environment.

---

## Design Considerations

Some of the important engineering concepts implemented in ShopStream include:

- Domain-oriented microservices
- Asynchronous event-driven communication
- Kafka producers and consumers
- Saga-based distributed workflows
- Transactional Outbox pattern
- Separate service databases
- Background worker processes
- Redis caching
- Vector search using pgvector
- AI agent orchestration with LangGraph
- API Gateway and reverse proxy routing
- Docker-based service isolation
- Environment-based configuration
- Automated testing and CI

These design choices provide a foundation for building and extending a distributed e-commerce application.

---

## Current Project Status

The project includes:

- Six FastAPI API services
- Five background workers
- Two transactional outbox relay services
- PostgreSQL with pgvector
- Apache Kafka
- Redis
- NGINX API Gateway
- Dockerfiles and Docker Compose configuration
- GitHub Actions CI workflow
- Automated tests for selected services
- AI-powered product assistant

The Dockerized application has been brought up and its API health endpoints have been verified through the gateway in the development environment.

---

## License

No license has currently been specified for this repository.

