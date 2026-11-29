import json
import os
import subprocess
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = os.getenv("SHOPSTREAM_BASE_URL", "http://localhost:8080")
ADMIN_EMAIL = os.getenv("SHOPSTREAM_ADMIN_EMAIL", "admin@shopstream.com")
ADMIN_PASSWORD = os.getenv("SHOPSTREAM_ADMIN_PASSWORD", "adminpassword123")

POLL_INTERVAL = 2
ORDER_TIMEOUT = 60
INVENTORY_TIMEOUT = 60
NOTIFICATION_TIMEOUT = 30

PAYMENT_CONTAINER = "shopstream-payment-worker-e2e"


def api(method, path, token=None, data=None, form=None, correlation_id=None):
    headers = {}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    if correlation_id:
        headers["X-Request-ID"] = correlation_id

    body = None

    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode()

    elif form is not None:
        from urllib.parse import urlencode

        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(form).encode()

    request = Request(
        f"{BASE_URL}{path}",
        data=body,
        headers=headers,
        method=method
    )

    try:
        with urlopen(request, timeout=15) as response:
            content = response.read()

            if not content:
                return None

            return json.loads(content)

    except HTTPError as error:
        detail = error.read().decode(errors="replace")
        raise RuntimeError(
            f"{method} {path} failed: HTTP {error.code}: {detail}"
        ) from error

    except URLError as error:
        raise RuntimeError(
            f"Could not connect to {BASE_URL}: {error}"
        ) from error


def login(email, password):
    response = api(
        "POST",
        "/api/auth/login",
        form={
            "username": email,
            "password": password
        }
    )

    return response["access_token"]


def create_product(admin_token, name):
    response = api(
        "POST",
        "/api/products/",
        token=admin_token,
        data={
            "name": name,
            "description": "Created by ShopStream E2E test",
            "price": 99.99,
            "stock": 5
        }
    )

    return response["id"]


def place_order(token, product_id, correlation_id):
    response = api(
        "POST",
        "/api/orders/",
        token=token,
        correlation_id=correlation_id,
        data={
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 1
                }
            ]
        }
    )

    return response["id"]


def wait_for_order(token, order_id, expected_status):
    deadline = time.monotonic() + ORDER_TIMEOUT
    last_status = None

    while time.monotonic() < deadline:
        order = api(
            "GET",
            f"/api/orders/{order_id}",
            token=token
        )

        status = order["status"]

        if status != last_status:
            print(f"   Order {order_id} status: {status}")
            last_status = status

        if status == expected_status:
            return order

        if status in ("CONFIRMED", "CANCELLED"):
            raise AssertionError(
                f"Order {order_id} reached {status}, "
                f"expected {expected_status}"
            )

        time.sleep(POLL_INTERVAL)

    raise TimeoutError(
        f"Order {order_id} did not reach {expected_status} "
        f"within {ORDER_TIMEOUT} seconds"
    )


def get_product(token, product_id):
    return api(
        "GET",
        f"/api/products/{product_id}",
        token=token
    )


def wait_for_inventory(
    token,
    product_id,
    expected_stock,
    expected_reserved
):
    deadline = time.monotonic() + INVENTORY_TIMEOUT
    last_state = None

    while time.monotonic() < deadline:
        product = get_product(token, product_id)

        stock = product["stock"]
        reserved = product["reserved"]
        current_state = (stock, reserved)

        if current_state != last_state:
            print(
                f"   Product {product_id}: "
                f"stock={stock}, reserved={reserved}"
            )
            last_state = current_state

        if (
            stock == expected_stock
            and reserved == expected_reserved
        ):
            return product

        time.sleep(POLL_INTERVAL)

    raise AssertionError(
        f"Product {product_id} inventory did not reach "
        f"stock={expected_stock}, reserved={expected_reserved}. "
        f"Last observed state: stock={last_state[0]}, "
        f"reserved={last_state[1]}"
    )


def wait_for_notification(token, order_id, expected_type):
    deadline = time.monotonic() + NOTIFICATION_TIMEOUT

    while time.monotonic() < deadline:
        notifications = api(
            "GET",
            "/api/notifications/",
            token=token
        )

        matching = [
            notification
            for notification in notifications
            if notification["order_id"] == order_id
            and notification["type"] == expected_type
        ]

        if matching:
            return matching[0]

        time.sleep(POLL_INTERVAL)

    raise TimeoutError(
        f"No {expected_type} notification found for order {order_id}"
    )


def docker(*args, check=True):
    return subprocess.run(
        ["docker", "compose", *args],
        check=check,
        text=True,
        capture_output=True
    )


def start_failure_worker():
    print("   Stopping normal payment worker...")
    docker("stop", "payment_worker")

    subprocess.run(
        ["docker", "rm", "-f", PAYMENT_CONTAINER],
        check=False,
        capture_output=True,
        text=True
    )

    print("   Starting temporary payment worker with failure rate 1.0...")

    result = subprocess.run(
        [
            "docker", "compose", "run",
            "-d",
            "--no-deps",
            "--name", PAYMENT_CONTAINER,
            "-e", "PAYMENT_FAIL_RATE=1.0",
            "payment_worker"
        ],
        check=True,
        text=True,
        capture_output=True
    )

    if not result.stdout.strip():
        raise RuntimeError("Temporary payment worker did not start")

    print("   Failure-mode payment worker started.")
    time.sleep(3)


def restore_payment_worker():
    print("\nRestoring normal payment worker...")

    subprocess.run(
        ["docker", "rm", "-f", PAYMENT_CONTAINER],
        check=False,
        capture_output=True,
        text=True
    )

    result = docker("start", "payment_worker", check=False)

    if result.returncode != 0:
        raise RuntimeError(
            "Could not restart the normal payment worker: "
            + result.stderr
        )

    print("   Normal payment worker is running again.")


def main():
    unique_id = uuid.uuid4().hex[:12]
    customer_email = f"shopstream-e2e-{unique_id}@example.com"
    customer_password = f"E2eTest-{uuid.uuid4().hex[:12]}"

    failure_worker_may_need_restore = False

    try:
        print("1. Registering a new customer...")

        customer = api(
            "POST",
            "/api/auth/register",
            data={
                "email": customer_email,
                "password": customer_password
            }
        )

        print(f"   Customer registered: {customer['email']}")

        print("\n2. Logging in as customer and admin...")

        customer_token = login(customer_email, customer_password)
        admin_token = login(ADMIN_EMAIL, ADMIN_PASSWORD)

        print("   Both logins successful.")

        print("\n3. Creating success and failure test products...")

        success_product_id = create_product(
            admin_token,
            f"E2E Success Product {unique_id}"
        )

        failure_product_id = create_product(
            admin_token,
            f"E2E Failure Product {unique_id}"
        )

        print(f"   Success product ID: {success_product_id}")
        print(f"   Failure product ID: {failure_product_id}")

        print("\n4. Testing successful payment flow...")

        success_correlation = f"shopstream-e2e-success-{unique_id}"

        success_order_id = place_order(
            customer_token,
            success_product_id,
            success_correlation
        )

        print(f"   Success order ID: {success_order_id}")

        wait_for_order(
            customer_token,
            success_order_id,
            "CONFIRMED"
        )

        wait_for_inventory(
            customer_token,
            success_product_id,
            expected_stock=4,
            expected_reserved=0
        )

        print("   Stock decreased from 5 to 4.")
        print("   Reserved stock returned to 0.")

        wait_for_notification(
            customer_token,
            success_order_id,
            "order_confirmed"
        )

        print("   Confirmation notification verified.")

        print("\n5. Enabling forced payment failure...")

        failure_worker_may_need_restore = True
        start_failure_worker()

        print("\n6. Testing failed payment and stock release...")

        failure_correlation = f"shopstream-e2e-failure-{unique_id}"

        failure_order_id = place_order(
            customer_token,
            failure_product_id,
            failure_correlation
        )

        print(f"   Failure order ID: {failure_order_id}")

        wait_for_order(
            customer_token,
            failure_order_id,
            "CANCELLED"
        )

        wait_for_inventory(
            customer_token,
            failure_product_id,
            expected_stock=5,
            expected_reserved=0
        )

        print("   Order cancelled after payment failure.")
        print("   Stock remains 5.")
        print("   Reserved stock returned to 0.")

        wait_for_notification(
            customer_token,
            failure_order_id,
            "order_cancelled"
        )

        print("   Cancellation notification verified.")

        print("\n7. All E2E assertions passed.")

    finally:
        if failure_worker_may_need_restore:
            restore_payment_worker()

    print("\nSUCCESS: ShopStream end-to-end flow completed!")
    print(f"Success order ID: {success_order_id}")
    print(f"Failure order ID: {failure_order_id}")


if __name__ == "__main__":
    main()
