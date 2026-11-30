"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/Badge";
import { EmptyState } from "@/components/EmptyState";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import {
  apiFetchList,
  DeliveryPartner,
  isEndpointUnavailable,
  unavailableMessage,
} from "@/lib/api";

function partnerDisplayName(p: DeliveryPartner): string {
  return p.display_name ?? p.name ?? p.email ?? p.id.slice(0, 8);
}

export default function PartnersPage() {
  const [items, setItems] = useState<DeliveryPartner[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const page = await apiFetchList<DeliveryPartner>("/admin/delivery-partners");
      setItems(page.items);
    } catch (e) {
      if (isEndpointUnavailable(e)) {
        setInfo("GET /admin/delivery-partners is not available yet.");
        setItems([]);
      } else {
        setError(unavailableMessage(e, "Failed to load delivery partners."));
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Fleet"
        title="Delivery partners"
        description="Rider roster and live availability for assignment."
      />
      <StatusBanner error={error} info={info} />

      {loading ? (
        <LoadingBlock />
      ) : items.length === 0 ? (
        <EmptyState
          title="No partners"
          description={info ?? "No delivery partners returned."}
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Partner</th>
                <th>Vehicle</th>
                <th>Availability</th>
                <th className="text-right">Rating</th>
                <th className="text-right">Open</th>
                <th className="text-right">Deliveries</th>
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id}>
                  <td className="font-medium">{partnerDisplayName(p)}</td>
                  <td className="text-[var(--muted)] capitalize">
                    {p.vehicle_type ?? "—"}
                  </td>
                  <td>
                    {p.is_available === false ? (
                      <Badge tone="neutral">Offline</Badge>
                    ) : (
                      <Badge tone="ok">Available</Badge>
                    )}
                  </td>
                  <td className="mono text-right">
                    {p.rating != null ? Number(p.rating).toFixed(1) : "—"}
                  </td>
                  <td className="mono text-right">{p.active_assignments ?? 0}</td>
                  <td className="mono text-right">{p.total_deliveries ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}