import { AbsoluteFill, useCurrentFrame } from 'remotion';
import {
  center,
  Crop,
  ease,
  Glint,
  gradient,
  ink,
  linear,
  Lockup,
  Picture,
  Pointer,
  Road,
  shadow,
  travel,
  Words,
} from './motion';

export function Hook() {
  const f = useCurrentFrame(),
    grow = travel(f, 5, 19),
    out = travel(f, 49, 62);
  return (
    <AbsoluteFill style={{ opacity: 1 - out, transform: `scale(${1 + (0.035 * f) / 60 + out * 0.25})` }}>
      <div
        style={{
          ...center,
          fontSize: 153,
          letterSpacing: -9,
          lineHeight: 1.03,
          textAlign: 'center',
          transform: `translateY(${73 * (1 - travel(f, 15, 29))}px)`,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 27 }}>
          <div style={{ transform: `translateX(${340 * (1 - travel(f, 0, 12))}px)` }}>
            <Words at={-8}>Car</Words>
          </div>
          <div
            style={{
              overflow: 'hidden',
              width: grow * 284,
              height: 136,
              borderRadius: 99,
              boxShadow: shadow,
              transform: `rotate(${(1 - grow) * 9}deg)`,
            }}
          >
            <Crop
              file="desktop-home.png"
              box={[710, 239, 660, 320]}
              style={{ transformOrigin: 'top left', transform: `scale(${0.466 - f * 0.00052})` }}
            />
          </div>
          <Words at={6}>insurance</Words>
        </div>
        <Words at={18} style={{ ...gradient, fontSize: 164, paddingBottom: 18 }}>
          questions?
        </Words>
        <Glint x={985} y={156} size={74} at={27} />
        <Glint x={1051} y={148} size={34} at={31} color="#ffba42" />
      </div>
    </AbsoluteFill>
  );
}

export function Brand({ end = false }: { end?: boolean }) {
  const f = useCurrentFrame(),
    exit = end ? 0 : travel(f, 56, 74);
  return (
    <AbsoluteFill
      style={{
        transform: `translateY(${-exit * 480}px) scale(${1 + f * 0.0006 - 0.28 * exit})`,
        opacity: 1 - exit,
      }}
    >
      <div
        style={{
          ...center,
          fontSize: 55,
          fontWeight: 500,
          letterSpacing: -2,
          top: 366,
          color: '#467469',
        }}
      >
        {!end && <Words at={1}>Meet</Words>}
      </div>
      <AbsoluteFill style={{ transform: `translateY(${end ? -48 : 0}px)` }}>
        <Lockup at={end ? 4 : 2} />
        <Glint x={1511} y={426} size={60} at={23} />
        <Glint x={1563} y={413} size={28} at={26} color="#ffb945" />
      </AbsoluteFill>
      {end && (
        <div style={{ ...center, top: 685, fontSize: 53, letterSpacing: -2.1, fontWeight: 500 }}>
          <Words at={21}>Car insurance, made clear.</Words>
        </div>
      )}
    </AbsoluteFill>
  );
}

export function Home() {
  const f = useCurrentFrame(),
    enter = ease(f, 0, 33),
    zoom = travel(f, 42, 76),
    click = 82;
  const pressed = travel(f, 78, 82) - travel(f, 82, 88);
  const wipe = travel(f, 85, 100);
  return (
    <AbsoluteFill style={{ perspective: 3000 }}>
      <div
        style={{
          ...center,
          width: 1440,
          height: 930,
          boxShadow: shadow,
          borderRadius: 32,
          overflow: 'hidden',
          outline: '3px solid #64c39c',
          background: 'white',
          opacity: linear(f, 0, 11),
          transform: `translate(${zoom * 928}px,${(1 - enter) * 920 + zoom * 63}px) rotateX(${(1 - enter) * 49 + 4 * (1 - zoom)}deg) rotateY(${(-8 + f * 0.105) * (1 - zoom)}deg) rotateZ(${(1 - zoom) * (-2 + f * 0.03)}deg) scale(${0.75 + enter * 0.29 + zoom * 0.88})`,
        }}
      >
        <Picture file="desktop-home.png" style={{ width: 1440 }} />
        <div
          style={{
            position: 'absolute',
            left: 119,
            top: 460,
            width: 237,
            height: 68,
            borderRadius: 19,
            boxShadow: `0 0 0 ${6 * zoom}px #00be8440`,
            background: `rgba(255,255,255,${0.24 * pressed})`,
          }}
        />
      </div>
      <Pointer x={997} y={645} arrive={58} click={click} />
      <AbsoluteFill style={{ background: ink, clipPath: `circle(${wipe * 1260}px at 997px 645px)` }} />
    </AbsoluteFill>
  );
}

function Phone({ side }: { side: number }) {
  const f = useCurrentFrame(),
    t = ease(f, side < 0 ? 0 : 4, 35),
    out = travel(f, 74, 97);
  return (
    <div
      style={{
        ...center,
        width: 410,
        height: 864,
        borderRadius: 55,
        background: '#062c26',
        border: '3px solid #6ca392',
        boxShadow: '0 0 0 3px #092921, inset 0 0 2px 1px #98d3b6, 0px 50px 80px #00201fc4',
        transform: `translate(${side * (721 + (1 - t) * 626 + out * 640)}px, ${side * (120 - 1.9 * f)}px) rotateZ(${side * (10 - f * 0.044)}deg) rotateY(${-side * (17 + (1 - t) * 53)}deg) scale(${1.08 + f * 0.001})`,
      }}
    >
      <Picture
        file={side === -1 ? 'mobile-home.png' : 'mobile-chat.png'}
        style={{ ...center, borderRadius: 45, width: 390 }}
      />
    </div>
  );
}

export function Languages() {
  const f = useCurrentFrame(),
    leave = travel(f, 73, 91);
  return (
    <AbsoluteFill
      style={{
        opacity: 1 - travel(f, 85, 97),
        clipPath: `circle(${travel(f, -6, 5) * 1250}px at 997px 645px)`,
      }}
    >
      <Road dark />
      <AbsoluteFill style={{ perspective: 2400 }}>
        <Phone side={-1} />
        <Phone side={1} />
        <div
          style={{
            ...center,
            textAlign: 'center',
            fontSize: 112,
            letterSpacing: -5.6,
            lineHeight: 1.08,
            color: 'white',
            whiteSpace: 'nowrap',
            opacity: 1 - leave,
            transform: `scale(${1 - 0.18 * leave})`,
          }}
        >
          <Words at={4}>Ask in </Words>{' '}
          <Words at={12} style={{ color: '#91ffd0' }}>
            English
          </Words>
          <br />
          <Words at={26}>or </Words>{' '}
          <Words at={32} style={{ color: '#91ffd0' }}>
            Hinglish.
          </Words>
          <div style={{ fontSize: 43, letterSpacing: -1.2, marginTop: 55, fontWeight: 500 }}>
            <Words at={43} style={{ borderBottom: '2px solid #ffffff55', paddingBottom: 13 }}>
              “Accident kaise report karun?”
            </Words>
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
}
