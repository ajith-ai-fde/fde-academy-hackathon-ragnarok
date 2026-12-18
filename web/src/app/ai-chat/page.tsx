// LaneSure claims conversation. Scaffolded from the Astryx `ai-chat` template
// (npx @astryxdesign/cli template ai-chat ./src/app/ai-chat) and rebuilt around the claims desk:
// answer first, then the reason, a calculation or chart when there is one, and numbered source chips that open
// the evidence panel. All text is rendered as plain text; nothing from an answer or document becomes HTML.

import {useCallback, useEffect, useRef, useState} from 'react';
import {
  ChatComposer,
  ChatComposerInput,
  ChatDictationButton,
  ChatLayout,
  ChatMessage,
  ChatMessageBubble,
  ChatMessageList,
  ChatSystemMessage,
  useChatDictation,
  type ChatComposerInputHandle,
} from '@astryxdesign/core/Chat';
import {Avatar} from '@astryxdesign/core/Avatar';
import {Button} from '@astryxdesign/core/Button';
import {Token} from '@astryxdesign/core/Token';
import {Text, Heading} from '@astryxdesign/core/Text';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {VisuallyHidden} from '@astryxdesign/core/VisuallyHidden';

import {ask, inr, indian, newConversationId, type AskResult, type Profile} from '../../api';
import {Shield, fmtDate} from '../../Brand';
import {Breakdown} from './Breakdown';
import {EvidencePanel} from './Evidence';
import {Trend} from './Trend';
import {speak, stopSpeaking} from './voice';

type Turn =
  | {id: number; kind: 'user'; text: string; viaVoice: boolean}
  | {id: number; kind: 'answer'; result: AskResult; question: string}
  | {id: number; kind: 'error'; text: string; retry: string};

const ROLE_LABEL: Record<string, string> = {customer: 'Customer', claims_executive: 'Claims Executive', claims_manager: 'Claims Manager'};

const EXAMPLES: Record<string, string[]> = {
  guest: [
    'Does Nil Dep remove tyre depreciation?',
    'How soon must I report an accident under wording v4?',
    'What is the towing limit outside a metro city?',
    'My RC is with the financier. What can I give instead?',
  ],
  customer: [
    'What is the status of my claim?',
    'How much will LaneSure pay on my claim?',
    'Why was a deduction made on my claim?',
    'Does Nil Dep remove tyre depreciation?',
  ],
  claims_executive: [
    'What would LaneSure pay on CL-26-0004802?',
    'Who can approve a partial flood claim payable of ₹1,20,000 in Pune, intimated 2 December 2026?',
    'How many losses were reported each day in Pune in the last 7 days?',
    'Was garage G-220 cashless on 10 June 2026?',
  ],
  claims_manager: [
    'How many claims are referred right now?',
    'Who must approve a constructive total loss of ₹90,000?',
    'How many losses were reported each day in Pune in the last 7 days?',
    'What is the payable on CL-26-0002846?',
  ],
};

function valueLabel(r: AskResult): string | null {
  const v = r.value;
  if (r.refused || v === null || v === undefined || v === 'not_found') return null;
  if (typeof v === 'number') {
    const money = r.answer.includes('₹' + indian(v)) || r.answer.includes('₹' + v);
    return money ? inr(v) : indian(v);
  }
  if (typeof v === 'string') return v.length <= 40 ? v.charAt(0).toUpperCase() + v.slice(1) : null;
  return null;
}

export default function ClaimsChat({profile, onSignOut, onExpired}: {profile: Profile; onSignOut: () => void; onExpired: () => void}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState(false);
  const [status, setStatus] = useState('');
  const [partial, setPartial] = useState('');
  const [conversation, setConversation] = useState(newConversationId);
  const [evidence, setEvidence] = useState<{turn: number; index: number} | null>(null);
  const [showCalc, setShowCalc] = useState<Record<number, boolean>>({});
  const [lang, setLang] = useState<'en-IN' | 'hi-IN'>('en-IN');
  const [voiceConsent, setVoiceConsent] = useState(false);
  const [speakingTurn, setSpeakingTurn] = useState<number | null>(null);
  const inputRef = useRef<ChatComposerInputHandle | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const nextId = useRef(1);
  const lastViaVoice = useRef(false);
  const [voiceError, setVoiceError] = useState('');

  const dictation = useChatDictation({
    lang,
    continuous: false,
    inputRef,
    onStart: () => { lastViaVoice.current = true; stopSpeaking(); setSpeakingTurn(null); },
    onError: e => setVoiceError(e.error === 'not-allowed' ? 'Microphone permission was refused. You can type instead.' : 'Voice input stopped. You can type instead.'),
  });

  const roleKey = profile.guest ? 'guest' : profile.role || 'customer';

  const send = useCallback(async (raw: string, viaVoice = false) => {
    const question = raw.trim();
    if (!question || pending) return;
    stopSpeaking();
    setSpeakingTurn(null);
    setDraft('');
    const userTurn: Turn = {id: nextId.current++, kind: 'user', text: question, viaVoice};
    setTurns(t => [...t, userTurn]);
    setPending(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      setStatus('');
      setPartial('');
      const result = await ask(question, conversation, ctrl.signal, {
        onStatus: s => setStatus(s),
        onToken: s => setPartial(x => x + s),
      });
      const id = nextId.current++;
      setTurns(t => [...t, {id, kind: 'answer', result, question}]);
      if (viaVoice && !result.refused) {
        setSpeakingTurn(id);
        speak(result.answer, lang, () => setSpeakingTurn(null));
      }
    } catch (e) {
      const err = e as Error & {status?: number; name?: string};
      if (err.name === 'AbortError') {
        setTurns(t => [...t, {id: nextId.current++, kind: 'error', text: 'Cancelled.', retry: question}]);
      } else if (err.status === 401) {
        onExpired();
        return;
      } else {
        setTurns(t => [...t, {id: nextId.current++, kind: 'error', text: err.message || 'The service is temporarily unavailable.', retry: question}]);
      }
    } finally {
      setPending(false);
      setStatus('');
      setPartial('');
      abortRef.current = null;
      lastViaVoice.current = false;
    }
  }, [conversation, lang, onExpired, pending]);

  const newConversation = () => {
    abortRef.current?.abort();
    stopSpeaking();
    setTurns([]);
    setEvidence(null);
    setConversation(newConversationId());
  };

  useEffect(() => () => stopSpeaking(), []);

  const activeEvidence = evidence ? turns.find(t => t.id === evidence.turn) : null;
  const evItems = activeEvidence && activeEvidence.kind === 'answer' ? activeEvidence.result.display?.evidence || [] : [];

  return (
    <div className="ls-shell">
      <header className="ls-header">
        <div className="ls-brand"><Shield /> LaneSure <small>Claims desk</small></div>
        <span className="ls-spacer" />
        <span className="ls-pill amber">Synthetic data</span>
        <span className="ls-pill">As of {fmtDate(profile.business_date)}</span>
        <span className="ls-pill" aria-label="Signed in as">
          {profile.guest ? 'Guest' : `${profile.name || profile.principal_id} · ${ROLE_LABEL[profile.role || ''] || profile.role}`}
        </span>
        <Button label="Sign out" variant="secondary" size="sm" onClick={onSignOut} />
      </header>
      <div className="ls-body">
        <nav className="ls-rail" aria-label="Conversation">
          <Button label="New conversation" variant="primary" onClick={newConversation} width="100%" />
          <h2>Try asking</h2>
          {EXAMPLES[roleKey].map(q => (
            <button key={q} className="ls-example" onClick={() => send(q)} disabled={pending}>{q}</button>
          ))}
          <h2>How answers work</h2>
          <Text type="supporting" color="secondary">
            Amounts are calculated from the claim records and the policy wording in force. Each answer cites the clause or
            record it rests on. Nothing here can change a claim.
          </Text>
        </nav>
        <main className="ls-main">
          <VisuallyHidden as="h1">LaneSure claims conversation</VisuallyHidden>
          <ChatLayout
            density="balanced"
            style={{flex: 1, minHeight: 0}}
            emptyState={
              <VStack gap={2} style={{padding: 24, maxWidth: 640, margin: '0 auto'}}>
                <Heading level={2}>{profile.guest ? 'Ask about LaneSure policy rules' : `Hello${profile.name ? ', ' + profile.name.split(' ')[0] : ''}`}</Heading>
                <Text color="secondary">
                  {profile.guest
                    ? 'As a guest you can ask about cover, deadlines and documents. Sign in to ask about a claim.'
                    : 'Ask about a claim, a payment, a garage or a rule. Name a claim number, or I will ask which one you mean.'}
                </Text>
                <HStack gap={1} wrap="wrap">
                  {EXAMPLES[roleKey].slice(0, 3).map(q => <Token key={q} label={q} onClick={() => send(q)} color="green" />)}
                </HStack>
              </VStack>
            }
            composer={
              <VStack gap={1}>
                <div className="ls-voice-bar" aria-live="polite">
                  {dictation.isSupported ? (
                    voiceConsent ? (
                      <>
                        <label htmlFor="ls-lang">Voice language</label>
                        <select id="ls-lang" value={lang} onChange={e => setLang(e.target.value as 'en-IN' | 'hi-IN')}>
                          <option value="en-IN">English (India)</option>
                          <option value="hi-IN">Hindi</option>
                        </select>
                        {dictation.isListening && <span className="ls-listening">Listening… press the mic again to stop</span>}
                        {!dictation.isListening && draft && lastViaVoice.current && <span>Check the words, then send.</span>}
                      </>
                    ) : (
                      <>
                        <span>Voice input uses your browser's speech service, which may send audio to its provider. Use only demo speech.</span>
                        <Button label="Turn on voice" size="sm" variant="ghost" onClick={() => setVoiceConsent(true)} />
                      </>
                    )
                  ) : (
                    <span>Voice input isn't available in this browser. Type your question instead.</span>
                  )}
                  {voiceError && <span role="alert">{voiceError}</span>}
                </div>
                <ChatComposer
                  value={draft}
                  onChange={setDraft}
                  onSubmit={v => send(v, lastViaVoice.current)}
                  isStopShown={pending}
                  onStop={() => abortRef.current?.abort()}
                  placeholder={profile.guest ? 'Ask about a policy rule…' : 'Ask about a claim, payment, garage or rule…'}
                  input={<ChatComposerInput handleRef={inputRef} label="Your question" maxRows={6} />}
                  sendActions={voiceConsent ? <ChatDictationButton dictation={dictation} size="sm" label="Speak your question" /> : undefined}
                />
              </VStack>
            }>
            {turns.length > 0 ? (
              <ChatMessageList>
                <ChatSystemMessage variant="divider">Conversation · answers as of {fmtDate(profile.business_date)}</ChatSystemMessage>
                {turns.map(t => {
                  if (t.kind === 'user') {
                    return (
                      <ChatMessage key={t.id} sender="user">
                        <ChatMessageBubble>{t.text}{t.viaVoice ? ' 🎙' : ''}</ChatMessageBubble>
                      </ChatMessage>
                    );
                  }
                  if (t.kind === 'error') {
                    return (
                      <ChatMessage key={t.id} sender="assistant" avatar={<Avatar name="LaneSure" size="md" />}>
                        <ChatMessageBubble variant="ghost">
                          <div className="ls-refusal" role="status">
                            <strong>Not answered.</strong> {t.text}
                            <div style={{marginTop: 6}}><Button label="Try again" size="sm" onClick={() => send(t.retry)} /></div>
                          </div>
                        </ChatMessageBubble>
                      </ChatMessage>
                    );
                  }
                  const r = t.result;
                  const v = valueLabel(r);
                  const ev = r.display?.evidence || [];
                  return (
                    <ChatMessage key={t.id} sender="assistant" avatar={<Avatar name="LaneSure" size="md" />}>
                      <ChatMessageBubble variant="ghost" width="100%">
                        {r.refused ? (
                          <div className="ls-refusal"><strong>Can't help with that.</strong> <span className="ls-answer-text">{r.answer}</span></div>
                        ) : (
                          <VStack gap={1}>
                            {v && <div className="ls-answer-value">{v}</div>}
                            {r.value === 'not_found' && <div><Token label="Not in LaneSure's records" color="yellow" /></div>}
                            <div className="ls-answer-text">{r.answer}</div>
                            {r.display?.choices && (
                              <HStack gap={1} wrap="wrap" role="group" aria-label="Which claim?">
                                {r.display.choices.map(c => (
                                  <Button key={c} label={c} size="sm" variant="secondary" onClick={() => send(`${t.question} Claim ${c}.`)} />
                                ))}
                              </HStack>
                            )}
                            {r.display?.trend && <Trend t={r.display.trend} />}
                            {r.display?.breakdown && (
                              showCalc[t.id] ? <Breakdown b={r.display.breakdown} /> : null
                            )}
                            <HStack gap={1} wrap="wrap">
                              {r.display?.breakdown && (
                                <Button label={showCalc[t.id] ? 'Hide calculation' : 'See calculation'} size="sm" variant="ghost"
                                        onClick={() => setShowCalc(s => ({...s, [t.id]: !s[t.id]}))} />
                              )}
                              {'speechSynthesis' in window && (
                                speakingTurn === t.id
                                  ? <Button label="Stop" size="sm" variant="ghost" onClick={() => { stopSpeaking(); setSpeakingTurn(null); }} />
                                  : <Button label="Listen" size="sm" variant="ghost" onClick={() => { setSpeakingTurn(t.id); speak(r.answer, lang, () => setSpeakingTurn(null)); }} />
                              )}
                            </HStack>
                            {ev.length > 0 && (
                              <div className="ls-chips" aria-label="Sources">
                                {ev.map((e, i) => (
                                  <Token key={e.source + i} size="sm" color={evidence?.turn === t.id && evidence.index === i ? 'green' : 'default'}
                                         label={`${i + 1} · ${e.file ? `${e.file.replace(/_/g, ' ').replace(/\.(pdf|docx|xlsx|md|png|jpg|csv|wav)$/i, '')}${e.locator ? ', ' + e.locator : ''}` : 'Claims records'}`}
                                         description={`Open source ${i + 1}: ${e.source}`}
                                         onClick={() => setEvidence({turn: t.id, index: i})} />
                                ))}
                              </div>
                            )}
                          </VStack>
                        )}
                      </ChatMessageBubble>
                    </ChatMessage>
                  );
                })}
                {pending && partial && (
                  <ChatMessage sender="assistant" avatar={<Avatar name="LaneSure" size="md" />}>
                    <ChatMessageBubble variant="ghost" width="100%"><div className="ls-answer-text" aria-live="polite">{partial}</div></ChatMessageBubble>
                  </ChatMessage>
                )}
                {pending && !partial && <ChatSystemMessage>{status ? `${status}…` : "Checking LaneSure's records…"}</ChatSystemMessage>}
              </ChatMessageList>
            ) : null}
          </ChatLayout>
        </main>
        {evidence && evItems.length > 0 && (
          <EvidencePanel items={evItems} active={evidence.index} onClose={() => setEvidence(null)} />
        )}
      </div>
    </div>
  );
}
