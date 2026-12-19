import { AbsoluteFill, useCurrentFrame } from 'remotion';
import {
  center,
  Crop,
  ease,
  gradient,
  green,
  linear,
  Picture,
  Pointer,
  shadow,
  travel,
  Words,
} from './motion';

export function Choose() {
  const f = useCurrentFrame(),
    enter = ease(f, 0, 27),
    zoom = travel(f, 35, 69);
  const focus = travel(f, 66, 77),
    send = travel(f, 79, 94);
  return (
    <AbsoluteFill style={{ perspective: 2700 }}>
      <div
        style={{
          ...center,
          width: 880,
          height: 782,
          borderRadius: 24,
          boxShadow: shadow,
          background: 'white',
          transform: `translate(${zoom * 382}px, ${900 * (1 - enter) - zoom * 370 - send * 1150}px) rotateX(${33 * (1 - enter)}deg) rotateY(${(1 - zoom) * (12 - 0.23 * f)}deg) scale(${1.19 + zoom * 1.09})`,
        }}
      >
        <Crop file="desktop-chat.png" box={[280, 110, 880, 782]} style={{ borderRadius: 24 }} />
        <div
          style={{
            position: 'absolute',
            left: 72,
            top: 524,
            width: 363,
            height: 58,
            borderRadius: 14,
            background: '#00bf810e',
            opacity: focus,
            boxShadow: '0 0 0 1.6px #00a86c,0 5px 25px #00a86c28',
          }}
        />
      </div>
      <Pointer x={1196} y={537} arrive={52} click={79} />
    </AbsoluteFill>
  );
}

// Reassemble the captured reply by layer so each part can arrive independently.
export function Answer() {
  const f = useCurrentFrame(),
    enter = ease(f, 0, 21),
    focus = travel(f, 80, 104),
    leave = travel(f, 111, 127);
  const reveal = linear(f, 19, 43),
    source = ease(f, 43, 59);
  return (
    <AbsoluteFill style={{ perspective: 2800 }}>
      <div
        style={{
          ...center,
          width: 880,
          height: 416,
          background: 'white',
          borderRadius: 25,
          overflow: 'hidden',
          border: '1px solid #badfcf',
          boxShadow: shadow,
          opacity: linear(f, 0, 7) * (1 - leave),
          transform: `translate(${focus * 780}px,${(1 - enter) * 620 - focus * 414 - leave * 850}px) rotateX(${(1 - enter) * 20}deg) scale(${1.82 + f * 0.0009 + focus * 1.6})`,
        }}
      >
        <Crop file="desktop-answer.png" box={[280, 110, 880, 80]} />
        <Crop
          file="desktop-answer.png"
          box={[844, 217, 244, 49]}
          style={{
            position: 'absolute',
            left: 564,
            top: 107,
            transformOrigin: 'bottom right',
            transform: `scale(${ease(f, 5, 20)})`,
            borderRadius: '20px 20px 4px 20px',
          }}
        />
        <Crop
          file="desktop-answer.png"
          box={[350, 286, 732, 90]}
          style={{
            position: 'absolute',
            left: 70,
            top: 176,
            clipPath: `inset(0 0 ${100 * (1 - reveal)}% 0)`,
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: 189,
            left: 120,
            height: 19,
            width: 298 * travel(f, 40, 57),
            borderRadius: 3,
            background: '#93f5c875',
            mixBlendMode: 'multiply',
          }}
        />
        <Crop
          file="desktop-answer.png"
          box={[396, 390, 206, 66]}
          style={{
            position: 'absolute',
            left: 116,
            top: 280,
            opacity: source,
            transform: `translateY(${15 * (1 - source)}px)`,
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: 120,
            top: 313,
            width: 195,
            height: 31,
            borderRadius: 9,
            boxShadow: '0 0 0 1px #009966,0 3px 15px #00996625',
            opacity: focus,
          }}
        />
      </div>
      <Pointer x={1178} y={559} arrive={87} click={111} />
    </AbsoluteFill>
  );
}

export function Clause() {
  const f = useCurrentFrame(),
    enter = ease(f, 0, 23),
    out = travel(f, 68, 84),
    mark = travel(f, 26, 46);
  return (
    <AbsoluteFill style={{ perspective: 2600, opacity: 1 - out }}>
      <div
        style={{
          position: 'absolute',
          left: 160,
          top: 375,
          fontSize: 128,
          lineHeight: 1,
          letterSpacing: -7,
        }}
      >
        <Words at={4}>See the</Words>
        <br />
        <Words at={12} style={gradient}>
          source.
        </Words>
      </div>
      <div
        style={{
          ...center,
          width: 894,
          height: 682,
          background: 'white',
          borderRadius: 34,
          padding: '60px 70px',
          boxShadow: shadow,
          border: '2px solid #b3dfcd',
          transform: `translate(404px,${(1 - enter) * 940 + out * 850}px) rotateY(${-12 + f * 0.11}deg) rotateZ(${4 - f * 0.03}deg)`,
        }}
      >
        <Picture file="lanesure.svg" style={{ width: 310, marginLeft: -17 }} />
        <div style={{ height: 2, margin: '28px 0 49px', background: '#cce7dd' }} />
        <div style={{ color: green, fontSize: 37, letterSpacing: -0.8 }}>
          Policy wording · v5 · clause F1
        </div>
        <div
          style={{ fontSize: 49, letterSpacing: -1.4, lineHeight: 1.37, marginTop: 28, fontWeight: 500 }}
        >
          The insured must intimate an own-damage claim to LaneSure within 48 hours of the loss, through
          the{' '}
          <span
            style={{
              background: `linear-gradient(90deg,#91f2c3 ${mark * 100}%,transparent 0%)`,
              WebkitBoxDecorationBreak: 'clone',
            }}
          >
            helpline, the app or claims email.
          </span>
        </div>
      </div>
    </AbsoluteFill>
  );
}
