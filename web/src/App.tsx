import {useCallback, useEffect, useRef, useState} from 'react';
import {ArrowLeftIcon, ArrowRightOnRectangleIcon, UserCircleIcon} from '@heroicons/react/24/outline';
import {getSession, signIn, signOut, type Profile} from './api';
import {SignIn} from './SignIn';
import {Landing} from './Landing';
import {Brand} from './Brand';
import ClaimsChat from './app/ai-chat/page';
import {stopSpeaking} from './app/ai-chat/voice';

export default function App() {
  const [route, setRoute] = useState(location.hash.slice(1) || 'home');
  const [profile, setProfile] = useState<Profile>();
  const [signingIn, setSigningIn] = useState(false);
  const [error, setError] = useState('');
  const [initialised, setInitialised] = useState(false);
  const sessionRequest = useRef<Promise<Profile> | null>(null);
  const inChat = route.split('/')[0] === 'chat';
  const topic = Number(route.split('/')[1]);

  useEffect(() => {
    const onHash = () => {
      setError('');
      setRoute(location.hash.slice(1) || 'home');
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  useEffect(() => {
    document.title = inChat ? 'Support chat | LaneSure' : 'LaneSure | Car insurance support';
    if (inChat) window.scrollTo(0, 0);
    else document.getElementById(route)?.scrollIntoView();
  }, [route, inChat]);

  useEffect(() => {
    // A session read rotates the CSRF token. Share the request across strict-mode mounts.
    if (error || sessionRequest.current) return;
    if (!profile) sessionRequest.current = getSession();
    else if (inChat && !profile.signed_in) sessionRequest.current = signIn({mode: 'guest'});
    else {
      if (inChat) setInitialised(true);
      return;
    }
    sessionRequest.current.then(p => {
      sessionRequest.current = null;
      setProfile(p);
    }).catch(() => {
      sessionRequest.current = null;
      setError('We couldn’t connect to LaneSure. Check your connection and try again.');
    });
  }, [inChat, profile, error]);

  const onExpired = useCallback(() => {
    stopSpeaking();
    setInitialised(false);
    setProfile(undefined);
    setError('Your session ended. Reconnect to start a new conversation.');
  }, []);

  async function leave() {
    try {
      await signOut();
      stopSpeaking();
      setInitialised(false);
      setProfile(undefined);
      location.hash = 'home';
    } catch {
      setError('Sign out failed. Check your connection and try again.');
    }
  }

  const login = profile?.password_sign_in && (!inChat || profile.signed_in)
    ? () => {if (!sessionRequest.current) setSigningIn(true);} : undefined;
  const account = profile?.signed_in && !profile.guest
    ? <button className="outline" onClick={leave} title={profile.name || 'Sign out'}><ArrowRightOnRectangleIcon />Sign out</button>
    : login ? <button className="outline" onClick={login}><UserCircleIcon />Sign in</button> : null;
  const notice = error && <div role="alert" className="notice">{error}
    <button onClick={() => {setError(''); if (profile?.signed_in && !profile.guest) leave();}}>Try again</button></div>;

  return (
    <>
      {!inChat && <>{notice}<Landing account={account} active={route} /></>}
      <div hidden={!inChat}>
        <div className="chat-shell">
          <header className="site-header">
            <div className="wrap header-inner">
              <Brand />
              <a className="back-home" href="#home"><ArrowLeftIcon />Support home</a>
              <div className="actions">{account}</div>
            </div>
          </header>
          {notice}
          {initialised && profile?.signed_in
            ? <ClaimsChat key={profile.principal_id || 'public'} profile={profile} visible={inChat} topic={topic}
                onExpired={onExpired} onSignIn={login} />
            : !error && <p className="connecting" role="status">Opening your chat…</p>}
        </div>
      </div>
      {signingIn && <SignIn onClose={() => setSigningIn(false)} onSignedIn={p => {
        setSigningIn(false);
        setError('');
        setProfile(p);
        location.hash = 'chat';
      }} />}
    </>
  );
}
