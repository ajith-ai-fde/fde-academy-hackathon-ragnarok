import type {Display} from '../../api';

// Accessible inline SVG line chart of daily counts, with the same numbers in a table and a reconciled total.
export function Trend({t}: {t: NonNullable<Display['trend']>}) {
  const W = 540, H = 180, P = 32;
  const max = Math.max(1, ...t.series.map(s => s.n));
  const x = (i: number) => P + (i * (W - 2 * P)) / Math.max(1, t.series.length - 1);
  const y = (n: number) => H - P - (n * (H - 2 * P)) / max;
  const label = (d: string) => new Date(d + 'T00:00:00').toLocaleDateString('en-IN', {day: 'numeric', month: 'short'});
  const path = t.series.map((s, i) => `${i ? 'L' : 'M'}${x(i)},${y(s.n)}`).join(' ');
  return (
    <figure style={{margin: '8px 0'}}>
      <svg className="ls-chart" viewBox={`0 0 ${W} ${H}`} role="img"
           aria-label={`${t.unit} in ${t.city}: ${t.series.map(s => `${label(s.day)} ${s.n}`).join(', ')}. Total ${t.total}.`}>
        <line x1={P} y1={H - P} x2={W - P} y2={H - P} stroke="#cfe3d8" />
        <path d={path} fill="none" stroke="#0b6b47" strokeWidth={2.5} />
        {t.series.map((s, i) => (
          <g key={s.day}>
            <circle cx={x(i)} cy={y(s.n)} r={4} fill="#0b6b47" />
            <text x={x(i)} y={y(s.n) - 8} textAnchor="middle">{s.n}</text>
            <text x={x(i)} y={H - P + 16} textAnchor="middle">{label(s.day)}</text>
          </g>
        ))}
      </svg>
      <figcaption style={{fontSize: 12, color: '#4b6358'}}>{t.city}: {t.unit} by intimation date (IST). Last day is the as-of date.</figcaption>
      <table className="ls-table" aria-label="Daily counts">
        <thead><tr><th scope="col">Day</th><th scope="col" className="num">Claims</th></tr></thead>
        <tbody>{t.series.map(s => <tr key={s.day}><td>{label(s.day)}</td><td className="num">{s.n}</td></tr>)}</tbody>
        <tfoot><tr><td>Total</td><td className="num">{t.total}</td></tr></tfoot>
      </table>
    </figure>
  );
}
