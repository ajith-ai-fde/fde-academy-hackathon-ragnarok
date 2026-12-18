// Spoken answers (speechSynthesis): only the safe answer text, with rupees and percentages expanded and
// identifiers left out. Never automatic for typed questions.
let current: SpeechSynthesisUtterance | null = null;

export function speakable(text: string): string {
  return text
    .replace(/\b(CL|POL|CU|ST|G)-[\dA-Z-]+\b/g, 'the reference')
    .replace(/X{4,}\d{2,4}/g, 'a masked number')
    .replace(/₹\s?([\d,]+(?:\.\d+)?)/g, (_m, n) => `${n.replace(/,/g, '')} rupees`)
    .replace(/(\d+(?:\.\d+)?)%/g, '$1 percent')
    .replace(/\(([^)]*\.(pdf|docx|xlsx|md|png|jpg)[^)]*)\)/gi, '')
    .replace(/\s+/g, ' ')
    .trim();
}

export function speak(text: string, lang = 'en-IN', onEnd?: () => void): boolean {
  if (!('speechSynthesis' in window)) return false;
  stopSpeaking();
  const u = new SpeechSynthesisUtterance(speakable(text));
  u.lang = lang;
  const voice = window.speechSynthesis.getVoices().find(v => v.lang === lang) || window.speechSynthesis.getVoices().find(v => v.lang.startsWith('en'));
  if (voice) u.voice = voice;
  u.onend = () => { current = null; onEnd?.(); };
  current = u;
  window.speechSynthesis.speak(u);
  return true;
}

export function stopSpeaking() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  current = null;
}

export const isSpeaking = () => current !== null;
