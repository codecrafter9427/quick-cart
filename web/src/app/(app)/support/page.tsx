"use client";

import { useCallback, useEffect, useState } from "react";
import { LoadingBlock } from "@/components/LoadingBlock";
import { PageHeader } from "@/components/PageHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { apiFetch, unavailableMessage } from "@/lib/api";

type TicketRow = {
  id: string;
  subject: string;
  category: string;
  status: string;
  priority: string;
};

type TicketDetail = TicketRow & {
  messages: { id: string; body: string; is_internal: boolean }[];
};

type Summary = {
  open_tickets: number;
  resolved_tickets: number;
  median_resolve_seconds: number | null;
};

export default function SupportPage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [tickets, setTickets] = useState<TicketRow[]>([]);
  const [selected, setSelected] = useState<TicketDetail | null>(null);
  const [note, setNote] = useState("");
  const [internal, setInternal] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [stats, page] = await Promise.all([
        apiFetch<Summary>("/admin/tickets/summary"),
        apiFetch<{ items: TicketRow[] }>("/admin/tickets"),
      ]);
      setSummary(stats);
      setTickets(page.items);
    } catch (err) {
      setError(unavailableMessage(err, "Could not load tickets."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function openTicket(id: string) {
    setError(null);
    try {
      setSelected(await apiFetch<TicketDetail>(`/admin/tickets/${id}`));
    } catch (err) {
      setError(unavailableMessage(err, "Could not open the ticket."));
    }
  }

  async function sendNote() {
    if (!selected || !note.trim()) return;
    setError(null);
    try {
      const updated = await apiFetch<TicketDetail>(`/admin/tickets/${selected.id}/messages`, {
        method: "POST",
        body: JSON.stringify({ body: note, is_internal: internal }),
      });
      setSelected(updated);
      setNote("");
      setInfo(internal ? "Internal note saved." : "Reply sent.");
    } catch (err) {
      setError(unavailableMessage(err, "Could not save the note."));
    }
  }

  async function resolve() {
    if (!selected) return;
    setError(null);
    try {
      await apiFetch(`/admin/tickets/${selected.id}/status`, {
        method: "POST",
        body: JSON.stringify({ status: "resolved" }),
      });
      setInfo("Ticket resolved.");
      setSelected(null);
      await load();
    } catch (err) {
      setError(unavailableMessage(err, "Could not resolve the ticket."));
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Care"
        title="Support"
        description="Tickets stay on the order. Internal notes are hidden from the customer."
      />
      <StatusBanner error={error} info={info} />
      {summary ? (
        <p className="text-sm text-[var(--muted)]">
          Open {summary.open_tickets} · resolved {summary.resolved_tickets}
          {summary.median_resolve_seconds != null
            ? ` · median ${Math.round(summary.median_resolve_seconds)}s`
            : ""}
        </p>
      ) : null}
      {loading ? <LoadingBlock label="Loading tickets" /> : null}
      <div className="grid gap-4 md:grid-cols-2">
        <ul className="space-y-2">
          {tickets.map((ticket) => (
            <li key={ticket.id}>
              <button type="button" className="panel w-full p-3 text-left" onClick={() => void openTicket(ticket.id)}>
                <span className="font-medium">{ticket.subject}</span>
                <span className="mt-1 block text-xs text-[var(--muted)]">
                  {ticket.category} · {ticket.status}
                </span>
              </button>
            </li>
          ))}
          {!loading && tickets.length === 0 ? <li>No tickets yet.</li> : null}
        </ul>
        {selected ? (
          <section className="panel p-4">
            <h2 className="text-lg font-semibold">{selected.subject}</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {selected.messages.map((message) => (
                <li key={message.id}>
                  {message.is_internal ? "Internal: " : ""}
                  {message.body}
                </li>
              ))}
            </ul>
            <label className="mt-3 flex items-center gap-2 text-sm">
              <input type="checkbox" checked={internal} onChange={(e) => setInternal(e.target.checked)} />
              Internal note
            </label>
            <textarea className="input mt-2 w-full" value={note} onChange={(e) => setNote(e.target.value)} />
            <div className="mt-3 flex gap-2">
              <button type="button" className="btn-ops" onClick={() => void sendNote()}>
                Save note
              </button>
              <button type="button" className="btn-ops" onClick={() => void resolve()}>
                Resolve
              </button>
            </div>
          </section>
        ) : null}
      </div>
    </div>
  );
}
