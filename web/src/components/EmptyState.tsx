type Props = {
  title: string;
  description?: string;
};

export function EmptyState({ title, description }: Props) {
  return (
    <div className="empty-state" role="status">
      <span className="empty-state-icon" aria-hidden>
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M20 7.5v9a2 2 0 01-2 2H6a2 2 0 01-2-2v-9m16 0l-2.6-4.3a2 2 0 00-1.7-.95H8.3a2 2 0 00-1.7.95L4 7.5m16 0H4"
          />
        </svg>
      </span>
      <p className="text-sm font-semibold text-[var(--ink)]">{title}</p>
      {description ? (
        <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-[var(--muted)]">
          {description}
        </p>
      ) : null}
    </div>
  );
}