type Props = {
  title: string;
  description?: string;
};

export function EmptyState({ title, description }: Props) {
  return (
    <div className="panel border-dashed px-4 py-10 text-center">
      <p className="text-sm font-semibold text-[var(--ink)]">{title}</p>
      {description ? (
        <p className="mx-auto mt-2 max-w-md text-sm text-[var(--muted)]">{description}</p>
      ) : null}
    </div>
  );
}