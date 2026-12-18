import {useEffect, useRef} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Heading, Text} from '@astryxdesign/core/Text';
import type {Evidence} from '../../api';

// Side panel (bottom sheet on phones): original filename, locator, applicability note and a sanitized excerpt.
// Escape closes it and focus returns to the chip that opened it.
export function EvidencePanel({items, active, onClose}: {items: Evidence[]; active: number; onClose: () => void}) {
  const ref = useRef<HTMLElement>(null);
  const opener = useRef<Element | null>(null);
  useEffect(() => {
    opener.current = document.activeElement;
    ref.current?.focus();
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', esc);
    return () => {
      window.removeEventListener('keydown', esc);
      (opener.current as HTMLElement | null)?.focus?.();
    };
  }, [onClose]);
  useEffect(() => {
    document.getElementById(`ls-ev-${active}`)?.scrollIntoView({block: 'nearest'});
  }, [active]);

  return (
    <aside className="ls-evidence" ref={ref} tabIndex={-1} aria-label="Evidence" role="complementary">
      <div style={{display: 'flex', alignItems: 'center', padding: '12px 16px', borderBottom: '1px solid #e3eee8', position: 'sticky', top: 0, background: '#fff'}}>
        <Heading level={2} style={{fontSize: 16, flex: 1}}>Evidence</Heading>
        <Button label="Close evidence" variant="ghost" size="sm" onClick={onClose}>Close</Button>
      </div>
      {items.map((e, i) => (
        <section key={e.source + i} id={`ls-ev-${i}`} className={`ls-ev-item${i === active ? ' active' : ''}`} aria-current={i === active}>
          <Text type="supporting" color="secondary">[{i + 1}] {e.label || (e.file ? 'Document' : 'Record')}</Text>
          <div style={{fontWeight: 600, wordBreak: 'break-word'}}>{e.file || 'Claims database'}</div>
          {e.locator && <Text type="supporting">{e.locator}</Text>}
          {e.note && <div><Text type="supporting" color="secondary">{e.note}</Text></div>}
          {e.excerpt && <div className="ls-ev-excerpt">{e.excerpt}</div>}
        </section>
      ))}
    </aside>
  );
}
