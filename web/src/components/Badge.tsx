type Tone = "ok" | "warn" | "danger" | "info" | "neutral";

const TONE_CLASS: Record<Tone, string> = {
  ok: "badge-ok",
  warn: "badge-warn",
  danger: "badge-danger",
  info: "badge-info",
  neutral: "badge-neutral",
};

export function Badge({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: Tone;
}) {
  return <span className={TONE_CLASS[tone]}>{children}</span>;
}

export function orderStatusTone(status: string): Tone {
  const s = status.toLowerCase();
  if (s === "delivered" || s === "completed") return "ok";
  if (s === "cancelled" || s === "refunded") return "danger";
  if (s === "pending" || s === "placed" || s === "confirmed") return "warn";
  if (
    s === "out_for_delivery" ||
    s === "preparing" ||
    s === "picking" ||
    s === "packed" ||
    s === "assigned" ||
    s === "picked_up"
  ) {
    return "info";
  }
  return "neutral";
}