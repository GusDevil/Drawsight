import React from 'react';
import {AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import L from './layout.json';
import {Background, Bar, Captions, End, FONT, GOLD, Header, INK, PAPER, SOFT, TRACK, enter, fit, lines, sec, type Caption} from './parts';
import {Stage, type Cast, type Gag} from './cast';   // the cast steps back while IRCC's fact is on screen

// Pool moments and Behind the forecast (tools/relatable.py): kinetic type over a drawn icon that changes with each beat,
// then one checked line on a card, then the end card. Shapes, icons and type only: no people, no faces, no footage,
// nothing that looks like IRCC's or the Government of Canada's branding.
export type Beat = {start: number; screen: string; who?: string; mood?: string; pose?: string};   // mood/pose: Pin acts the beat (the arc: worried, thinking, relieved...)   // who: 'pin' or 'person' when the Reel has a cast
export type Props = {
  duration: number;
  label: string;                                   // the series: "Pool moments" or "Behind the forecast"
  motif: string;                                   // the drawing, e.g. "refresh", "bars:tie", "range:miss"
  source: string;
  hook: {big: string; line: string; who?: string}; // on screen from frame 0; *word* in gold
  cast?: Cast;                                     // the recurring cast in place of the drawing (cast.tsx)
  gag?: Gag;                                       // Pin's face (and a sign) while hosting the hook
  beats: Beat[];
  fact: {start: number; screen: string; source: string};
  end: number;
  captions: Caption[];
  endLines: string[];
};

const W = L.right - L.left;
const ART = {top: L.hook.top, height: 330};       // the drawing: y 430-760
const TEXT = {top: 790, bottom: L.hook.bottom};    // the type: y 790-1040
const clamp = {extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const};

// "Refresh *anyway.*" -> words, the starred ones gold (the punchline).
const tokens = (text: string) => text.split(/(\*[^*]+\*)/).filter(Boolean).flatMap((part) => {
  const gold = part.startsWith('*');
  return part.replace(/\*/g, '').split(/\s+/).filter(Boolean).map((w) => ({w, gold}));
});
const bare = (text: string) => text.replace(/\*/g, '');

// Each word drops in on its own, a beat apart, so the line reads like it is being said.
const Kinetic: React.FC<{text: string; room: number; sizes: number[]; delay?: number}> = ({text, room, sizes, delay = 0}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const size = fit(sizes, (s) => lines(bare(text), s) * s * 1.12, room);
  return (
    <div style={{display: 'flex', flexWrap: 'wrap', columnGap: size * 0.26, lineHeight: 1.12, fontSize: size, fontWeight: 700}}>
      {tokens(text).map((t, i) => {
        const p = enter(frame, fps, delay + i * 3);
        return <span key={i} style={{color: t.gold ? GOLD : PAPER, opacity: p, display: 'inline-block',
                                     transform: `translateY(${(1 - p) * 46}px) scale(${0.82 + 0.18 * p})`, transformOrigin: 'left bottom'}}>{t.w}</span>;
      })}
    </div>
  );
};

// ---------- the drawings: each takes the scene (0 hook, 1..n the beats) and frames since that scene began ----------

type Art = {step: number; since: number; frame: number; variant?: string};
const pop = (since: number, delay = 0) => enter(since, 30, delay);

const Refresh: React.FC<Art> = ({step, since}) => {
  const spin = (step + pop(since)) * 360;
  const landed = step >= 3 ? pop(since, 4) : 0;
  return (
    <g>
      <rect x={160} y={20} width={600} height={290} rx={26} fill={TRACK} stroke={SOFT} strokeWidth={4} />
      {[0, 1, 2].map((i) => <circle key={i} cx={200 + i * 30} cy={56} r={9} fill={SOFT} opacity={0.7} />)}
      <g transform={`rotate(${spin} 712 58)`}>
        <path d="M 712 34 A 24 24 0 1 1 690 48" fill="none" stroke={GOLD} strokeWidth={7} strokeLinecap="round" />
        <path d="M 680 36 L 692 52 L 702 34 Z" fill={GOLD} />
      </g>
      {[0, 1, 2, 3].map((i) => (
        <rect key={i} x={200} y={110 + i * 46} height={22} rx={11} fill={landed ? GOLD : SOFT}
              opacity={landed ? 0.35 + 0.65 * landed : 0.3} width={(280 + ((i * 97) % 200)) * (1 + 0.3 * landed)} />
      ))}
    </g>
  );
};

const Score: React.FC<Art> = ({step, since, frame}) => {
  const at = [0.3, 0.42, 0.54, 0.6, 0.6];
  const v = at[Math.min(step, 4) - 1 < 0 ? 0 : Math.min(step, 4) - 1] + (at[Math.min(step, 4)] - at[Math.max(Math.min(step, 4) - 1, 0)]) * pop(since);
  const blink = Math.floor(frame / 15) % 2;
  return (
    <g>
      <rect x={80} y={140} width={760} height={56} rx={28} fill={TRACK} />
      <rect x={80} y={140} width={760 * v} height={56} rx={28} fill={GOLD} />
      <rect x={80 + 760 * v + 12} y={128} width={8} height={80} rx={4} fill={PAPER} opacity={blink} />
      {[0, 1, 2].map((i) => <rect key={i} x={120 + i * 70} y={240} width={48} height={48} rx={10} fill={step > i ? SOFT : TRACK} opacity={0.8} />)}
      {step >= 3 && <text x={460} y={100} fill={GOLD} fontSize={64} fontWeight={700} textAnchor="middle" opacity={pop(since, 6)}>· · ·</text>}
    </g>
  );
};

const Countdown: React.FC<Art> = ({step, since, frame}) => {
  const left = 1 - 0.18 * (step + pop(since)) / 1.5;
  const c = 2 * Math.PI * 120;
  return (
    <g>
      <circle cx={460} cy={165} r={120} fill="none" stroke={TRACK} strokeWidth={26} />
      <circle cx={460} cy={165} r={120} fill="none" stroke={GOLD} strokeWidth={26} strokeLinecap="round"
              strokeDasharray={`${c * Math.max(0.05, left)} ${c}`} transform="rotate(-90 460 165)" />
      <line x1={460} y1={165} x2={460 + 70 * Math.sin(frame / 9)} y2={165 - 70 * Math.cos(frame / 9)} stroke={PAPER} strokeWidth={8} strokeLinecap="round" />
      <circle cx={460} cy={165} r={12} fill={PAPER} />
      {step === 1 && [0, 1, 2, 3, 4].map((i) => (
        <rect key={i} x={160 + i * 140} y={20 + ((frame * 6 + i * 70) % 300)} width={16} height={28} rx={4} fill={i % 2 ? GOLD : SOFT}
              transform={`rotate(${frame * 8 + i * 40} ${168 + i * 140} ${34 + ((frame * 6 + i * 70) % 300)})`} />
      ))}
    </g>
  );
};

const Bubble: React.FC<{x: number; y: number; right: boolean; text: string; p: number}> = ({x, y, right, text, p}) => (
  <g opacity={p} transform={`translate(${x} ${y + (1 - p) * 30}) scale(${0.85 + 0.15 * p})`}>
    <rect x={0} y={0} width={380} height={80} rx={40} fill={right ? GOLD : TRACK} stroke={right ? GOLD : SOFT} strokeWidth={3} />
    <path d={right ? 'M 330 78 L 360 104 L 300 78 Z' : 'M 50 78 L 20 104 L 80 78 Z'} fill={right ? GOLD : TRACK} />
    <text x={190} y={56} fill={right ? INK : PAPER} fontSize={48} fontWeight={700} textAnchor="middle">{text}</text>
  </g>
);

const Chat: React.FC<Art> = ({step, since}) => (
  <g>
    {[0, 1, 2].map((i) => i < Math.max(step, 1) ? (
      <Bubble key={i} x={i % 2 ? 480 : 60} y={i * 108} right={i % 2 === 1} text={i % 2 ? '?' : '· · ·'} p={i === Math.max(step, 1) - 1 ? pop(since) : 1} />
    ) : null)}
  </g>
);

const Calendar: React.FC<Art> = ({step, since, frame}) => {
  const mark = 17, ring = step >= 3 ? pop(since, 4) : 0;
  return (
    <g>
      <rect x={250} y={10} width={420} height={310} rx={24} fill={TRACK} stroke={SOFT} strokeWidth={4} />
      <rect x={250} y={10} width={420} height={70} rx={24} fill={GOLD} />
      <rect x={250} y={50} width={420} height={30} fill={GOLD} />
      {[0, 1].map((i) => <rect key={i} x={340 + i * 220} y={-6} width={20} height={44} rx={10} fill={PAPER} />)}
      {Array.from({length: 28}, (_, i) => {
        const x = 280 + (i % 7) * 52, y = 104 + Math.floor(i / 7) * 52;
        const lit = step >= 1 && step < 3 && i === Math.floor(frame / 4) % 28;
        return <rect key={i} x={x} y={y} width={36} height={36} rx={8} fill={i === mark && ring ? GOLD : lit ? SOFT : '#2C426C'} />;
      })}
      {ring > 0 && <circle cx={280 + (mark % 7) * 52 + 18} cy={104 + Math.floor(mark / 7) * 52 + 18} r={30 + 8 * Math.sin(frame / 5)} fill="none" stroke={GOLD} strokeWidth={6} opacity={ring} />}
      {ring > 0 && <text x={740} y={180} fill={GOLD} fontSize={140} fontWeight={700} opacity={ring}>!</text>}
    </g>
  );
};

const Moon: React.FC<Art> = ({step, frame}) => (
  <g>
    <circle cx={460} cy={160} r={110} fill={GOLD} />
    <circle cx={510} cy={130} r={100} fill={INK} />
    {[[120, 60], [220, 230], [760, 80], [820, 240], [660, 290], [300, 30]].map(([x, y], i) => (
      <circle key={i} cx={x} cy={y} r={7} fill={PAPER} opacity={0.3 + 0.7 * Math.abs(Math.sin(frame / 12 + i))} />
    ))}
    {[0, 1, 2].map((i) => {
      const t = ((frame + i * 25) % 75) / 75;
      return <text key={i} x={600 + 50 * i + 30 * t} y={210 - 170 * t} fill={SOFT} fontSize={44 + 14 * i} fontWeight={700} opacity={(1 - t) * (step >= 1 || i === 0 ? 1 : 0.4)}>z</text>;
    })}
  </g>
);

const Phone: React.FC<Art> = ({step, since}) => (
  <g>
    <rect x={330} y={0} width={260} height={330} rx={38} fill={TRACK} stroke={SOFT} strokeWidth={5} />
    <rect x={420} y={16} width={80} height={10} rx={5} fill={SOFT} />
    {[0, 1, 2].map((i) => i < Math.max(step, 1) ? (
      <g key={i} opacity={i === Math.max(step, 1) - 1 ? pop(since) : 1} transform={`translate(${(i === Math.max(step, 1) - 1 ? 1 - pop(since) : 0) * 80} 0)`}>
        <rect x={350} y={50 + i * 88} width={220} height={74} rx={16} fill={PAPER} opacity={0.92} />
        <circle cx={382} cy={87 + i * 88} r={16} fill={GOLD} />
        <rect x={410} y={70 + i * 88} width={140} height={12} rx={6} fill={SOFT} />
        <rect x={410} y={94 + i * 88} width={100} height={12} rx={6} fill={SOFT} />
      </g>
    ) : null)}
    {step >= 3 && (
      <g opacity={pop(since, 6)} transform={`translate(640 120) scale(${0.6 + 0.4 * pop(since, 6)})`}>
        <circle cx={60} cy={60} r={60} fill={GOLD} />
        <text x={60} y={86} fill={INK} fontSize={80} fontWeight={700} textAnchor="middle">?</text>
      </g>
    )}
  </g>
);

const Cake: React.FC<Art> = ({step, since, frame}) => (
  <g>
    <rect x={300} y={170} width={320} height={140} rx={22} fill={TRACK} stroke={SOFT} strokeWidth={4} />
    <path d="M 300 200 Q 340 230 380 200 T 460 200 T 540 200 T 620 200 L 620 186 Q 620 170 604 170 L 316 170 Q 300 170 300 186 Z" fill={PAPER} />
    {[0, 1, 2].map((i) => (
      <g key={i}>
        <rect x={372 + i * 80} y={100} width={18} height={72} rx={6} fill={i === 1 ? GOLD : SOFT} />
        {step >= 1 && <ellipse cx={381 + i * 80} cy={84} rx={11} ry={18 + 4 * Math.sin(frame / 3 + i)} fill={GOLD} opacity={step === 1 && i === 2 ? pop(since) : 1} />}
      </g>
    ))}
    {step >= 2 && [0, 1, 2, 3].map((i) => <circle key={i} cx={240 + i * 150} cy={40 + (i % 2) * 40} r={8 + 4 * Math.sin(frame / 6 + i)} fill={GOLD} opacity={0.7} />)}
    {step >= 3 && (
      <g opacity={pop(since, 6)}>
        <rect x={690} y={200} width={160} height={30} rx={15} fill={TRACK} />
        <rect x={690} y={200} width={160 * (0.7 - 0.1 * pop(since, 10))} height={30} rx={15} fill={GOLD} />
      </g>
    )}
  </g>
);

const Bars: React.FC<Art> = ({step, since, frame, variant}) => {
  const tie = variant === 'tie';
  const grow = (s: number) => Math.min(1, step >= s ? (step > s ? 1 : pop(since)) : 0) || (s === 0 ? 1 : 0);
  const h1 = 150 * grow(0), h2 = (tie ? 150 : 290) * Math.max(grow(1), step === 0 ? 0.3 : 0);
  return (
    <g>
      <line x1={140} y1={320} x2={780} y2={320} stroke={SOFT} strokeWidth={4} />
      <rect x={260} y={320 - h1} width={140} height={h1} rx={14} fill={SOFT} />
      <rect x={520} y={320 - h2} width={140} height={h2} rx={14} fill={GOLD} transform={!tie && step === 2 ? `translate(0 ${4 * Math.sin(frame)})` : undefined} />
      {tie && step >= 3 && (
        <g opacity={pop(since)}>
          <circle cx={590} cy={90} r={54} fill="none" stroke={PAPER} strokeWidth={8} />
          <line x1={590} y1={90} x2={590} y2={56} stroke={PAPER} strokeWidth={8} strokeLinecap="round" />
          <line x1={590} y1={90} x2={590 + 26 * Math.sin(frame / 8)} y2={90 - 26 * Math.cos(frame / 8)} stroke={GOLD} strokeWidth={8} strokeLinecap="round" />
        </g>
      )}
      {!tie && step >= 3 && <text x={590} y={300} fill={INK} fontSize={34} fontWeight={700} textAnchor="middle" opacity={pop(since)}>NOMINEE</text>}
    </g>
  );
};

const Checklist: React.FC<Art> = ({step, since, frame}) => (
  <g>
    <rect x={220} y={10} width={480} height={310} rx={26} fill={TRACK} stroke={SOFT} strokeWidth={4} />
    {[0, 1, 2].map((i) => {
      const on = step > i, p = step === i + 1 ? pop(since) : on ? 1 : 0;
      return (
        <g key={i}>
          <circle cx={290} cy={80 + i * 90} r={26} fill={on ? GOLD : 'none'} stroke={GOLD} strokeWidth={5} opacity={i === 2 && step >= 3 ? 0.5 + 0.5 * Math.abs(Math.sin(frame / 6)) : 1} />
          {on && i < 2 && <path d={`M 278 ${80 + i * 90} l 9 10 l 17 -20`} fill="none" stroke={INK} strokeWidth={6} strokeLinecap="round" opacity={p} />}
          {on && i === 2 && <text x={290} y={94 + i * 90} fill={INK} fontSize={40} fontWeight={700} textAnchor="middle" opacity={p}>?</text>}
          <rect x={340} y={70 + i * 90} width={300 - i * 50} height={20} rx={10} fill={SOFT} opacity={0.6} />
        </g>
      );
    })}
  </g>
);

const Pipeline: React.FC<Art> = ({step, since, frame}) => (
  <g>
    {[0, 1, 2].map((i) => {
      const on = step > i, p = step === i + 1 ? pop(since) : on ? 1 : 0;
      const x = 30 + i * 300;
      return (
        <g key={i}>
          <rect x={x} y={80} width={240} height={170} rx={24} fill={on ? GOLD : TRACK} stroke={GOLD} strokeWidth={4} opacity={0.35 + 0.65 * Math.max(p, on ? 1 : 0.2 + 0.2 * Math.abs(Math.sin(frame / 10)))} />
          {i === 0 && [0, 1, 2].map((r) => <rect key={r} x={x + 40} y={115 + r * 38} width={160} height={20} rx={10} fill={on ? INK : SOFT} />)}
          {i === 1 && Array.from({length: 12}, (_, k) => <circle key={k} cx={x + 50 + (k % 4) * 46} cy={120 + Math.floor(k / 4) * 44} r={13} fill={on ? INK : SOFT} />)}
          {i === 2 && <path d={`M ${x + 70} 165 l 36 38 l 70 -80`} fill="none" stroke={on ? INK : SOFT} strokeWidth={16} strokeLinecap="round" />}
          {i < 2 && <path d={`M ${x + 248} 165 l 40 0 m -14 -14 l 14 14 l -14 14`} fill="none" stroke={step > i + 1 ? GOLD : SOFT} strokeWidth={6} strokeLinecap="round" />}
        </g>
      );
    })}
  </g>
);

const Range: React.FC<Art> = ({step, since, frame, variant}) => {
  const miss = variant === 'miss';
  const band = [300, 560], fc = 430, actual = miss ? 700 : 340;
  const fcP = step >= 1 ? (step === 1 ? pop(since) : 1) : 0;
  const acP = step >= 2 ? (step === 2 ? pop(since) : 1) : 0;
  return (
    <g>
      <line x1={60} y1={180} x2={860} y2={180} stroke={SOFT} strokeWidth={6} strokeLinecap="round" />
      <rect x={band[0]} y={140} width={band[1] - band[0]} height={80} rx={18} fill={GOLD} opacity={0.28 + (step >= 3 && !miss ? 0.2 * Math.abs(Math.sin(frame / 8)) : 0)} />
      <line x1={fc} y1={120} x2={fc} y2={240} stroke={GOLD} strokeWidth={10} strokeLinecap="round" opacity={fcP} />
      <g opacity={acP} transform={`translate(${interpolate(acP, [0, 1], [fc, actual], clamp)} 0)`}>
        <circle cx={0} cy={180} r={30} fill={PAPER} />
        <circle cx={0} cy={180} r={44} fill="none" stroke={PAPER} strokeWidth={4} opacity={0.5} />
      </g>
      {miss && step >= 3 && (
        <rect x={560} y={130} width={260} height={100} rx={20} fill="none" stroke={GOLD} strokeWidth={5} strokeDasharray="18 12" opacity={pop(since)}
              transform={`translate(${(1 - pop(since)) * -160} 0)`} />
      )}
    </g>
  );
};

const ARTS: Record<string, React.FC<Art>> = {refresh: Refresh, score: Score, countdown: Countdown, chat: Chat, calendar: Calendar, moon: Moon,
  phone: Phone, cake: Cake, bars: Bars, checklist: Checklist, pipeline: Pipeline, range: Range};
export const MOTIFS = Object.keys(ARTS);

const Drawing: React.FC<{motif: string; step: number; since: number}> = ({motif, step, since}) => {
  const frame = useCurrentFrame();
  const [kind, variant] = motif.split(':');
  const Art = ARTS[kind] ?? Refresh;
  const bob = 6 * Math.sin(frame / 20);   // never quite still
  return (
    <svg width={W} height={ART.height} viewBox={`0 0 920 ${ART.height}`} style={{position: 'absolute', left: L.left, top: ART.top + bob, overflow: 'visible'}}>
      <Art step={step} since={since} frame={frame} variant={variant} />
    </svg>
  );
};

const FactCard: React.FC<{text: string; source: string}> = ({text, source}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = enter(frame, fps);
  const size = fit([58, 54, 50, 46, 42, 40, 38, 36], (s) => lines(text, s, W - 70) * s * 1.25, 440);
  return (
    <div style={{position: 'absolute', left: L.left, top: L.hook.top, width: W, height: L.hook.bottom - L.hook.top, display: 'flex', flexDirection: 'column',
                 justifyContent: 'center', opacity: t, transform: `translateY(${(1 - t) * 40}px)`}}>
      <div style={{color: GOLD, fontSize: 36, fontWeight: 700, letterSpacing: 2, marginBottom: 22}}>WORTH CHECKING</div>
      <div style={{display: 'flex'}}>
        <div style={{width: 12, background: GOLD, borderRadius: 6, marginRight: 34, flexShrink: 0, transform: `scaleY(${t})`, transformOrigin: 'top'}} />
        <div style={{color: PAPER, fontSize: size, lineHeight: 1.25}}>{text}</div>
      </div>
      <div style={{color: SOFT, fontSize: 28, marginTop: 30, lineHeight: 1.3}}>{source}</div>
    </div>
  );
};

export const RelatableMoment: React.FC<Props> = (p) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const starts = [0, ...p.beats.map((b) => b.start)];
  const span = (a: number, b: number) => ({from: sec(a, fps), durationInFrames: Math.max(1, sec(b, fps) - sec(a, fps))});
  const now = frame / fps;
  const step = now >= p.fact.start ? -1 : starts.filter((s) => s <= now).length - 1;   // 0 hook, 1..n the beats, -1 the card
  const since = step >= 0 ? frame - sec(starts[step], fps) : 0;
  const line = interpolate(frame, [10, 24], [0, 1], clamp);
  return (
    <AbsoluteFill style={{fontFamily: FONT}}>
      <Background />
      {frame < sec(p.end, fps) && <Header label={p.label} source={p.source} />}
      {step > 0 && !p.cast?.person && !p.beats[step - 1]?.mood && <Drawing motif={p.motif} step={step} since={since} />}
      {(step === 0 || (step > 0 && (p.cast?.person || p.beats[step - 1]?.mood))) && (
        <svg width={W} height={ART.height} viewBox={`0 0 920 ${ART.height}`} style={{position: 'absolute', left: L.left, top: ART.top, overflow: 'visible'}}>
          <Stage cast={p.cast ?? {}} who={step === 0 ? p.hook.who ?? 'pin' : p.beats[step - 1].who ?? 'pin'} since={since} width={920} wave={step === 0 && since < 40} gag={step === 0 ? p.gag : p.beats[step - 1]?.mood ? {mood: p.beats[step - 1].mood, pose: p.beats[step - 1].pose} : undefined} />
        </svg>
      )}
      <Sequence {...span(0, starts[1] ?? p.fact.start)} layout="none">
        <div style={{position: 'absolute', left: L.left, top: TEXT.top, width: W, height: TEXT.bottom - TEXT.top}}>
          <Kinetic text={p.hook.big} room={190} sizes={[96, 88, 80, 72, 64, 56]} />
          <div style={{color: SOFT, fontSize: 40, fontWeight: 700, marginTop: 14, opacity: line}}>{p.hook.line}</div>
        </div>
      </Sequence>
      {p.beats.map((b, i) => (
        <Sequence key={i} {...span(b.start, p.beats[i + 1]?.start ?? p.fact.start)} layout="none">
          <div style={{position: 'absolute', left: L.left, top: TEXT.top, width: W, height: TEXT.bottom - TEXT.top, display: 'flex', alignItems: 'center'}}>
            <Kinetic text={b.screen} room={TEXT.bottom - TEXT.top} sizes={[92, 84, 76, 68, 60, 54, 48]} />
          </div>
        </Sequence>
      ))}
      <Sequence {...span(p.fact.start, p.end)} layout="none"><FactCard text={p.fact.screen} source={p.fact.source} /></Sequence>
      <Sequence from={sec(p.end, fps)} layout="none"><End lines={p.endLines} /></Sequence>
      <div style={{position: 'absolute', left: L.left, top: L.bar.top, width: W}}>
        <Bar chance={1} progress={frame / Math.max(durationInFrames - 1, 1)} width={W} height={L.bar.height} />
      </div>
      <Captions captions={p.captions} />
    </AbsoluteFill>
  );
};

export const sample: Props = {
  duration: 20, label: 'Pool moments', motif: 'refresh', source: 'Source: IRCC · Not immigration advice',
  hook: {big: 'Refresh. Refresh. *Refresh.*', line: 'The Express Entry rounds page, again'},
  beats: [{start: 2.5, screen: 'Nothing new.'}, {start: 4.5, screen: 'Refresh *anyway.*'}, {start: 6.5, screen: 'Then a new round *lands.*'}],
  fact: {start: 9, screen: "Every round on IRCC's page lists its date and time, the lowest score invited, the number of invitations and the tie-breaking rule.",
         source: 'IRCC on canada.ca (rounds of invitations page, checked Dec 29, 2026)'},
  end: 15, captions: [{start: 0, end: 2, text: 'Sample captions'}],
  endLines: ['Source: IRCC on canada.ca. DrawSight is not immigration advice.', 'Not IRCC, not the Government of Canada, and not immigration advice.', 'Narration in this video is AI-generated.'],
};
