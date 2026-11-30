"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { apiFetch, unavailableMessage } from "@/lib/api";

type Report = {
  gmv: string;
  net_revenue: string;
  aov: string;
  order_count: number;
  cancellation_rate: number;
  refund_rate: number;
  repeat_rate: number;
  low_stock_skus: number;
  picker_average_seconds: number;
  deliveries_on_time: number;
  deliveries_completed: number;
  coupon_redemptions: number;
  expiry_note: string;
  product_demand: { name: string; quantity: number }[];
};

export default function ReportsPage() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<Report>("/admin/reports")
      .then(setReport)
      .catch((err: unknown) => setError(unavailableMessage(err)));
  }, []);

  return (
    <div>
      <PageHeader title="Reports" subtitle="Totals are SQL aggregates across orders, payments, and stock." />
      <StatusBanner error={error} />
      {report ? (
        <div className="space-y-4">
          <p>GMV ₹{report.gmv} · Net ₹{report.net_revenue} · AOV ₹{report.aov}</p>
          <p>Orders {report.order_count} · Cancel {(report.cancellation_rate * 100).toFixed(1)}% · Refund {(report.refund_rate * 100).toFixed(1)}% · Repeat {(report.repeat_rate * 100).toFixed(1)}%</p>
          <p>Low stock {report.low_stock_skus} · Pick avg {report.picker_average_seconds.toFixed(0)}s · On time {report.deliveries_on_time}/{report.deliveries_completed} · Coupons {report.coupon_redemptions}</p>
          <p>{report.expiry_note}</p>
          <ul>
            {report.product_demand.map((row) => (
              <li key={row.name}>{row.name}: {row.quantity}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
