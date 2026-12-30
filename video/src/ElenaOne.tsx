import React from 'react';
import {AbsoluteFill, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BrandBug, CAST, Captions, ExampleTag, H, Outro, Person, Pin, Pop, W, clamp, ease, lerp, setShapes, within} from './kit';
import type {EpProps} from './LetterNine';

// "Meet Elena. CRS 414." (tools/episodes.py: elena): a classroom chalkboard builds her score from IRCC's CRS tables, then the
// what-if, with the maths written out: 414 + 12 (French as a second language) + 50 (French with English) = 476.
const CHALK = '#F4F1E8';
const chalk = {fontFamily: '"Comic Sans MS", "Chalkboard SE", ' + FONT, fill: CHALK} as const;

// text that appears as if written, left to right, with a chalk tip at the edge
export const Write: React.FC<{x: number; y: number; size: number; text: string; p: number; anchor?: 'start' | 'middle'; color?: string; bold?: boolean}> = ({x, y, size, text, p, anchor = 'start', color = CHALK, bold = true}) => {
  const w = text.length * size * 0.56, x0 = anchor === 'middle' ? x - w / 2 : x;
  const id = `w${Math.round(x)}${Math.round(y)}${text.length}`;
  return (<g>
    <defs><clipPath id={id}><rect x={x0 - 10} y={y - size} width={(w + 20) * Math.max(0, Math.min(1, p))} height={size * 1.4} /></clipPath></defs>
    <text x={x} y={y} textAnchor={anchor} fontSize={size} fontWeight={bold ? 700 : 400} style={chalk} fill={color} clipPath={`url(#${id})`}>{text}</text>
    {p > 0 && p < 1 && <circle cx={x0 + w * p} cy={y - size * 0.3} r={7} fill={CHALK} />}
  </g>);
};

export const Classroom: React.FC<{frame: number; shake?: number}> = ({frame, shake = 0}) => (
  <g transform={`translate(${shake} 0)`}>
    <defs><linearGradient id="cw" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#E9D9B8" /><stop offset="1" stopColor="#CDB892" /></linearGradient></defs>
    <rect width={W} height={H} fill="url(#cw)" />
    <rect x={0} y={1480} width={W} height={440} fill="#8A6A4A" />
    {/* the wall clock */}
    <g transform="translate(900 300)"><circle r={60} fill={PAPER} stroke="#5A4636" strokeWidth={8} />
      <line x1={0} y1={0} x2={0} y2={-40} stroke={INK} strokeWidth={6} transform={`rotate(${frame * 0.5})`} /><line x1={0} y1={0} x2={28} y2={0} stroke={INK} strokeWidth={6} /></g>
    {/* the chalkboard */}
    <rect x={40} y={400} width={1000} height={760} rx={18} fill="#6B4A33" />
    <rect x={64} y={424} width={952} height={712} rx={10} fill="#24493B" />
    {[...Array(10)].map((_, i) => <ellipse key={i} cx={120 + random(`sm${i}`) * 840} cy={470 + random(`sn${i}`) * 620} rx={60 + random(`so${i}`) * 90} ry={18} fill="#FFFFFF" opacity={0.035} />)}
    <rect x={64} y={1136} width={952} height={24} fill="#6B4A33" /><rect x={300} y={1124} width={70} height={14} rx={6} fill={CHALK} />
    {/* desks */}
    {[0, 1, 2].map((i) => <g key={i}><rect x={60 + i * 340} y={1560} width={280} height={40} rx={8} fill="#B88A5A" /><rect x={90 + i * 340} y={1600} width={20} height={200} fill="#6B4A33" /><rect x={290 + i * 340} y={1600} width={20} height={200} fill="#6B4A33" /></g>)}
  </g>
);

export const ElenaOne: React.FC<EpProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const mouth = p.speaking.some(([a, b]) => t >= a && t < b) ? p.mouth[frame] ?? 0 : 0;
  const k = (s: string) => t - S[s].start, len = (s: string) => S[s].end - S[s].start, at = (s: string) => within(t, S[s]);
  const ls = (s: string) => p.lines.filter((l) => l.scene === s);
  const prog = (a: number, d = 0.7) => interpolate(t, [a, a + d], [0, 1], clamp);

  const scene = (s: string) => {
    const lk = k(s);
    const bell = s === 'category' && lk < 0.5 ? Math.sin(lk * 90) * 12 * (0.5 - lk) : 0;
    const zoom = s === 'hook' ? interpolate(lk, [0, len('hook')], [1.25, 1.1], {...clamp, easing: ease}) : interpolate(lk, [0, len(s)], [1.0, 1.06], clamp);
    const turn = s === 'hook' ? lk < 0.7 : false;
    return (
      <AbsoluteFill style={{transform: `scale(${zoom})`, transformOrigin: '540px 760px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Classroom frame={frame} shake={bell} />
          {s === 'hook' && <Write x={540} y={900} size={300} text="414" p={prog(S.hook.start + 0.05, 0.9)} anchor="middle" />}
          {s === 'meet' && (() => {
            const rows = ['Teacher, age 39, single', "Master's degree", 'English: CLB 9 in all 4', '5 years of work abroad'];
            return <g><Write x={110} y={530} size={56} text="Elena · CRS 414" p={prog(S.meet.start, 0.6)} color={GOLD} />
              {rows.map((r, i) => <Write key={r} x={130} y={640 + i * 100} size={52} text={`· ${r}`} p={prog(S.meet.start + 0.9 + i * (len('meet') - 1.6) / 4, 0.8)} />)}</g>;
          })()}
          {s === 'blocks' && (() => {
            const l2 = ls('blocks')[1]?.start ?? S.blocks.start + 3;
            const join = 0;   // the blocks stay apart: a + between them, the total under them
            return <g>
              <g transform={`translate(${lerp(join, 0, 150)} 0)`} opacity={prog(S.blocks.start + 0.2, 0.4)}>
                <rect x={100} y={520} width={360} height={260} rx={14} fill="none" stroke={CHALK} strokeWidth={6} strokeDasharray="14 8" />
                <Write x={280} y={620} size={52} text="Core" p={prog(S.blocks.start + 0.2)} anchor="middle" />
                <Write x={280} y={730} size={110} text="314" p={prog(S.blocks.start + 0.5)} anchor="middle" />
              </g>
              <g transform={`translate(${lerp(join, 0, -150)} 0)`} opacity={prog(l2 - 0.2, 0.4)}>
                <rect x={620} y={520} width={360} height={260} rx={14} fill="none" stroke={CHALK} strokeWidth={6} strokeDasharray="14 8" />
                <Write x={800} y={600} size={34} text="Skill transferability" p={prog(l2 - 0.2)} anchor="middle" />
                <Write x={800} y={730} size={110} text="100" p={prog(l2)} anchor="middle" />
              </g>
              <Write x={540} y={680} size={90} text="+" p={prog(l2 - 0.3, 0.3)} anchor="middle" />
              <Write x={540} y={1000} size={170} text="= 414" p={prog(S.blocks.end - 0.9, 0.6)} anchor="middle" color={GOLD} />
            </g>;
          })()}
          {s === 'category' && (() => {
            const slide = spring({frame: (lk - 0.3) * fps, fps, config: {damping: 14}});
            return <g transform={`translate(${(1 - slide) * 1100} 0)`}>
              <rect x={64} y={424} width={952} height={712} rx={10} fill="#1E3F33" />
              <Write x={110} y={540} size={56} text="Education rounds" p={prog(S.category.start + 0.5, 0.6)} color={GOLD} />
              {['12 months of full-time work', 'in one listed job', 'in the past 3 years', '(it needn\'t be continuous)'].map((r, i) =>
                <Write key={r} x={130} y={660 + i * 90} size={50} text={r} p={prog(S.category.start + 1.2 + i * 0.7, 0.6)} />)}
              <Write x={130} y={1080} size={34} text="Secondary school teachers (NOC 41220) are on the list" p={prog(S.category.start + 0.9, 0.9)} bold={false} />
            </g>;
          })()}
          {(s === 'stand' || s === 'recap') && (() => {
            const st = S[s].start, rows = s === 'stand' ? ['Last education round: Sept 17, 2025', 'Lowest score invited: 462', 'Elena today: 414, 48 below'] : ['414 now', 'Education rounds: check your job is on the list', 'French NCLC 7: +62, to 476'];
            return <g>
              <rect x={64} y={424} width={952} height={712} rx={10} fill="#1E3F33" />
              <Write x={110} y={540} size={56} text={s === 'stand' ? 'Is 414 enough?' : 'Remember this'} p={prog(st + 0.2, 0.6)} color={GOLD} />
              {rows.map((r, i) => <Write key={r} x={130} y={680 + i * 130} size={46} text={r} p={prog(st + (s === 'stand' ? 1.2 + i * 1.6 : 0.8 + i * 1.2), 0.7)} />)}
            </g>;
          })()}
          {s === 'whatif' && (() => {
            const st = S.whatif.start, parts = (ls('whatif')[0] as any)?.parts ?? [];
            const on = (word: string, d: number) => parts.find((q: any) => q.text.includes(word))?.start ?? st + d;
            const l2 = S.whatif.end - 0.3;
            const rows: [string, string, number][] = [['414', 'today', st + 0.4], ['+ 12', 'French NCLC 7, all 4 abilities (3 each)', on('12 points', 4)],
              ['+ 50', 'French NCLC 7+ with English CLB 5+', on('plus 50', 6)]];
            return <g>
              {rows.map(([n, why, a], i) => <g key={i}><Write x={110} y={560 + i * 140} size={90} text={n} p={prog(a, 0.5)} color={i ? CHALK : SOFT} />
                <Write x={350} y={545 + i * 140} size={34} text={why} p={prog(a + 0.3, 0.8)} bold={false} /></g>)}
              <Write x={110} y={1000} size={44} text="French with English: the two bonuses stack" p={prog(rows[2][2] + 1.2, 0.9)} bold={false} color={SOFT} />
            </g>;
          })()}
          {s === 'payoff' && (() => {
            // the payoff: 414 + 12 + 50 stack into one tower on the board, the total rolls up as the blocks land, then the 62 they add
            const st = S.payoff.start, hit = ls('payoff')[0]?.start ?? st + 0.4, tip = ls('payoff')[1]?.start ?? st + 2.5;
            const blocks: [number, string, number, string][] = [[414, '414 today', st, '#3E6B5A'], [12, '+12 second language', hit + 0.12, '#5B8F78'], [50, '+50 French and English', hit + 0.3, '#C9A43A']];
            const H0 = 560, unit = 560 / 476;
            let y = 1110;
            const fall = (a: number) => spring({frame: (t - a) * fps, fps, config: {damping: 13, stiffness: 140}});
            const total = Math.round(interpolate(t, [hit + 0.1, hit + 0.6], [414, 476], {...clamp, easing: ease}));   // rolls up on the spoken 'four seventy-six'
            return <g>
              {blocks.map(([n, label, a, col], i) => {
                const h = Math.max(70, n * unit * (i ? 3.2 : 0.62)), f = fall(a);
                y -= h; const top = y;
                return <g key={i} transform={`translate(0 ${(1 - f) * -260})`} opacity={Math.min(1, f * 3)}>
                  <rect x={120} y={top} width={430} height={h - 8} rx={12} fill={col} stroke={CHALK} strokeWidth={4} />
                  <text x={335} y={top + h / 2 + 14} textAnchor="middle" fontSize={i ? 34 : 64} fontWeight={700} style={chalk}>{label}</text>
                </g>;
              })}
              <Write x={800} y={620} size={52} text="Elena" p={prog(st + 0.2, 0.5)} anchor="middle" color={SOFT} />
              <text x={800} y={800} textAnchor="middle" fontSize={190} fontWeight={800} style={chalk} fill={t >= hit + 0.6 ? GOLD : CHALK}
                transform={`translate(800 740) scale(${1 + 0.18 * Math.max(0, 1 - Math.abs(t - hit - 0.6) * 3)}) translate(-800 -740)`}>{total}</text>
              <Write x={800} y={920} size={70} text="+62 points" p={prog(tip, 0.6)} anchor="middle" color={GOLD} />
              <Write x={800} y={1000} size={40} text="from one language" p={prog(tip + 0.4, 0.6)} anchor="middle" />
              <Write x={800} y={1090} size={30} text="IRCC CRS criteria, Nov 3, 2026" p={prog(tip + 0.9, 0.6)} anchor="middle" bold={false} color={SOFT} />
              {t > hit + 0.6 && [...Array(16)].map((_, j) => { const q = Math.min(1, (t - hit - 0.6) * 1.2); const a = (j / 16) * Math.PI * 2;
                return <circle key={`c${j}`} cx={800 + Math.cos(a) * 260 * q} cy={740 + Math.sin(a) * 200 * q} r={6} fill={j % 2 ? GOLD : CHALK} opacity={1 - q} />; })}
            </g>;
          })()}
          {[...Array(14)].map((_, j) => { const q = (lk * 0.4 + j / 14) % 1; return <circle key={`d${j}`} cx={200 + random(`dx${j}`) * 700 + Math.sin(q * 6 + j) * 30} cy={1130 - q * 600} r={3 + random(`dr${j}`) * 4} fill={CHALK} opacity={0.25 * (1 - q)} />; })}
          <Person look={CAST.elena} x={s === 'meet' || s === 'category' ? 880 : 900} y={1380} scale={0.62} pose={turn ? 'rest' : s === 'payoff' ? 'up' : 'point'} face={s === 'payoff' ? 'smile' : 'calm'} frame={frame} flip={!turn} />
          {s === 'whatif' && (() => { const b = spring({frame: (lk - 0.1) * fps, fps, config: {damping: 9, stiffness: 160}});
            return <g transform={`translate(560 1250) scale(${b})`} opacity={interpolate(lk, [1.6, 2.0], [1, 0], clamp)}><rect x={-140} y={-60} width={280} height={100} rx={30} fill={PAPER} /><path d="M 20 40 L 60 80 L 70 40 Z" fill={PAPER} />
              <text x={0} y={8} textAnchor="middle" fontSize={50} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Bonjour!</text></g>; })()}
          {(s === 'blocks' || s === 'whatif' || s === 'payoff') && <Pin x={180} y={1170} size={100} mood="happy" pose="point" lean={10} mouth={mouth} frame={frame} />}
          <ExampleTag name="Elena" x={740} y={1560} />
        </svg>
      </AbsoluteFill>
    );
  };

  const end = p.duration - t;
  const body = ['hook', 'meet', 'blocks', 'stand', 'category', 'whatif', 'payoff', 'recap'].find(at);
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {body && scene(body)}
      {at('hook') && <Pop words={['Meet', 'Elena.']} k={k('hook')} fps={fps} top={330} size={96} gold={[1]} delay={0.6} />}
      {at('ask') && <AskScene k={k('ask')} frame={frame} fps={fps} text="What's your score? Above or below 476?" sub="Comment it below" mouth={mouth} />}
      {at('outro') && <Outro k={k('outro')} end={end} frame={frame} fps={fps} mouth={mouth} follow="Follow for more score breakdowns like Elena's." legal={p.legal} />}
      {!at('outro') && <BrandBug />}
      {!at('outro') && !at('ask') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={1640} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const elenaSample: EpProps = {duration: 7, scenes: {hook: sp(0, 1), meet: sp(1, 2), blocks: sp(2, 3), category: sp(3, 4), whatif: sp(4, 4.5), payoff: sp(4.5, 5), ask: sp(5, 6), outro: sp(6, 7)},
  mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice']};
