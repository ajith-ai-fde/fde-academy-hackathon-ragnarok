// Same-origin calls only. The browser never chooses an identity: the server derives it from the session cookie.
export type Profile = {
  signed_in: boolean; guest?: boolean; role?: string; name?: string | null; principal_id?: string | null;
  business_date: string; csrf?: string; expires_in?: number; password_sign_in?: boolean;
};
export type Evidence = {source: string; label: string | null; file: string | null; locator: string | null; excerpt: string | null; note: string | null};
export type BreakdownLine = {label: string; amount: number; note?: string | null};
export type Display = {
  choices?: string[];
  evidence?: Evidence[];
  breakdown?: {version: string; basis: string; payable: number; lines: BreakdownLine[]; excluded: BreakdownLine[]};
  trend?: {city: string; series: {day: string; n: number}[]; total: number; unit: string};
};
export type AskResult = {answer: string; value: unknown; sources: string[]; refused: boolean; display?: Display; mode?: string};

let csrf = '';

async function call<T>(path: string, init: RequestInit = {}, signal?: AbortSignal): Promise<T> {
  const res = await fetch(path, {
    ...init, signal, credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type': 'application/json', ...(csrf ? {'X-CSRF-Token': csrf} : {}), ...(init.headers || {})},
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(typeof body.detail === 'string' ? body.detail : 'The service is temporarily unavailable.');
    (err as Error & {status?: number}).status = res.status;
    throw err;
  }
  return body as T;
}

export async function getSession(): Promise<Profile> {
  const p = await call<Profile>('/session');
  csrf = p.csrf || '';
  return p;
}

export async function signIn(body: {mode: 'guest'} | {mode: 'password'; principal_id: string; password: string}): Promise<Profile> {
  const p = await call<Profile>('/session', {method: 'POST', body: JSON.stringify(body)});
  csrf = p.csrf || '';
  return p;
}

export async function signOut(): Promise<void> {
  await call('/session', {method: 'DELETE'}).catch(() => undefined);
  csrf = '';
}

export type StreamHandlers = {onStatus?: (text: string) => void; onToken?: (text: string) => void};

// Streams server-sent events: progress while the assistant checks records and tools, then the checked answer.
// The server releases answer text only after its output checks pass. A deduplicated retry may come back as JSON.
export async function ask(question: string, conversationId: string, signal?: AbortSignal, on: StreamHandlers = {}): Promise<AskResult> {
  const res = await fetch('/ui/ask', {
    method: 'POST', signal, credentials: 'same-origin', cache: 'no-store',
    headers: {'Content-Type': 'application/json', Accept: 'text/event-stream', ...(csrf ? {'X-CSRF-Token': csrf} : {})},
    body: JSON.stringify({question, conversation_id: conversationId}),
  });
  const type = res.headers.get('content-type') || '';
  if (!res.ok || !type.includes('text/event-stream') || !res.body) {
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(typeof body.detail === 'string' ? body.detail : 'The service is temporarily unavailable.');
      (err as Error & {status?: number}).status = res.status;
      throw err;
    }
    return body as AskResult;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  for (;;) {
    const {value, done} = await reader.read();
    if (done) break;
    buf += decoder.decode(value, {stream: true});
    let cut: number;
    while ((cut = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, cut);
      buf = buf.slice(cut + 2);
      const kind = /^event: (\w+)/m.exec(block)?.[1];
      const data = /^data: (.*)$/m.exec(block)?.[1];
      if (!kind || data === undefined) continue;
      const payload = JSON.parse(data);
      if (kind === 'status') on.onStatus?.(payload.text);
      else if (kind === 'token') on.onToken?.(payload.text);
      else if (kind === 'done') return payload as AskResult;
      else if (kind === 'error') throw new Error(payload.detail || 'The service is temporarily unavailable.');
    }
  }
  throw new Error('The answer was interrupted. Please try again.');
}

export function newConversationId(): string {
  return (crypto.randomUUID?.() || Math.random().toString(36).slice(2)) as string;
}

const inrFmt = new Intl.NumberFormat('en-IN', {maximumFractionDigits: 2});
export const inr = (n: number) => `₹${inrFmt.format(n)}`;
export const indian = (n: number) => inrFmt.format(n);
