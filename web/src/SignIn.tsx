import {useEffect, useRef, useState, type FormEvent} from 'react';
import {LockClosedIcon, XMarkIcon} from '@heroicons/react/24/outline';
import {signIn, type Profile} from './api';
import {Shield} from './Brand';

export function SignIn({onSignedIn, onClose}: {onSignedIn: (p: Profile) => void; onClose: () => void}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [id, setId] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const modal = ref.current!;
    modal.showModal();
    modal.querySelector('input')?.focus();
    return () => modal.close();
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!id.trim() || !password || busy) return;
    setBusy(true);
    setError('');
    try {
      onSignedIn(await signIn({mode: 'password', principal_id: id.trim().toUpperCase(), password}));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <dialog ref={ref} className="signin" aria-labelledby="signin-title" onCancel={e => {e.preventDefault(); if (!busy) onClose();}}>
      <button type="button" className="icon close" onClick={onClose} disabled={busy} aria-label="Close"><XMarkIcon /></button>
      <Shield size={46} />
      <h2 id="signin-title">Sign in to LaneSure</h2>
      <p>Access your claim status, payments and policy details in chat.</p>
      <form onSubmit={submit}>
        <label>Customer or staff ID<input autoComplete="username" value={id} maxLength={16} onChange={e => setId(e.target.value)} required /></label>
        <label>Password<input autoComplete="current-password" type="password" value={password} onChange={e => setPassword(e.target.value)} required /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy || !id.trim() || !password}><LockClosedIcon />{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </dialog>
  );
}
