import {useEffect, useRef, useState} from 'react';
import {useSpeechRecognition} from '@astryxdesign/core/Chat';
import {ArrowUpIcon, ArrowUpRightIcon, BookOpenIcon, CalculatorIcon, ChatBubbleLeftRightIcon,
  ChevronDownIcon, LockClosedIcon, MicrophoneIcon, PencilSquareIcon, SpeakerWaveIcon,
  StopIcon, XMarkIcon} from '@heroicons/react/24/outline';
import {ask, newConversationId, type AskResult, type Profile} from '../../api';
import {Shield} from '../../Brand';
import {starters, topics} from '../../support';
import {Breakdown} from './Breakdown';
import {EvidencePanel} from './Evidence';
import {Trend} from './Trend';
import {speak, stopSpeaking} from './voice';

type Turn = {question: string; answer?: AskResult; error?: string};
type Props = {profile: Profile; topic: number; visible: boolean; onExpired: () => void; onSignIn?: () => void};

export default function ClaimsChat({profile, topic, visible, onExpired, onSignIn}: Props) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState(false);
  const [status, setStatus] = useState('');
  const [partial, setPartial] = useState('');
  const [conversation, setConversation] = useState(newConversationId);
  const [evidence, setEvidence] = useState<{turn: number; index: number} | null>(null);
  const [lang, setLang] = useState<'en-IN' | 'hi-IN'>('en-IN');
  const [voiceConsent, setVoiceConsent] = useState(false);
  const [voicePrompt, setVoicePrompt] = useState(false);
  const [speakingTurn, setSpeakingTurn] = useState<number | null>(null);
  const [voiceError, setVoiceError] = useState('');
  const [selected, setSelected] = useState(topic);
  const [expanded, setExpanded] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const messages = useRef<HTMLDivElement>(null);
  const request = useRef<AbortController | null>(null);
  const voice = useRef(false);
  const dictation = useSpeechRecognition({
    lang, continuous: false,
    onStart: () => {setVoiceError(''); stopSpeaking(); setSpeakingTurn(null);},
    onResult: text => {
      voice.current = true;
      setDraft(d => (d.trim() + ' ' + text).trim().slice(0, 2000));
      input.current?.focus();
    },
    onError: e => setVoiceError(e.error === 'not-allowed' ? 'Please allow microphone access or type instead.' : 'Voice input stopped. You can type instead.'),
  });
  const role = profile.guest ? 'public' : profile.role || 'customer';
  const questions = topics[selected]?.questions || starters[role] || starters.public;
  const fresh = turns.length === 0;

  useEffect(() => {
    if (visible) {
      setSelected(topic);
      setExpanded(!!topics[topic]);
    } else {
      setEvidence(null);
      setVoicePrompt(false);
      dictation.abort();
      stopSpeaking();
      setSpeakingTurn(null);
      voice.current = false;
    }
  }, [visible, topic]);

  useEffect(() => () => {
    const active = request.current;
    request.current = null;
    active?.abort();
    stopSpeaking();
  }, []);
  useEffect(() => {
    const list = messages.current;
    if (list && visible) list.scrollTop = fresh ? 0 : list.scrollHeight;
  }, [turns, partial, status, visible, fresh, expanded]);
  useEffect(() => {
    if (input.current) {
      input.current.style.height = 'auto';
      input.current.style.height = input.current.scrollHeight + 'px';
    }
  }, [draft, visible]);

  function listen(index: number, text: string) {
    stopSpeaking();
    if (speakingTurn !== index && speak(text, lang, () => setSpeakingTurn(null))) setSpeakingTurn(index);
    else setSpeakingTurn(null);
  }

  async function send(raw: string, fromInput = false) {
    const question = raw.trim();
    if (!question || request.current || dictation.isListening) return;
    const viaVoice = fromInput && voice.current;
    voice.current = false;
    stopSpeaking();
    setSpeakingTurn(null);
    setVoiceError('');
    setVoicePrompt(false);
    setExpanded(false);
    if (fromInput) setDraft('');
    const ctrl = new AbortController();
    request.current = ctrl;
    setTurns([...turns, {question}]);
    setPending(true);
    try {
      const answer = await ask(question, conversation, ctrl.signal, {
        onStatus: s => {if (request.current === ctrl) setStatus(s);},
        onToken: s => {if (request.current === ctrl) setPartial(t => t + s);},
      });
      if (request.current !== ctrl) return;
      setTurns([...turns, {question, answer}]);
      if (viaVoice && !answer.refused && input.current?.getClientRects().length) listen(turns.length, answer.answer);
    } catch (e) {
      if (request.current !== ctrl) return;
      const err = e as Error & {status?: number};
      if (err.status === 401 || err.status === 403) return onExpired();
      const message = err.name === 'AbortError' ? 'Reply stopped.' : 'We couldn’t get an answer. Please try again.';
      setTurns([...turns, {question, error: message}]);
    } finally {
      if (request.current === ctrl) {
        request.current = null;
        setPending(false);
        setPartial('');
        setStatus('');
      }
    }
  }

  function reset() {
    const active = request.current;
    request.current = null;
    active?.abort();
    dictation.abort();
    stopSpeaking();
    voice.current = false;
    setTurns([]);
    setEvidence(null);
    setSpeakingTurn(null);
    setPending(false);
    setDraft('');
    setStatus('');
    setPartial('');
    setVoiceError('');
    setVoicePrompt(false);
    setSelected(NaN);
    setExpanded(false);
    setConversation(newConversationId());
    history.replaceState(null, '', '#chat');
    input.current?.focus();
  }

  const showPrompts = fresh || expanded;
  const evidenceItems = evidence ? turns[evidence.turn]?.answer?.display?.evidence : undefined;

  return (
    <main className="chat-background">
      <div className="chat-window">
        <div className="chat-bar">
          <span className="avatar"><Shield size={27} /></span>
          <div><h1>LaneSure support</h1><p>AI assistant</p></div>
          <button className="plain" onClick={reset}><PencilSquareIcon />New chat</button>
        </div>
        <div className={'chat-scroll' + (fresh ? ' empty' : '')} ref={messages}>
          {fresh && <div className="welcome">
            <div className="chat-mark"><ChatBubbleLeftRightIcon /></div>
            <h2>{profile.guest ? 'What can I help you with?' : 'Hello, ' + (profile.name || 'there').split(' ')[0]}</h2>
            <p>Choose a question or ask in your own words, in English or Hinglish.</p>
          </div>}
          <div className="turns" role="log" aria-label="Conversation">
            {turns.map(({question, answer, error}, index) => {
              const details = answer?.display;
              const sources = details?.evidence || [];
              return (
                <div key={conversation + index} className="turn">
                  <div className="user-message">{question}</div>
                  <div className="reply">
                    <span className="avatar"><Shield size={23} /></span>
                    <div className="response">
                      {error && <><p>{error}</p><button className="text-link" onClick={() => send(question)} disabled={pending}>Try again</button></>}
                      {!answer && !error && <p role="status">{partial || (status || 'Checking your question') + '…'}</p>}
                      {answer && <>
                        <p>{answer.answer}</p>
                        {answer.refused && profile.guest && onSignIn && /claim|policyholder|sign in/i.test(answer.answer) &&
                          <button className="text-link" onClick={onSignIn}>Sign in for claim details</button>}
                        {details?.choices?.map(c => <button className="choice" key={c} disabled={pending} onClick={() => send(question + ' Claim ' + c + '.')}>{c}</button>)}
                        {details?.trend && <Trend t={details.trend} />}
                        {details?.breakdown && <details className="calc"><summary><CalculatorIcon />Calculation<ChevronDownIcon /></summary><Breakdown b={details.breakdown} /></details>}
                        <div className="reply-tools">
                          {sources.length > 0 && <button className="plain" onClick={() => setEvidence({turn: index, index: 0})}>
                            <BookOpenIcon />{sources.length} {sources.length === 1 ? 'source' : 'sources'}</button>}
                          {'speechSynthesis' in window && <button className="plain" onClick={() => listen(index, answer.answer)}>
                            {speakingTurn === index ? <><StopIcon />Stop</> : <><SpeakerWaveIcon />Listen</>}
                          </button>}
                        </div>
                        {sources.length > 0 && <div className="citations">
                          {sources.map((e, i) => <button key={i} title={e.source} onClick={() => setEvidence({turn: index, index: i})}>
                            {e.file ? [e.label || 'Document', e.file.match(/_([vV]\d+)\./)?.[1], e.locator].filter(Boolean).join(' · ') : 'Claim records'}
                          </button>)}
                        </div>}
                      </>}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
          {showPrompts && <div className="quick" aria-label="Suggested questions">
            <div className="filters">
              <button aria-pressed={!topics[selected]} onClick={() => setSelected(NaN)}>Popular</button>
              {topics.map(({short}, i) => <button key={short} aria-pressed={selected === i} onClick={() => setSelected(i)}>{short}</button>)}
            </div>
            <div className="suggestions">
              {questions.map(q => <button key={q} onClick={() => send(q)} disabled={pending || dictation.isListening}>{q}<ArrowUpRightIcon /></button>)}
            </div>
          </div>}
        </div>
        <div className="compose">
          {!fresh && !pending && <button className="plain more" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
            {expanded ? 'Hide questions' : 'Suggested questions'}<ChevronDownIcon /></button>}
          {voicePrompt && <div className="privacy" role="group" aria-label="Voice input consent">
            <span>Your browser may send audio to its speech service. Avoid saying private information.</span>
            <button className="text-link" onClick={() => {setVoiceConsent(true); setVoicePrompt(false); dictation.start();}}>Use microphone</button>
            <button className="icon" aria-label="Close voice notice" onClick={() => setVoicePrompt(false)}><XMarkIcon /></button>
          </div>}
          {voiceConsent && <div className="voice">
            <select aria-label="Voice language" disabled={dictation.isListening} value={lang} onChange={e => setLang(e.target.value as typeof lang)}>
              <option value="en-IN">English (India)</option><option value="hi-IN">Hindi</option>
            </select>
            {dictation.isListening ? dictation.interimTranscript || 'Listening…' : voice.current && 'Review the words, then send.'}
          </div>}
          {voiceError && <p className="error" role="alert">{voiceError}</p>}
          <form className="composer" onSubmit={e => {e.preventDefault(); send(draft, true);}}>
            <textarea ref={input} rows={1} maxLength={2000} placeholder="Ask a question…" aria-label="Your question"
              value={draft} onChange={e => {setDraft(e.target.value); if (!e.target.value) voice.current = false;}}
              onKeyDown={e => {if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {e.preventDefault(); send(draft, true);}}} />
            {dictation.isSupported && <button type="button" className="icon" aria-pressed={dictation.isListening}
              aria-label={dictation.isListening ? 'Stop listening' : 'Speak your question'} disabled={pending}
              onClick={() => voiceConsent ? dictation.toggle() : setVoicePrompt(!voicePrompt)}><MicrophoneIcon /></button>}
            {pending ? <button type="button" className="icon send" aria-label="Stop reply" onClick={() => request.current?.abort()}><StopIcon /></button>
              : <button type="submit" className="icon send" disabled={!draft.trim() || dictation.isListening} aria-label="Send question"><ArrowUpIcon /></button>}
          </form>
          <p className="fine-print"><LockClosedIcon />{profile.guest && onSignIn
            ? <><button onClick={onSignIn}>Sign in</button> for personal claim details.</>
            : 'Keep passwords and one-time codes private.'}</p>
        </div>
      </div>
      {evidence && evidenceItems && <EvidencePanel items={evidenceItems} active={evidence.index} onClose={() => setEvidence(null)} />}
    </main>
  );
}
