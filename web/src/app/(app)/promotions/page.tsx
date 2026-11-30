"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { apiFetch, unavailableMessage } from "@/lib/api";

type CouponRow = { id: string; code: string; is_active: boolean };

export default function PromotionsPage() {
  const [coupons, setCoupons] = useState<CouponRow[]>([]);
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const load = useCallback(async () => {
    const res = await apiFetch<{ items: CouponRow[] }>("/admin/promotions/coupons");
    setCoupons(res.items);
  }, []);

  useEffect(() => {
    load().catch((err: unknown) => setError(unavailableMessage(err)));
  }, [load]);

  async function createCoupon(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const now = new Date();
    const ends = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000);
    try {
      await apiFetch("/admin/promotions/coupons", {
        method: "POST",
        body: JSON.stringify({
          code,
          description: code,
          discount_type: "fixed",
          discount_value: "20.00",
          min_order_amount: "99.00",
          starts_at: now.toISOString(),
          ends_at: ends.toISOString(),
        }),
      });
      setCode("");
      setInfo("Coupon saved.");
      await load();
    } catch (err) {
      setError(unavailableMessage(err));
    }
  }

  return (
    <div>
      <PageHeader title="Promotions" subtitle="Coupons are stored on the server and applied at checkout." />
      <StatusBanner error={error} info={info} />
      <form onSubmit={createCoupon} className="mb-6 flex gap-2">
        <input className="rounded border px-3 py-2" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Coupon code" required />
        <button className="rounded bg-emerald-700 px-4 py-2 text-white" type="submit">Add coupon</button>
      </form>
      <ul className="space-y-2">
        {coupons.map((row) => (
          <li key={row.id} className="rounded border px-3 py-2">{row.code}</li>
        ))}
      </ul>
    </div>
  );
}
