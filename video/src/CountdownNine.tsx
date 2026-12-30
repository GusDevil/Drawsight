import React from 'react';
import {AbsoluteFill, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BLUE, BrandBug, CAST, Captions, ExampleTag, GREEN, H, Outro, Person, Pin, Pop, RED, W, clamp, ease, lerp, setShapes, within} from './kit';
import type {EpProps} from './LetterNine';

// "Countdown to 2027" (tools/episodes.py: countdown): the cast's rooftop New Year's Eve party; six checks before IRCC's first round of
// 2027 burst out as fireworks, each with one clear line (queue item "New Year Express Entry checklist", checked Dec 29, 2026).
const ITEMS = [
  {n: '1', title: 'Language test', line: 'Under 2 years old, at profile and at application'},
  {n: '2', title: 'ECA', line: 'Under 5 years old, for education outside Canada'},
  {n: '3', title: 'Your profile', line: 'Update it when life changes: a job, a marriage, a child'},
  {n: '4', title: 'Categories', line: '12 months in one listed job, in the past 3 years'},
  {n: '5', title: 'CRS points', line: 'French adds 25 or 50 · A nomination adds 600'},
  {n: '6', title: 'Proof of funds', line: 'Not for the CEC · Most others: check IRCC\'s table'},
];
const COLORS = [GOLD, RED, GREEN, BLUE, '#C77DFF', PAPER];

export const Skyline: React.FC<{frame: number; flash?: number}> = ({frame, flash = 0}) => (
  <g>
    <defs><linearGradient id="nsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#060B24" /><stop offset="1" stopColor="#1E2A60" /></linearGradient></defs>
    <rect width={W} height={H} fill="url(#nsky)" />
    <rect width={W} height={H} fill="#FFE7B0" opacity={flash * 0.18} />
    {[...Array(40)].map((_, i) => <circle key={i} cx={random(`ns${i}`) * W} cy={200 + random(`nt${i}`) * 700} r={1.5 + random(`nr${i}`) * 2} fill={PAPER} opacity={0.4 + 0.4 * Math.sin(frame / 20 + i)} />)}
    {[...Array(12)].map((_, i) => { const w = 70 + random(`bw${i}`) * 60, h = 260 + random(`bh${i}`) * 420, x = i * 92 - 20;
      return <g key={i}><rect x={x} y={1260 - h} width={w} height={h} fill="#0A1030" />
        {[...Array(Math.floor(h / 50))].map((_, j) => [0, 1].map((c) => random(`win${i}-${j}-${c}`) > 0.55 &&
          <rect key={`${j}-${c}`} x={x + 14 + c * (w / 2 - 6)} y={1260 - h + 20 + j * 50} width={16} height={22} fill="#FFD58A" opacity={0.75} />))}</g>; })}
    {/* the rooftop and its string lights */}
    <rect x={0} y={1260} width={W} height={660} fill="#262038" />
    <rect x={0} y={1250} width={W} height={20} fill="#3A3050" />
    <path d="M 0 1120 Q 270 1190 540 1130 Q 810 1190 1080 1120" stroke="#5A5070" strokeWidth={3} fill="none" />
    {[...Array(16)].map((_, i) => { const x = i * 72, y = 1120 + Math.sin((i / 15) * Math.PI * 2) * 30 + 28;
      return <circle key={i} cx={x} cy={y} r={9} fill={COLORS[i % 5]} opacity={0.6 + 0.4 * Math.sin(frame / 6 + i)} />; })}
  </g>
);

// a firework: the shell rises from (x, 1250) to (x, y), then bursts
export const Firework: React.FC<{x: number; y: number; at: number; t: number; color: string; size?: number}> = ({x, y, at, t, color, size = 1}) => {
  const q = t - at;
  if (q < 0 || q > 2.4) return null;
  const rise = Math.min(1, q / 0.45);
  if (q < 0.45) return <g><line x1={x} y1={1250 - (1250 - y) * rise + 60} x2={x} y2={1250 - (1250 - y) * rise} stroke={color} strokeWidth={5} opacity={0.8} /></g>;
  const b = q - 0.45;
  return (<g>{[...Array(40)].map((_, i) => {
    const a = (i / 40) * Math.PI * 2, r = (180 + random(`fr${i}${x}`) * 120) * size * (1 - Math.exp(-b * 3.5));
    return <circle key={i} cx={x + Math.cos(a) * r} cy={y + Math.sin(a) * r + b * b * 60} r={6 * size} fill={color} opacity={Math.max(0, 1 - b / 1.9)} />;
  })}<circle cx={x} cy={y} r={80 * size * Math.max(0, 1 - b * 4)} fill="#FFFFFF" opacity={0.7} /></g>);
};

export const CountdownNine: React.FC<EpProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const mouth = p.speaking.some(([a, b]) => t >= a && t < b) ? p.mouth[frame] ?? 0 : 0;
  const k = (s: string) => t - S[s].start, len = (s: string) => S[s].end - S[s].start, at = (s: string) => within(t, S[s]);
  const items = p.lines.filter((l) => l.scene === 'list');
  const cur = items.reduce((n, l, i) => (t >= l.start - 0.35 ? i : n), -1);
  const crowd = ['luc', 'rosa', 'aminata', 'elena', 'amara'] as const;

  // the party: the cast on the rooftop; they cheer on each burst
  const party = (cheer: number, focus?: number) => (
    <g>
      {crowd.map((c, i) => <Person key={c} look={CAST[c]} x={120 + i * 210} y={1560 + (i % 2) * 30} scale={0.5} pose={cheer > 0.5 ? 'up' : i === focus ? 'hold' : 'rest'} face={cheer > 0.5 ? 'smile' : 'calm'} frame={frame + i * 7} />)}
    </g>
  );

  const scene = () => {
    const sc = ['hook', 'party', 'list', 'midnight'].find(at) ?? 'hook';
    const lk = k(sc);
    const burstAt = (i: number) => (items[i]?.start ?? 999) - 0.8;
    const lastBurst = Math.max(...items.map((_, i) => burstAt(i)).filter((x) => x <= t), -9);
    const flash = interpolate(t - lastBurst - 0.45, [0, 0.1, 0.5], [0, 1, 0], clamp);
    const cheer = sc === 'midnight' ? 1 : flash;
    const secs = sc === 'hook' ? 54 + Math.floor(lk * 1.2) : sc === 'party' ? 56 : 57;
    const clockOn = sc !== 'midnight';
    return (
      <AbsoluteFill style={{transform: `scale(${sc === 'hook' ? interpolate(lk, [0, len('hook')], [1.15, 1.05], clamp) : 1})`, transformOrigin: '540px 900px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Skyline frame={frame} flash={sc === 'midnight' ? 0.6 + 0.4 * Math.sin(lk * 8) : flash} />
          {items.map((_, i) => <Firework key={i} x={[300, 780, 220, 860, 400, 680][i]} y={[620, 560, 700, 640, 560, 600][i]} at={burstAt(i)} t={t} color={COLORS[i]} size={1.2} />)}
          {sc === 'midnight' && [...Array(8)].map((_, i) => <Firework key={`m${i}`} x={120 + i * 120} y={480 + (i % 3) * 110} at={S.midnight.start + i * 0.18} t={t} color={COLORS[i % 6]} size={0.9} />)}
          {clockOn && (
            <g transform="translate(540 470)">
              <rect x={-250} y={-80} width={500} height={160} rx={24} fill="#0A1030" stroke={GOLD} strokeWidth={6} />
              <text x={0} y={40} textAnchor="middle" fontSize={110} fontWeight={700} fill={sc === 'hook' && secs % 2 ? GOLD : PAPER} style={{fontFamily: FONT, fontVariantNumeric: 'tabular-nums'}}>11:59:{secs}</text>
            </g>
          )}
          {sc === 'hook' && (() => { const fuse = interpolate(lk, [0, len('hook')], [0, 1], clamp);
            return <g><path d={`M 160 1250 Q 300 ${1150} ${160 + 760 * fuse} ${1240 - 60 * Math.sin(fuse * 3)}`} stroke="#B9A888" strokeWidth={6} fill="none" />
              <circle cx={160 + 760 * fuse} cy={1240 - 60 * Math.sin(fuse * 3)} r={14 + 6 * Math.sin(lk * 30)} fill={GOLD} /></g>; })()}
          {party(cheer, sc === 'party' ? 0 : undefined)}
          {sc === 'party' && <g><Pin x={250} y={1300} size={110} mood="wow" pose="point" mouth={mouth} frame={frame} />
            <g transform={`translate(160 ${1430 + Math.sin(lk * 10) * 6})`}><rect x={-30} y={-50} width={60} height={100} rx={12} fill="#9DB8FF" /></g></g>}
          {sc === 'list' && <Pin x={960} y={1300} size={100} mood={flash > 0.3 ? 'wow' : 'happy'} pose="up" mouth={mouth} frame={frame} />}
        </svg>
        {sc === 'list' && cur >= 0 && (() => {
          const it = ITEMS[cur], pop = spring({frame: (t - items[cur].start + 0.35) * fps, fps, config: {damping: 12, stiffness: 170}});
          return (
            <div style={{position: 'absolute', left: 80, width: 920, top: 640, transform: `scale(${0.85 + 0.15 * pop})`, opacity: pop, fontFamily: FONT,
              background: 'rgba(255,253,247,0.96)', borderRadius: 30, padding: '28px 34px', boxShadow: '0 20px 60px rgba(0,0,0,0.45)', borderTop: `12px solid ${COLORS[cur]}`}}>
              <div style={{display: 'flex', alignItems: 'center', gap: 24}}>
                <div style={{width: 96, height: 96, borderRadius: 48, background: INK, color: GOLD, fontSize: 60, fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{it.n}</div>
                <div style={{fontSize: 64, fontWeight: 700, color: INK}}>{it.title}</div>
              </div>
              <div style={{fontSize: 44, color: '#2B3550', marginTop: 18, lineHeight: 1.25}}>{it.line}</div>
            </div>
          );
        })()}
        {sc === 'list' && <div style={{position: 'absolute', left: 80, width: 920, top: 1000, display: 'flex', justifyContent: 'center', gap: 14}}>
          {ITEMS.map((_, i) => <div key={i} style={{width: 46, height: 46, borderRadius: 23, background: i <= cur ? COLORS[i] : 'rgba(255,255,255,0.18)', border: '3px solid rgba(255,255,255,0.5)'}} />)}
        </div>}
        {sc === 'midnight' && <Pop words={['2027']} k={lk} fps={fps} top={560} size={260} gold={[0]} delay={0.1} />}
        {sc === 'hook' && <Pop words={['6', 'checks', 'before', '2027']} k={lk} fps={fps} top={680} size={110} gold={[0, 3]} delay={0.4} />}
      </AbsoluteFill>
    );
  };

  const end = p.duration - t;
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {!at('ask') && !at('outro') && scene()}
      {at('party') && <AbsoluteFill><svg width={W} height={H}><ExampleTag name="the cast" x={90} y={1290} /></svg></AbsoluteFill>}
      {at('ask') && <AskScene k={k('ask')} frame={frame} fps={fps} text="Which one are you fixing first?" sub="Comment the number" mouth={mouth} />}
      {at('outro') && <Outro k={k('outro')} end={end} frame={frame} fps={fps} mouth={mouth} follow="Follow, and start 2027 with every round as soon as it's posted." legal={p.legal} />}
      {!at('outro') && <BrandBug />}
      {!at('outro') && !at('ask') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={at('list') ? 1100 : 1340} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const countdownSample: EpProps = {duration: 6, scenes: {hook: sp(0, 1), party: sp(1, 2), list: sp(2, 3), midnight: sp(3, 4), ask: sp(4, 5), outro: sp(5, 6)},
  mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice']};
