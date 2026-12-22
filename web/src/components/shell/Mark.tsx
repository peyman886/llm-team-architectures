/** The product's mark: three agents that work on the two sides of an order book. */
export function Mark() {
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
      <rect x="1" y="3" width="15" height="5" rx="1.5" fill="var(--arch-a)" />
      <rect x="1" y="10.5" width="24" height="5" rx="1.5" fill="var(--arch-b)" />
      <rect x="8" y="18" width="17" height="5" rx="1.5" fill="var(--arch-c)" />
    </svg>
  );
}
