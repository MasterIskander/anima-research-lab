export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={className}>
      <circle cx="16" cy="16" r="12" fill="none" stroke="currentColor" strokeWidth="1" />
      <circle cx="16" cy="16" r="3.5" fill="none" stroke="currentColor" strokeWidth="1" />
      <path
        d="M16 1.5v5.5M16 25v5.5M1.5 16h5.5M25 16h5.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1"
      />
    </svg>
  );
}
