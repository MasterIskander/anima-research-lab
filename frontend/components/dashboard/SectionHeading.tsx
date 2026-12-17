export function SectionHeading({ id, title }: { id?: string; title: string }) {
  return (
    <h2
      id={id}
      className="mb-3 font-mono text-[11px] uppercase tracking-[0.16em] text-quiet"
    >
      {title}
    </h2>
  );
}
