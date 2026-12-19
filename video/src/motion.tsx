import type { CSSProperties, ReactNode } from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';

export const ink = '#073d35';
export const green = '#00845d';
export const mint = '#93ffd2';
export const center: CSSProperties = {
  position: 'absolute',
  left: '50%',
  top: '50%',
  translate: '-50% -50%',
};
export const shadow = '0 48px 88px -32px #00583c42, 0 12px 24px -12px #07564425';
export const linear = (f: number, a: number, b: number) => Math.min(1, Math.max(0, (f - a) / (b - a)));
export const ease = (f: number, a: number, b: number) => 1 - (1 - linear(f, a, b)) ** 4;
export const travel = (f: number, a: number, b: number) => {
  const t = linear(f, a, b);
  return t * t * t * (10 + t * (-15 + 6 * t));
};
export const pop = (f: number, a: number, d = 18) => {
  const t = linear(f, a, a + d) - 1;
  return 1 + 2.45 * t ** 3 + 1.45 * t ** 2;
};
export const gradient: CSSProperties = {
  background: 'linear-gradient(105deg,#006e57,#00b77b 80%,#16be89)',
  color: 'transparent',
  backgroundClip: 'text',
  paddingRight: 5,
};

export function Picture({ file, style }: { file: string; style?: CSSProperties }) {
  return <Img src={staticFile(file)} style={{ display: 'block', ...style }} />;
}

// Crops use the original screenshot's pixel coordinates, before the camera transform.
export function Crop({
  file,
  box,
  style,
}: {
  file: string;
  box: [number, number, number, number];
  style?: CSSProperties;
}) {
  const [x, y, width, height] = box;
  return (
    <div style={{ position: 'relative', width, height, overflow: 'hidden', ...style }}>
      <Picture
        file={file}
        style={{
          position: 'absolute',
          left: -x,
          top: -y,
          width: file.startsWith('mobile') ? 390 : 1440,
        }}
      />
    </div>
  );
}

export function Words({
  at,
  children,
  style,
}: {
  at: number;
  children: ReactNode;
  style?: CSSProperties;
}) {
  const f = useCurrentFrame(),
    t = ease(f, at, at + 16);
  return (
    <span
      style={{
        display: 'inline-block',
        opacity: linear(f, at, at + 7),
        transform: `translateY(${(1 - t) * 74}px) scale(${0.92 + 0.08 * t})`,
        filter: t < 0.98 ? `blur(${9 * (1 - t)}px)` : undefined,
        ...style,
      }}
    >
      {children}
    </span>
  );
}

export function Pointer({
  x,
  y,
  arrive,
  click,
}: {
  x: number;
  y: number;
  arrive: number;
  click: number;
}) {
  const f = useCurrentFrame();
  const move = travel(f, arrive, click - 3),
    down = travel(f, click - 4, click) - travel(f, click, click + 5);
  const pulse = ease(f, click, click + 17);
  return (
    <div
      style={{
        position: 'absolute',
        left: x + 330 * (1 - move),
        top: y + 235 * (1 - move) - 63 * Math.sin(Math.PI * move),
        opacity: linear(f, arrive, arrive + 6) * (1 - linear(f, click + 6, click + 14)),
        transform: `scale(${1 - 0.27 * down})`,
      }}
    >
      <div
        style={{
          ...center,
          width: 150,
          height: 150,
          borderRadius: '50%',
          border: '5px solid #39e6a6',
          opacity: 1 - pulse,
          transform: `scale(${pulse})`,
        }}
      />
      <svg
        viewBox="0 0 60 70"
        width={70}
        height={82}
        style={{ position: 'absolute', left: -7, top: -6, filter: 'drop-shadow(0 6px 6px #002b2b42)' }}
      >
        <path
          d="M6 5L53 34L32 38L43 59L32 65L21 43L6 57Z"
          fill={ink}
          stroke="white"
          strokeLinejoin="round"
          strokeWidth="4"
        />
      </svg>
    </div>
  );
}

export function Glint({
  x,
  y,
  size,
  at,
  color = green,
}: {
  x: number;
  y: number;
  size: number;
  at: number;
  color?: string;
}) {
  const f = useCurrentFrame(),
    s = pop(f, at, 15);
  return (
    <svg
      viewBox="0 0 100 100"
      width={size}
      height={size}
      style={{
        position: 'absolute',
        left: x,
        top: y,
        transform: `scale(${s}) rotate(${(s - 1) * 95 + Math.sin(f / 12) * 9}deg)`,
      }}
    >
      <path d="M50 0Q55 45 100 50Q55 55 50 100Q45 55 0 50Q45 45 50 0" fill={color} />
    </svg>
  );
}

// A sweeping pair of curves echoes the road on the shield.
export function Road({ dark = false }: { dark?: boolean }) {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill
      style={{
        overflow: 'hidden',
        background: dark
          ? 'radial-gradient(ellipse at 75% 65%,#0a6655,#033e36 55%,#022c28)'
          : 'radial-gradient(ellipse at 50% 52%,#ffffff 16%,#f7fcf9 66%,#e8f8f1)',
      }}
    >
      <svg
        width="1920"
        height="1080"
        style={{ position: 'absolute', opacity: dark ? 0.22 : 0.52 }}
        fill="none"
      >
        {[-1, 1].map((side) => (
          <g key={side} transform={side < 0 ? 'rotate(180 960 540)' : undefined}>
            {[0, 1, 2, 3].map((i) => (
              <path
                key={i}
                d="M 240 1310 C 480 800 1750 1370 2040 430"
                transform={`translate(${i * 35} ${i * 33 + Math.sin(f / 48) * 16})`}
                stroke={dark ? '#65d2ac' : '#9cdcc1'}
                strokeWidth={i === 1 ? 4 : 2}
                opacity={1 - i * 0.12}
                strokeDasharray={i === 1 ? '28 36' : undefined}
                strokeDashoffset={-f * 1.6}
              />
            ))}
          </g>
        ))}
      </svg>
    </AbsoluteFill>
  );
}

export function Lockup({ at = 0 }: { at?: number }) {
  const f = useCurrentFrame(),
    slide = travel(f, at + 5, at + 21);
  return (
    <div
      style={{
        ...center,
        display: 'flex',
        alignItems: 'center',
        width: 1140,
        height: 260,
        transform: `translateX(${(1 - slide) * 189}px) scale(${0.75 + 0.25 * pop(f, at)})`,
        opacity: linear(f, at, at + 6),
      }}
    >
      <Picture file="lanesure.svg" style={{ width: 756 }} />
      <div
        style={{
          fontSize: 105,
          fontWeight: 500,
          letterSpacing: -6,
          whiteSpace: 'nowrap',
          marginLeft: -8,
          marginTop: 6,
          opacity: slide,
          clipPath: `inset(0 ${100 - slide * 100}% 0 0)`,
        }}
      >
        AI Assist
      </div>
    </div>
  );
}
