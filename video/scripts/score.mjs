// Original 16-bar cue, 120 BPM. All sounds are oscillators or seeded noise.
import { writeFileSync } from 'node:fs';
const rate = 48000,
  length = 32 * rate,
  tau = Math.PI * 2;
const L = new Float64Array(length),
  R = new Float64Array(length);
let seed = 2301;
function noise() {
  seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
  return seed / 2147483648 - 1;
}
const hz = (m) => 440 * 2 ** ((m - 69) / 12);
const sin = (x) => Math.sin(tau * x);
function mix(start, dur, pan, amp, voice) {
  const offset = Math.round(start * rate);
  const left = amp * Math.sqrt(0.5 - pan * 0.5),
    right = amp * Math.sqrt(0.5 + pan * 0.5);
  for (let i = 0; i < dur * rate && i + offset < length; i++) {
    const t = i / rate;
    const v = voice(t) * Math.min(1, (dur - t) * 140);
    if (offset + i >= 0) {
      L[offset + i] += v * left;
      R[offset + i] += v * right;
    }
  }
}

function kick(at, amp = 1) {
  mix(
    at,
    0.4,
    0,
    amp,
    (t) =>
      Math.tanh(1.68 * sin(50 * t + 2.4 * (1 - Math.exp(-46 * t)))) * Math.exp(-11 * t) +
      noise() * 0.24 * Math.exp(-420 * t),
  );
}
function clap(at, amp) {
  let lp = 0;
  mix(at, 0.23, 0, amp, (t) => {
    lp += 0.41 * (noise() - lp);
    return (
      lp * Math.exp(-16 * t) * (0.5 + 0.5 * Math.exp(-200 * (t % 0.012))) +
      sin(197 * t) * 0.22 * Math.exp(-38 * t)
    );
  });
  for (let j = 0; j < 3; j++) {
    let last = 0;
    mix(at + j * 0.009, 0.14, j * 0.46 - 0.5, 0.27 * amp, (t) => {
      const n = noise(),
        v = n - last;
      last = n;
      return v * Math.exp(-t * (j === 2 ? 26 : 160));
    });
  }
}
function hat(at, amp, open = false) {
  let last = 0;
  mix(at, 0.23, noise() * 0.49, amp, (t) => {
    const n = noise(),
      v = n - last;
    last = n;
    return (v + 0.24 * sin(7100 * t) * sin(2123 * t)) * Math.exp(-(open ? 20 : 85) * t);
  });
}

function bass(at, note, dur, amp) {
  const f = hz(note);
  mix(at, dur, 0, amp, (t) => {
    const phase = f * t + 0.095 * (1 - Math.exp(-71 * t));
    return (
      Math.tanh(
        1.38 * sin(phase) +
          (0.32 + 0.48 * Math.exp(-24 * t)) * sin(phase * 2) +
          0.32 * Math.exp(-13 * t) * sin(phase * 3),
      ) *
      Math.exp(-2.6 * t) *
      Math.min(1, t * 160, (dur - t) * 26)
    );
  });
}

function keys(at, chord, dur, amp) {
  chord.forEach((note, i) => {
    const f = hz(note);
    mix(at + i * 0.007, dur, i * 0.29 - 0.53, amp, (t) => {
      const p = f * t,
        e = Math.exp((-3.3 * t) / dur);
      return (
        (sin(p + 0.16 * e * sin(p * 2)) + 0.44 * sin(p * 1.004) + 0.21 * sin(2 * p)) *
        e *
        Math.min(1, t * 92)
      );
    });
  });
}
function bell(at, n, amp) {
  const f = hz(n);
  for (let i = 0; i < 3; i++)
    mix(
      at + i * 0.375,
      1.16,
      [0.08, -0.57, 0.62][i],
      amp * [1, 0.24, 0.1][i],
      (t) =>
        (sin(f * t + 0.08 * sin(2 * f * t) * Math.exp(-9 * t)) +
          0.22 * sin(2.002 * f * t) +
          0.12 * sin(3.01 * f * t) * Math.exp(-8 * t)) *
        Math.exp(-5.3 * t) *
        Math.min(1, t * 210),
    );
}

const changes = [
  [29, [56, 60, 63, 67]], // Fm9
  [37, [53, 56, 60, 63]], // Dbmaj9
  [32, [55, 60, 63, 70]], // Abmaj9
  [39, [55, 58, 61, 65]], // Eb9
];
const lead = [
  [0, 72],
  [0.5, 75],
  [1, 77],
  [1.75, 80],
  [3, 79],
  [3.5, 75],
  [4, 77],
  [5.5, 72],
  [6.25, 68],
  [7, 70],
];
for (let bar = 0; bar < 16; bar++) {
  const start = bar * 2,
    [root, chord] = changes[bar % 4];
  const stop = bar === 14 || bar === 15;
  if (stop) continue;
  const sparse = bar === 0 || bar === 8 || bar === 9;
  const gain = sparse ? 0.7 : 1;
  for (const b of [0, 1, 2, 3]) {
    const t = start + b * 0.5;
    if (!sparse || b % 2 === 0) kick(t, 0.82 * gain);
    if (b % 2) clap(t, 0.96 * gain);
    hat(t + 0.25, 0.165 * gain, b === 3);
    if (bar > 1 && !sparse) {
      hat(t + 0.135, 0.072);
      hat(t + 0.389, 0.063);
    }
  }
  for (const [beat, offset, duration] of [
    [0, 0, 0.36],
    [0.75, 12, 0.11],
    [1.5, 7, 0.17],
    [2, 0, 0.22],
    [2.75, 12, 0.13],
    [3.5, 7, 0.15],
    [3.75, 12, 0.11],
  ]) {
    if (sparse && beat % 1) continue;
    bass(start + beat * 0.5, root + offset, duration, 0.59 * gain);
  }
  keys(start + 0.018, chord, sparse ? 1.72 : 1.03, 0.105);
  keys(start + 0.755, chord, 0.29, 0.086);
  keys(start + 1.245, chord, 0.62, 0.114);
  if (!sparse) keys(start + 1.755, chord, 0.19, 0.077);
  if (bar % 2 === 0)
    for (const [beat, n] of lead) {
      if (bar === 8 && beat > 3) break;
      const pitch = bar % 4 === 2 && beat >= 4 ? n - 2 : n;
      bell(start + beat * 0.5, pitch, bar === 0 || bar === 12 ? 0.25 : 0.157);
    }
}
kick(28, 0.6);
keys(28, changes[2][1], 3.9, 0.135);
bass(28, 32, 1.3, 0.42);
for (const [i, n] of [68, 75, 79, 82, 84].entries()) bell(28.4 + i * 0.154, n, 0.235);

// Transitions land on the corresponding Remotion frames.
function sweep(frame, d = 0.48) {
  let lp = 0,
    smooth = 0;
  mix(frame / 30 - d * 0.62, d, 0.17, 0.38, (t) => {
    const e = Math.sin((Math.PI * t) / d) ** 3;
    lp += (noise() - lp) * (0.036 + 0.14 * e);
    smooth += (lp - smooth) * 0.023;
    return e * (lp - smooth + 0.12 * sin(180 * t + 420 * t * t));
  });
}
for (const frame of [16, 58, 120, 175, 208, 304, 355, 390, 475, 505, 582, 628, 774, 852]) sweep(frame);
for (const frame of [196, 379, 496]) {
  const at = frame / 30;
  mix(at, 0.085, 0, 0.52, (t) => (sin(1330 * t) + 0.62 * noise()) * Math.exp(-95 * t));
  mix(at + 0.048, 0.08, 0, 0.34, (t) => (sin(1720 * t) + 0.44 * noise()) * Math.exp(-112 * t));
}
for (const frame of [28, 224, 395, 428, 625, 799]) {
  mix(frame / 30, 0.15, 0.14, 0.27, (t) => sin(360 * t + 1250 * t * t) * Math.exp(-31 * t));
}
for (let i = 0; i < 10; i++) {
  mix((630 + i * 6) / 30, 0.06, 0.24, 0.114, (t) => sin((920 + 110 * i) * t) * Math.exp(-100 * t));
}
bell(706 / 30, 80, 0.23);
bell(710 / 30, 84, 0.21);

// Stereo 16-bit PCM master, soft saturation and a short tail fade.
const wav = Buffer.alloc(44 + length * 4);
wav.write('RIFF');
wav.writeUInt32LE(wav.length - 8, 4);
wav.write('WAVEfmt ', 8);
wav.writeUInt32LE(16, 16);
wav.writeUInt16LE(1, 20);
wav.writeUInt16LE(2, 22);
wav.writeUInt32LE(rate, 24);
wav.writeUInt32LE(rate * 4, 28);
wav.writeUInt16LE(4, 32);
wav.writeUInt16LE(16, 34);
wav.write('data', 36);
wav.writeUInt32LE(length * 4, 40);
for (let i = 0; i < length; i++) {
  const level = 27300 * Math.min(1, (length - i) / (rate * 0.68));
  wav.writeInt16LE(level * Math.tanh(L[i] * 1.1), 44 + 4 * i);
  wav.writeInt16LE(level * Math.tanh(R[i] * 1.1), 46 + 4 * i);
}
writeFileSync('public/score.wav', wav);
