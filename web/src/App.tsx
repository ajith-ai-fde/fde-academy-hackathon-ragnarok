import {useCallback, useEffect, useState} from 'react';
import {getSession, signOut, type Profile} from './api';
import {SignIn} from './SignIn';
import ClaimsChat from './app/ai-chat/page';
import {stopSpeaking} from './app/ai-chat/voice';

export default function App() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    getSession().then(setProfile).catch(() => setError('The service is temporarily unavailable. Please refresh in a moment.'));
  }, []);

  const onExpired = useCallback(() => {
    stopSpeaking();
    setProfile(p => ({signed_in: false, business_date: p?.business_date || '', password_sign_in: p?.password_sign_in}));
  }, []);

  const onSignOut = useCallback(async () => {
    stopSpeaking();
    await signOut();
    onExpired();
  }, [onExpired]);

  if (error) return <main className="ls-signin"><p role="alert">{error}</p></main>;
  if (!profile) return <main className="ls-signin" aria-busy="true"><p>Loading…</p></main>;
  if (!profile.signed_in) return <SignIn profile={profile} onSignedIn={setProfile} />;
  return <ClaimsChat profile={profile} onSignOut={onSignOut} onExpired={onExpired} />;
}
