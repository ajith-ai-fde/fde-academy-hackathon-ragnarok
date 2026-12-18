import {useState, type FormEvent} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Heading, Text} from '@astryxdesign/core/Text';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {signIn, type Profile} from './api';
import {Shield, fmtDate} from './Brand';

export function SignIn({profile, onSignedIn}: {profile: Profile; onSignedIn: (p: Profile) => void}) {
  const [id, setId] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const go = async (body: Parameters<typeof signIn>[0]) => {
    setBusy(true);
    setError('');
    try {
      onSignedIn(await signIn(body));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (id && password) go({mode: 'password', principal_id: id.trim().toUpperCase(), password});
  };

  return (
    <div className="ls-shell">
      <header className="ls-header">
        <div className="ls-brand"><Shield /> LaneSure <small>Claims desk</small></div>
        <span className="ls-spacer" />
        <span className="ls-pill amber">Synthetic data</span>
        <span className="ls-pill">As of {fmtDate(profile.business_date)}</span>
      </header>
      <main className="ls-signin">
        <div className="ls-card">
          <VStack gap={2}>
            <Heading level={1}>Claims answers you can check</Heading>
            <Text color="secondary">
              Ask about a motor claim, a payment, a garage or a policy rule. Every answer comes from LaneSure's records
              and documents, with the clause or record it rests on. LaneSure is a fictional insurer for the RAGnarök hackathon.
            </Text>
            <Button label="Continue as guest" variant="primary" width="100%" isLoading={busy} onClick={() => go({mode: 'guest'})}>
              Continue as guest (policy questions only)
            </Button>
            <Text type="supporting" color="secondary">Example: “Does Nil Dep remove tyre depreciation?”</Text>
          </VStack>
          {profile.password_sign_in !== false && (
            <form onSubmit={submit} aria-labelledby="ls-signin-title" style={{marginTop: 20}}>
              <Heading level={2} id="ls-signin-title">Sign in to your account</Heading>
              <div className="ls-field">
                <label htmlFor="ls-id">Customer or staff ID</label>
                <input id="ls-id" autoComplete="username" placeholder="CU-00000 or ST-000" value={id} onChange={e => setId(e.target.value)} />
              </div>
              <div className="ls-field">
                <label htmlFor="ls-pw">Password</label>
                <input id="ls-pw" type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} />
              </div>
              {error && <p className="ls-error" role="alert">{error}</p>}
              <HStack gap={2} style={{marginTop: 14}}>
                <Button label="Sign in" type="submit" variant="secondary" isLoading={busy} isDisabled={!id || !password} />
              </HStack>
            </form>
          )}
        </div>
      </main>
    </div>
  );
}
