import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from unittest.mock import patch

from app.database import Base, get_db
from app.main import app
from app.models import OutboxEvent, Product
from app.security import get_current_user
from app.schemas import ProductCreate
from app.services import product_service


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: {
        "sub": "ci-admin",
        "role": "admin",
        "type": "access",
    }

    with patch("app.routers.products.get_cached_product", return_value=None), \
         patch("app.routers.products.set_cached_product"), \
         patch("app.routers.products.invalidate_product"):
        with TestClient(app) as test_client:
            yield test_client

    app.dependency_overrides.clear()


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "X-Request-ID" in response.headers


def test_create_product_and_outbox_event(client, db_session):
    response = client.post(
        "/products/",
        json={
            "name": "CI Test Product",
            "description": "Product created during CI",
            "price": "99.99",
            "stock": 10,
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "CI Test Product"
    assert data["stock"] == 10
    assert data["reserved"] == 0

    event = db_session.query(OutboxEvent).filter_by(
        topic="product.created"
    ).one()
    assert event.key == str(data["id"])
    assert event.payload["event_type"] == "product.created"


def test_list_and_search_products(client, db_session):
    db_session.add_all([
        Product(name="Laptop", description="Portable computer", price=999, stock=5),
        Product(name="Mouse", description="Wireless accessory", price=25, stock=20),
    ])
    db_session.commit()

    response = client.get("/products/?q=computer")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["name"] == "Laptop"


def test_get_missing_product(client):
    response = client.get("/products/99999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"


def test_update_product_and_invalidate_cache(client, db_session):
    product = Product(name="Old Name", price=50, stock=5)
    db_session.add(product)
    db_session.commit()
    product_id = product.id

    response = client.put(
        f"/products/{product_id}",
        json={"name": "Updated Name", "price": "75.00"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Name"
    assert response.json()["price"] == "75.00"

    event = db_session.query(OutboxEvent).filter_by(
        topic="product.updated"
    ).one()
    assert event.key == str(product_id)


def test_delete_product_and_create_outbox_event(client, db_session):
    product = Product(name="Delete Me", price=10, stock=2)
    db_session.add(product)
    db_session.commit()
    product_id = product.id

    response = client.delete(f"/products/{product_id}")

    assert response.status_code == 204
    assert db_session.get(Product, product_id) is None

    event = db_session.query(OutboxEvent).filter_by(
        topic="product.deleted"
    ).one()
    assert event.key == str(product_id)


def test_product_schema_rejects_invalid_price():
    with pytest.raises(ValueError):
        ProductCreate(name="Invalid", price=0, stock=1)
