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


// each check acted out: a cast member living it in the sky above the party, one key fact in big type
const Vignette: React.FC<{i: number; k: number; frame: number; fps: number}> = ({i, k, frame, fps}) => {
  const pop = spring({frame: k * fps, fps, config: {damping: 13, stiffness: 160}});
  const st = (d: number) => interpolate(k, [d, d + 0.5], [0, 1], {...clamp, easing: ease});
  const T = (x: number, y: number, size: number, text: string, o = 1, color = PAPER, anchor: 'middle' | 'start' = 'middle') =>
    <text x={x} y={y} textAnchor={anchor} fontSize={size} fontWeight={700} fill={color} opacity={o} style={{fontFamily: FONT}}>{text}</text>;
  const panel = <g><rect x={50} y={590} width={980} height={650} rx={40} fill="#0E1640" opacity={0.92} stroke={COLORS[i]} strokeWidth={8} />
    <circle cx={130} cy={660} r={44} fill={COLORS[i]} />{T(130, 680, 54, ITEMS[i].n, 1, INK)}{T(200, 682, 54, ITEMS[i].title, 1, PAPER, 'start')}</g>;
  const body = [
    // 1. language test: Kai at a test desk, headphones on, the result's date and a 2-year span that runs out
    () => <g><Person look={CAST.kai} x={800} y={990} scale={0.42} pose="type" face="determined" frame={frame} />
      <path d="M 755 925 Q 800 860 845 925" stroke={INK} strokeWidth={10} fill="none" /><circle cx={755} cy={930} r={14} fill={INK} /><circle cx={845} cy={930} r={14} fill={INK} />
      <rect x={600} y={1120} width={400} height={24} rx={8} fill="#6B4A33" /><rect x={700} y={1050} width={200} height={70} rx={8} fill="#2E3B66" />
      <g transform="translate(110 800)"><rect width={400} height={34} rx={17} fill="#26305C" /><rect width={400 * st(0.6)} height={34} rx={17} fill={GOLD} />
        {T(0, -20, 36, 'Test result', 1, SOFT, 'start')}{T(400, 80, 40, '2 years', st(0.6), GOLD, 'middle')}</g>
      {T(310, 1000, 52, 'Under 2 years old', st(1.2), PAPER)}{T(310, 1060, 38, 'at profile and at application', st(1.6), SOFT)}</g>,
    // 2. ECA: a diploma, then the assessment stamp thumps down
    () => { const thump = spring({frame: (k - 1.0) * fps, fps, config: {damping: 9, stiffness: 220}});
      return <g><g transform="translate(300 900) rotate(-4)"><rect x={-200} y={-130} width={400} height={260} rx={14} fill="#F7EFD9" stroke="#C9B48A" strokeWidth={6} />
        {T(0, -60, 40, 'Diploma', 1, INK)}<rect x={-140} y={-20} width={280} height={14} rx={7} fill="#D8CBA8" /><rect x={-120} y={20} width={240} height={14} rx={7} fill="#D8CBA8" />
        <g transform={`translate(80 70) scale(${lerp(thump, 2.2, 1)}) rotate(-12)`} opacity={Math.min(1, thump * 2)}><rect x={-120} y={-44} width={240} height={88} rx={10} fill="none" stroke={RED} strokeWidth={8} />{T(0, 16, 42, 'ASSESSED', 1, RED)}</g></g>
        {T(760, 860, 60, 'Under 5 years', st(1.4), PAPER)}{T(760, 930, 40, 'old, at both points', st(1.7), SOFT)}{T(760, 1040, 40, 'Only for education', st(2.1), GOLD)}{T(760, 1090, 40, 'outside Canada', st(2.1), GOLD)}</g>; },
    // 3. profile: Luc's life changes pop up around him, and his profile gets a tick
    () => <g><Person look={CAST.luc} x={540} y={1000} scale={0.45} pose="hold" face="smile" frame={frame} />
      {[['New job', 200, 820, 0.8], ['Married', 540, 760, 1.4], ['A child', 880, 820, 2.0]].map(([w, x, y, d]) =>
        <g key={w as string} transform={`translate(${x} ${y}) scale(${st(d as number)})`}><rect x={-120} y={-44} width={240} height={88} rx={44} fill={PAPER} />{T(0, 14, 40, w as string, 1, INK)}</g>)}
      <g transform={`translate(780 1040) scale(${st(2.8)})`}><circle r={46} fill={GREEN} /><path d="M -20 0 L -4 16 L 22 -16" stroke={PAPER} strokeWidth={10} fill="none" strokeLinecap="round" /></g>
      {T(780, 1130, 36, 'Update your profile', st(2.8), PAPER)}</g>,
    // 4. categories: Daniel at the doors, and a 3-year timeline with 12 months lit
    () => <g><Person look={CAST.daniel} x={220} y={990} scale={0.45} pose="point" face="calm" frame={frame} />
      {[...Array(36)].map((_, m) => <rect key={m} x={380 + (m % 12) * 50} y={800 + Math.floor(m / 12) * 70} width={40} height={50} rx={8}
        fill={m < 12 && st(0.6 + m * 0.08) > 0.5 ? COLORS[3] : '#26305C'} />)}
      {T(680, 780, 36, 'The past 3 years', 1, SOFT)}{T(680, 1090, 56, '12 months, one listed job', st(1.8), PAPER)}{T(680, 1150, 38, "It needn't be continuous", st(2.3), SOFT)}</g>,
    // 5. CRS points: the bars grow: French adds 25 or 50, a nomination adds 600
    () => <g><Person look={CAST.elena} x={200} y={1000} scale={0.42} pose="up" face="joy" frame={frame} />
      {[['French', 50, '+25 or +50', 0.5, '#C77DFF'], ['Nomination', 600, '+600', 1.6, GOLD]].map(([l, v, lab, d, c], j) => {
        const h = Math.max(30, (v as number) * 0.62) * st(d as number);
        return <g key={j}><rect x={420 + j * 300} y={1180 - h} width={200} height={h} rx={14} fill={c as string} />{T(520 + j * 300, 1170 - h - 20, 46, lab as string, st(d as number), PAPER)}{T(520 + j * 300, 1225, 36, l as string, 1, SOFT)}</g>; })}</g>,
    // 6. proof of funds: a savings jar; the CEC stamp says not needed
    () => { const thump = spring({frame: (k - 1.2) * fps, fps, config: {damping: 9, stiffness: 220}});
      return <g><g transform="translate(300 950)"><path d="M -120 -160 L 120 -160 L 140 160 Q 0 200 -140 160 Z" fill="#9FD3C7" opacity={0.85} stroke={PAPER} strokeWidth={6} />
        {[...Array(9)].map((_, c) => <ellipse key={c} cx={-80 + (c % 3) * 80} cy={120 - Math.floor(c / 3) * 50} rx={36} ry={14} fill={GOLD} />)}
        <g transform={`scale(${lerp(thump, 2, 1)}) rotate(-10)`} opacity={Math.min(1, thump * 2)}><rect x={-170} y={-60} width={340} height={110} rx={12} fill="#0E1640" opacity={0.9} stroke={GREEN} strokeWidth={9} />{T(0, -8, 40, 'CEC:', 1, GREEN)}{T(0, 36, 40, 'not needed', 1, GREEN)}</g></g>
        {T(770, 880, 48, 'Most others:', st(2.4), PAPER)}{T(770, 940, 40, "check IRCC's current", st(2.6), GOLD)}{T(770, 990, 40, 'proof of funds table', st(2.6), GOLD)}</g>; },
  ][i];
  return <g transform={`translate(540 900) scale(${0.85 + 0.15 * pop}) translate(-540 -900)`} opacity={pop}>{panel}{body()}</g>;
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
    const secs = sc === 'hook' ? 40 + Math.min(8, Math.floor(lk * 1.5)) : sc === 'party' ? 49 : 51 + Math.max(0, cur) + (cur === 5 ? Math.min(3, Math.floor(Math.max(0, t - items[5].start) / 2)) : 0);
    const clockOn = sc !== 'midnight';
    return (
      <AbsoluteFill style={{transform: `scale(${sc === 'hook' ? interpolate(lk, [0, len('hook')], [1.15, 1.05], clamp) : 1})`, transformOrigin: '540px 900px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Skyline frame={frame} flash={sc === 'midnight' ? 0.6 + 0.4 * Math.sin(lk * 8) : flash} />
          {items.map((_, i) => <Firework key={i} x={[300, 780, 220, 860, 400, 680][i]} y={[620, 560, 700, 640, 560, 600][i]} at={burstAt(i)} t={t} color={COLORS[i]} size={1.2} />)}
          {sc === 'midnight' && [...Array(8)].map((_, i) => <Firework key={`m${i}`} x={120 + i * 120} y={480 + (i % 3) * 110} at={S.midnight.start + i * 0.18} t={t} color={COLORS[i % 6]} size={0.9} />)}
          {clockOn && (
            <g transform={`translate(540 ${sc === 'list' ? 440 : 470}) scale(${sc === 'list' ? 0.8 : 1})`}>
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
          {sc === 'list' && <Pin x={980} y={1320} size={90} mood={flash > 0.3 ? 'wow' : 'happy'} pose="up" mouth={mouth} frame={frame} />}
        </svg>
        {sc === 'list' && cur >= 0 && <AbsoluteFill><svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}><Vignette i={cur} k={t - items[cur].start + 0.35} frame={frame} fps={fps} /></svg></AbsoluteFill>}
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
      {!at('outro') && !at('ask') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={at('list') ? 1290 : 1340} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const countdownSample: EpProps = {duration: 6, scenes: {hook: sp(0, 1), party: sp(1, 2), list: sp(2, 3), midnight: sp(3, 4), ask: sp(4, 5), outro: sp(5, 6)},
  mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice']};
