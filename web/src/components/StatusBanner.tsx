type Props = {
  error?: string | null;
  success?: string | null;
  info?: string | null;
};

export function StatusBanner({ error, success, info }: Props) {
  if (!error && !success && !info) return null;
  return (
    <div className="space-y-2">
      {error ? (
        <p
          role="alert"
          className="rounded-[var(--radius-sm)] border border-[var(--danger)]/25 bg-[var(--danger-soft)] px-3 py-2 text-sm text-[var(--danger)]"
        >
          {error}
        </p>
      ) : null}
      {success ? (
        <p
          role="status"
          className="rounded-[var(--radius-sm)] border border-[var(--ok)]/25 bg-[var(--ok-soft)] px-3 py-2 text-sm text-[var(--ok)]"
        >
          {success}
        </p>
      ) : null}
      {info ? (
        <p className="rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm text-[var(--muted)]">
          {info}
        </p>
      ) : null}
    </div>
  );
}