"""M3 smoke: admin assign, partner deliver, customer tracking."""

from __future__ import annotations

import httpx

BASE = "http://127.0.0.1:8006/api/v1"


def _login(client: httpx.Client, email: str) -> dict[str, str]:
    res = client.post("/auth/demo-login", json={"email": email, "password": "demo-password"})
    res.raise_for_status()
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def main() -> None:
    with httpx.Client(base_url=BASE, timeout=30.0) as client:
        admin_h = _login(client, "admin@demo.quickcart.local")
        partner_h = _login(client, "rider@demo.quickcart.local")
        customer_h = _login(client, "customer@demo.quickcart.local")

        partners = client.get("/admin/delivery-partners", headers=admin_h)
        partners.raise_for_status()
        partner_id = partners.json()["items"][0]["id"]

        orders = client.get("/orders", headers=customer_h, params={"status": "packed"})
        orders.raise_for_status()
        items = orders.json()["items"]
        if not items:
            confirmed = client.get("/orders", headers=customer_h, params={"status": "confirmed"})
            confirmed.raise_for_status()
            oid = confirmed.json()["items"][0]["id"]
            client.post(f"/admin/orders/{oid}/status", headers=admin_h, json={"status": "picking"}).raise_for_status()
            client.post(f"/admin/orders/{oid}/status", headers=admin_h, json={"status": "packed"}).raise_for_status()
            oid = oid
        else:
            oid = items[0]["id"]

        assign = client.post(
            f"/admin/orders/{oid}/assign",
            headers=admin_h,
            json={"partner_id": partner_id},
        )
        assign.raise_for_status()
        aid = assign.json()["assignment_id"]

        client.post(f"/delivery/assignments/{aid}/accept", headers=partner_h).raise_for_status()
        client.post(
            f"/delivery/assignments/{aid}/status",
            headers=partner_h,
            json={"status": "picked_up"},
        ).raise_for_status()
        client.post(
            f"/delivery/assignments/{aid}/status",
            headers=partner_h,
            json={"status": "out_for_delivery"},
        ).raise_for_status()
        deliver = client.post(
            f"/delivery/assignments/{aid}/status",
            headers=partner_h,
            json={"status": "delivered"},
        )
        deliver.raise_for_status()

        tracking = client.get(f"/orders/{oid}/tracking", headers=customer_h)
        tracking.raise_for_status()
        print("M3 smoke OK:", oid, "events=", len(tracking.json()["events"]))


if __name__ == "__main__":
    main()