"""M2 smoke: login, browse products, cart, place order, idempotent replay."""

from __future__ import annotations

import uuid

import httpx

BASE = "http://127.0.0.1:8006/api/v1"


def main() -> None:
    with httpx.Client(base_url=BASE, timeout=30.0) as client:
        login = client.post(
            "/auth/demo-login",
            json={"email": "customer@demo.quickcart.local", "password": "demo-password"},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        products = client.get("/products", headers=headers, params={"page_size": 5})
        products.raise_for_status()
        pid = products.json()["items"][0]["id"]

        client.delete("/cart", headers=headers)
        client.put("/cart/items", headers=headers, json={"product_id": pid, "quantity": 2})

        addresses = client.get("/addresses", headers=headers)
        addresses.raise_for_status()
        address_id = addresses.json()[0]["id"]

        idem = str(uuid.uuid4())
        body = {"address_id": address_id, "payment_method": "simulated_online"}
        h = {**headers, "Idempotency-Key": idem}

        o1 = client.post("/orders", headers=h, json=body)
        o1.raise_for_status()
        o2 = client.post("/orders", headers=h, json=body)
        o2.raise_for_status()

        assert o1.json()["id"] == o2.json()["id"], "idempotency replay should return same order"
        print("smoke_ok", o1.json()["id"], o1.json()["total"])


if __name__ == "__main__":
    main()