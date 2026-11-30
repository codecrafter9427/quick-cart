export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="space-y-3" role="status" aria-live="polite">
      <div className="skeleton h-3 w-40" />
      <div className="skeleton h-24 w-full" />
      <p className="text-sm text-[var(--muted)]">{label}</p>
    </div>
  );
}