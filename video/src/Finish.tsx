import { AbsoluteFill, useCurrentFrame } from 'remotion';
import {
  center,
  Crop,
  ease,
  Glint,
  gradient,
  linear,
  mint,
  pop,
  Road,
  shadow,
  travel,
  Words,
} from './motion';

// Only the calculation is used from the archived claims-desk capture.
const rows = [201, 259, 292, 343, 376, 409, 442, 475, 505, 538, 572];

export function Estimate() {
  const f = useCurrentFrame(),
    open = travel(f, 36, 65),
    count = travel(f, 59, 119),
    exit = travel(f, 181, 199);
  const total = Math.round(35970 * count).toLocaleString('en-IN');
  return (
    <AbsoluteFill
      style={{ clipPath: `circle(${(travel(f, -2, 13) - travel(f, 181, 195)) * 1260}px at 50% 50%)` }}
    >
      <Road dark />
      <AbsoluteFill
        style={{ opacity: 1 - exit, perspective: 2600, transform: `scale(${1 - 0.15 * exit})` }}
      >
        <div
          style={{
            ...center,
            textAlign: 'center',
            whiteSpace: 'nowrap',
            fontSize: 116,
            color: 'white',
            letterSpacing: -6,
            transform: `translate(${-533 * open}px, ${-210 * open}px) scale(${1 - 0.55 * open})`,
          }}
        >
          <Words at={3}>What’s my</Words>{' '}
          <Words at={11} style={{ color: mint }}>
            payout?
          </Words>
        </div>
        <div
          style={{
            ...center,
            transform: `translate(-530px,12px) scale(${0.87 + 0.13 * pop(f, 91, 30)})`,
            textAlign: 'center',
            opacity: linear(f, 65, 74),
            whiteSpace: 'nowrap',
          }}
        >
          <div
            style={{
              fontSize: 165,
              letterSpacing: -9,
              color: 'white',
              fontVariantNumeric: 'tabular-nums',
            }}
          >
            <svg
              width="90"
              height="119"
              viewBox="0 0 88 116"
              style={{ marginRight: 4, verticalAlign: -1 }}
            >
              <path
                fill="white"
                d="M0 1H87L78 15H60Q67 21 68 30H86L77 44H67Q62 70 33 71L76 115H49L5 67V56H25Q43 56 47 44H0L9 30H47Q42 16 25 16H0Z"
              />
            </svg>
            {total}
          </div>
          <div
            style={{ color: mint, fontSize: 43, fontWeight: 500, letterSpacing: -1.3, marginTop: 10 }}
          >
            Estimated payout
          </div>
        </div>
        <div
          style={{
            ...center,
            transform: 'translate(-530px,300px)',
            fontSize: 29,
            color: '#cff1e6',
            fontWeight: 500,
            whiteSpace: 'nowrap',
          }}
        >
          <Words at={64}>Sample claim · Subject to approval</Words>
        </div>
        <div
          style={{
            ...center,
            width: 840,
            height: 451,
            padding: 40,
            background: '#f5faf7',
            borderRadius: 29,
            overflow: 'hidden',
            boxShadow: '0 35px 120px #001b1780',
            transform: `translate(${390 + 1200 * (1 - open)}px,0) rotateY(${-18 + f * 0.081}deg) rotateZ(${3 - f * 0.017}deg) scale(1.21)`,
          }}
        >
          {rows.slice(0, -1).map((y, i) => {
            const t = ease(f, 53 + i * 6, 16 + 53 + i * 6);
            return (
              <Crop
                key={y}
                file="estimate.png"
                box={[306, y, 770, rows[i + 1] - y]}
                style={{ opacity: t, transform: `translateX(${(1 - t) * 180}px)` }}
              />
            );
          })}
          <div
            style={{
              position: 'absolute',
              left: 40,
              bottom: 40,
              width: 770 * travel(f, 113, 134),
              height: 34,
              background: '#80ffc576',
              mixBlendMode: 'multiply',
            }}
          />
        </div>
        <Glint x={739} y={404} at={128} size={60} color={mint} />
        <Glint x={789} y={391} at={133} size={28} color="#ffcb60" />
      </AbsoluteFill>
    </AbsoluteFill>
  );
}

export function Recap() {
  const f = useCurrentFrame(),
    out = travel(f, 67, 84);
  return (
    <AbsoluteFill style={{ perspective: 2800 }}>
      {[125, 428, 730, 1032].map((x, i) => {
        const dx = i % 2 === 0 ? -1 : 1,
          dy = i < 2 ? -1 : 1;
        const enter = ease(f, 2 + i * 3, 26 + i * 3);
        return (
          <div
            key={i}
            style={{
              ...center,
              boxShadow: shadow,
              borderRadius: 20,
              opacity: 1 - out,
              transform: `translate(${dx * (665 + (1 - enter) * 650 + out * 500)}px,${dy * (416 + Math.sin(f / 19 + i) * 18)}px) rotateZ(${dx * dy * (-16 + 0.1 * f)}deg) rotateY(${-dx * 13}deg) scale(1.65)`,
            }}
          >
            <Crop file="desktop-home.png" box={[x, 702, 283, 227]} style={{ borderRadius: 20 }} />
          </div>
        );
      })}
      <div
        style={{
          ...center,
          fontSize: 132,
          whiteSpace: 'nowrap',
          letterSpacing: -7,
          opacity: 1 - out,
          transform: `scale(${1 + 0.001 * f + 0.2 * out})`,
        }}
      >
        <Words at={3}>Your</Words> <Words at={11}>claim,</Words>{' '}
        <Words at={22} style={gradient}>
          explained.
        </Words>
        <Glint x={1198} y={-8} size={61} at={31} />
      </div>
    </AbsoluteFill>
  );
}
