import {useEffect, useRef} from 'react';
import {XMarkIcon} from '@heroicons/react/24/outline';
import type {Evidence} from '../../api';

export function EvidencePanel({items, active, onClose}: {items: Evidence[]; active: number; onClose: () => void}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const panel = ref.current!;
    panel.showModal();
    panel.querySelector('[aria-current="true"]')?.scrollIntoView({block: 'nearest'});
    return () => panel.close();
  }, [active]);

  return (
    <dialog className="ls-evidence" ref={ref} aria-label="Sources" onCancel={onClose}
      onClick={e => {if (e.target === ref.current) onClose();}}>
      <div className="source-header">
        <h2>Sources</h2>
        <button className="icon" aria-label="Close sources" onClick={onClose}><XMarkIcon /></button>
      </div>
      {items.map((e, i) => (
        <section key={e.source + i} className="ls-ev-item" aria-current={i === active}>
          <h3>{i + 1}. {e.label || (e.file ? 'Document' : 'Claim records')}</h3>
          {e.locator && <strong>{e.locator}</strong>}
          {e.note && <p>{e.note}</p>}
          {e.excerpt && <blockquote>{e.excerpt}</blockquote>}
          {e.file && <small>{e.file}</small>}
        </section>
      ))}
    </dialog>
  );
}
