import { useState, useEffect } from 'react';
import {
  AbsoluteFill,
  Audio,
  Composition,
  registerRoot,
  Sequence,
  staticFile,
  continueRender,
  delayRender,
  cancelRender,
} from 'remotion';
import { ink, Road } from './motion';
import { Brand, Home, Hook, Languages } from './Launch';
import { Answer, Choose, Clause } from './Chat';
import { Estimate, Recap } from './Finish';

function Intro() {
  const [handle] = useState(() => delayRender('Loading local Figtree'));
  useEffect(() => {
    Promise.all(
      [500, 700].map(async (weight) => {
        const font = new FontFace(
          'Figtree',
          'url(' + staticFile('figtree-latin-' + weight + '-normal.woff2') + ')',
          { weight: String(weight) },
        );
        document.fonts.add(await font.load());
      }),
    )
      .then(() => continueRender(handle))
      .catch(cancelRender);
  }, [handle]);
  return (
    <AbsoluteFill
      style={{ fontFamily: 'Figtree, sans-serif', fontWeight: 700, color: ink, overflow: 'hidden' }}
    >
      <Audio src={staticFile('score.wav')} />
      <Road />
      <Sequence name="Question" durationInFrames={62}>
        <Hook />
      </Sequence>
      <Sequence name="Introduction" from={55} durationInFrames={75}>
        <Brand />
      </Sequence>
      <Sequence name="Support home" from={114} durationInFrames={101}>
        <Home />
      </Sequence>
      <Sequence name="English and Hinglish" from={208} durationInFrames={97}>
        <Languages />
      </Sequence>
      <Sequence name="Choose a prompt" from={300} durationInFrames={94}>
        <Choose />
      </Sequence>
      <Sequence name="Answer" from={385} durationInFrames={127}>
        <Answer />
      </Sequence>
      <Sequence name="Clause F1" from={500} durationInFrames={84}>
        <Clause />
      </Sequence>
      <Sequence name="Estimate" from={577} durationInFrames={195}>
        <Estimate />
      </Sequence>
      <Sequence name="Topics" from={772} durationInFrames={84}>
        <Recap />
      </Sequence>
      <Sequence name="End card" from={849} durationInFrames={111}>
        <Brand end />
      </Sequence>
    </AbsoluteFill>
  );
}

registerRoot(() => (
  <Composition
    id="LaneSureIntro"
    component={Intro}
    width={1920}
    height={1080}
    fps={30}
    durationInFrames={960}
  />
));
