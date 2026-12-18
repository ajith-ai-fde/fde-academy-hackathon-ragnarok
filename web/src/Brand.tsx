export function Shield({size = 28}: {size?: number}) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <path d="M16 2l11 4v9c0 7-4.7 12.6-11 15C9.7 27.6 5 22 5 15V6z" fill="#ffffff" />
      <path d="M11 16l3.5 3.5L21.5 12" stroke="#0b6b47" strokeWidth="2.8" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function fmtDate(iso: string) {
  if (!iso) return '';
  const d = new Date(iso + 'T00:00:00');
  return d.toLocaleDateString('en-IN', {day: 'numeric', month: 'short', year: 'numeric'});
}
