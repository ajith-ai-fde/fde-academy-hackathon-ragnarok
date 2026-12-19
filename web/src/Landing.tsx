import {useState} from 'react';
import {ArrowRightIcon, ArrowUpRightIcon, Bars3Icon, ChatBubbleLeftRightIcon,
  ChevronDownIcon, XMarkIcon} from '@heroicons/react/24/outline';
import {Brand} from './Brand';
import {faqs, steps, topics} from './support';
import drive from './assets/illustrations/hill-drive.webp';

const links = [['home', 'Support home'], ['topics', 'Help topics'], ['guide', 'Claims guide'], ['faqs', 'FAQs']];

export function Landing({account, active}: {account: React.ReactNode; active: string}) {
  const [menu, setMenu] = useState(false);
  return (
    <div id="home">
      <header className="site-header" onKeyDown={event => {if (event.key === 'Escape') setMenu(false);}}>
        <div className="wrap header-inner" onClick={e => {if ((e.target as Element).closest('a')) setMenu(false);}}>
          <Brand />
          <nav id="main-links" aria-label="Support" className={menu ? 'opened' : ''}>
            {links.map(([key, label]) => <a key={key} href={'#' + key} aria-current={key === active ? 'location' : undefined}>{label}</a>)}
          </nav>
          <div className="actions">
            {account || <a href="#chat" className="outline"><ChatBubbleLeftRightIcon />Chat with us</a>}
            <button className="icon menu" aria-label={menu ? 'Close navigation' : 'Open navigation'} aria-expanded={menu}
              aria-controls="main-links" onClick={() => setMenu(!menu)}>{menu ? <XMarkIcon /> : <Bars3Icon />}</button>
          </div>
        </div>
      </header>
      <main>
        <section className="hero" aria-labelledby="welcome">
          <img className="landscape" src={drive} width="1536" height="1024" fetchPriority="high" alt="" />
          <div className="wrap">
            <div className="hero-copy">
              <div className="eyebrow">LaneSure support</div>
              <h1 id="welcome">How can we<br /><span>help you today?</span></h1>
              <p>Get answers about your car insurance, from reporting an accident to understanding your payout.</p>
              <a className="primary" href="#chat"><ChatBubbleLeftRightIcon />Start a chat<ArrowRightIcon /></a>
            </div>
          </div>
        </section>
        <section className="wrap topics" id="topics" aria-labelledby="topic-heading">
          <h2 id="topic-heading">Explore help topics</h2>
          <div className="topic-list">
            {topics.map(({title, description, icon: Icon, tone}, index) => (
              <a key={title} href={'#chat/' + index} className={'topic ' + tone}>
                <span className="topic-icon"><Icon /></span>
                <ArrowUpRightIcon className="go" />
                <h3>{title}</h3>
                <p>{description}</p>
              </a>
            ))}
          </div>
        </section>
        <section className="guide" id="guide" aria-labelledby="guide-heading">
          <div className="wrap">
            <div className="eyebrow">Claims guide</div>
            <h2 id="guide-heading">From accident to repair</h2>
            <ol>{steps.map(([heading, description], index) => (
              <li key={heading}><div className="step">{index + 1}</div><h3>{heading}</h3><p>{description}</p></li>
            ))}</ol>
            <a className="text-link" href="#chat/0">Ask about making a claim <ArrowRightIcon /></a>
          </div>
        </section>
        <section className="wrap faqs" id="faqs" aria-labelledby="faq-heading">
          <div><h2 id="faq-heading">Frequently asked questions</h2><a href="#chat" className="text-link">Ask another question <ArrowRightIcon /></a></div>
          <div>
            {faqs.map(([heading, description]) => (
              <details key={heading} name="faq">
                <summary>{heading}<ChevronDownIcon /></summary>
                <p>{description}</p>
              </details>
            ))}
          </div>
        </section>
      </main>
      <footer><div className="wrap"><Brand /><a href="#home">Back to top ↑</a></div></footer>
    </div>
  );
}
