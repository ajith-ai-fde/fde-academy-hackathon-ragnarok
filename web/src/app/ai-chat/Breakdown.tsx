import type {Display} from '../../api';
import {inr} from '../../api';

// Line items as the assessment computed them: deductions shown once, excluded items in their own group.
export function Breakdown({b}: {b: NonNullable<Display['breakdown']>}) {
  return (
    <table className="ls-table" aria-label="Calculation">
      <caption style={{textAlign: 'left', fontSize: 13, color: '#4b6358'}}>Wording {b.version} · {b.basis.replace(/_/g, ' ')}</caption>
      <thead><tr><th scope="col">Item</th><th scope="col" className="num">Amount</th></tr></thead>
      <tbody>
        {b.lines.map((l, i) => (
          <tr key={i}><td>{l.label}{l.note ? <div style={{fontSize: 12, color: '#5c7268'}}>{l.note}</div> : null}</td>
            <td className="num">{l.amount < 0 ? `−${inr(-l.amount)}` : inr(l.amount)}</td></tr>
        ))}
        {b.excluded.length > 0 && <tr><th colSpan={2} scope="rowgroup" style={{fontSize: 12, color: '#5c7268'}}>Not covered (already left out of the total)</th></tr>}
        {b.excluded.map((l, i) => (
          <tr key={'x' + i} className="excluded"><td>{l.label}{l.note ? ` · ${l.note}` : ''}</td><td className="num">{inr(l.amount)}</td></tr>
        ))}
      </tbody>
      <tfoot><tr><td>Payable</td><td className="num">{inr(b.payable)}</td></tr></tfoot>
    </table>
  );
}
