import React from 'react';
import {AbsoluteFill, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BLUE, BrandBug, CAST, Captions, ExampleTag, GREEN, H, Outro, Person, Pin, Pop, RED, W, clamp, ease, lerp, mix, setShapes, within} from './kit';
import type {EpProps} from './LetterNine';

// "Which round could invite you?" (tools/episodes.py: doors): IRCC's 3 programs, the 3 kinds of rounds and the 10 categories with
// their rules (category-based selection page, modified 2026-11-18), as a hall of doors.

// a door with a sign; `lit` glows it, `open` swings the leaf to show the light behind
export const Door: React.FC<{x: number; y: number; w: number; h: number; sign: string; sub?: string; lit: number; open?: number; badge?: string}> = ({x, y, w, h, sign, sub, lit, open = 0, badge}) => (
  <g transform={`translate(${x} ${y})`}>
    {lit > 0 && <rect x={-18} y={-18} width={w + 36} height={h + 36} rx={20} fill={GOLD} opacity={0.22 * lit} />}
    <rect x={-10} y={-10} width={w + 20} height={h + 10} rx={10} fill="#4A3A2C" />
    <rect x={0} y={0} width={w} height={h} fill={mix('#0E1430', '#FFE3A0', lit)} />
    <g transform={`translate(${w * open * 0.04} 0) scale(${1 - open * 0.85} 1)`}>
      <rect x={0} y={0} width={w} height={h} fill={mix('#5B6FA8', '#7A8CC6', lit)} stroke="#2B3A63" strokeWidth={4} />
      <rect x={w * 0.14} y={h * 0.08} width={w * 0.72} height={h * 0.36} rx={6} fill="none" stroke="#2B3A63" strokeWidth={4} />
      <rect x={w * 0.14} y={h * 0.52} width={w * 0.72} height={h * 0.38} rx={6} fill="none" stroke="#2B3A63" strokeWidth={4} />
      <circle cx={w * 0.82} cy={h * 0.5} r={Math.max(6, w * 0.05)} fill={GOLD} />
    </g>
    <rect x={-6} y={-70} width={w + 12} height={56} rx={10} fill={lit > 0.5 ? GOLD : PAPER} />
    <text x={w / 2} y={-30} textAnchor="middle" fontSize={Math.min(36, (w + 12) / (sign.length * 0.55))} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{sign}</text>
    {sub && <text x={w / 2} y={h + 46} textAnchor="middle" fontSize={30} fontWeight={700} fill={lit > 0.5 ? GOLD : SOFT} style={{fontFamily: FONT}}>{sub}</text>}
    {badge && <g transform={`translate(${w - 10} ${h * 0.18})`}><circle r={28} fill={RED} /><text y={10} textAnchor="middle" fontSize={26} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{badge}</text></g>}
  </g>
);

export const Hall: React.FC = () => (
  <g>
    <defs><linearGradient id="hall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1A2654" /><stop offset="1" stopColor="#0B1230" /></linearGradient></defs>
    <rect width={W} height={H} fill="url(#hall)" />
    <path d="M 0 1500 L 1080 1500 L 1080 1920 L 0 1920 Z" fill="#2A2238" />
    {[...Array(8)].map((_, i) => <line key={i} x1={0} y1={1500 + i * 60} x2={W} y2={1500 + i * 60} stroke="#3A3050" strokeWidth={3} />)}
    {[0, 1, 2].map((i) => <ellipse key={i} cx={200 + i * 340} cy={330} rx={90} ry={16} fill="#FFE7B0" opacity={0.5} />)}
  </g>
);

export const DoorsSix: React.FC<EpProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const mouth = p.speaking.some(([a, b]) => t >= a && t < b) ? p.mouth[frame] ?? 0 : 0;
  const k = (s: string) => t - S[s].start, len = (s: string) => S[s].end - S[s].start, at = (s: string) => within(t, S[s]);
  // when the voice reaches each spoken name in a scene: evenly through its lines after the first
  const beats = (s: string, n: number, from = 0.25) => [...Array(n)].map((_, i) => S[s].start + len(s) * (from + (0.92 - from) * (i / Math.max(1, n))));
  const glow = (a: number) => interpolate(t, [a - 0.15, a + 0.25], [0, 1], clamp);

  // HOOK: one big door slams open onto light
  // HOOK: Daniel in a hall of three doors, chin in hand: which one is mine? They light up one after another.
  const hook = () => {
    const lk = k('hook');
    const lit = (i: number) => interpolate(lk, [0.2 + i * 0.35, 0.55 + i * 0.35], [0, 1], {...clamp, easing: ease});
    const push = interpolate(lk, [0.3, len('hook')], [1, 1.12], clamp);
    const bubble = spring({frame: (lk - 0.9) * fps, fps, config: {damping: 11, stiffness: 150}});
    return (
      <AbsoluteFill style={{transform: `scale(${push})`, transformOrigin: '540px 1100px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Hall />
          {[0, 1, 2].map((i) => <g key={i}>
            <Door x={60 + i * 340} y={600} w={280} h={620} sign={['General', 'Program', 'Category'][i]} lit={lit(i)} open={lit(i) * 0.6} />
            {[...Array(8)].map((_, j) => <rect key={j} x={200 + i * 340} y={600} width={5} height={900} fill="#FFE7B0" opacity={0.1 * lit(i)} transform={`rotate(${(j - 4) * 6} ${200 + i * 340} 1220)`} />)}
          </g>)}
          <Person look={CAST.daniel} x={540} y={1560} scale={0.95} pose="chin" face="worried" frame={frame} />
          <g transform={`translate(800 1030) scale(${bubble})`} opacity={bubble}>
            <circle cx={-150} cy={150} r={14} fill="#FFFFFF" /><circle cx={-120} cy={110} r={22} fill="#FFFFFF" />
            <rect x={-200} y={-70} width={400} height={130} rx={60} fill="#FFFFFF" />
            <text x={0} y={14} textAnchor="middle" fontSize={50} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Which one is mine?</text>
          </g>
          <ExampleTag name="Daniel" x={90} y={1560} o={interpolate(lk, [0.3, 0.6], [0, 1], clamp)} />
        </svg>
        <Pop words={['More', 'than', 'one', 'way', 'in.']} k={lk} fps={fps} top={300} size={104} gold={[3, 4]} delay={0.5} />
      </AbsoluteFill>
    );
  };

  // MAZE: Daniel holds the map upside down; Pin flips it the right way up
  const maze = () => {
    const lk = k('maze');
    const flip = interpolate(lk, [len('maze') * 0.5, len('maze') * 0.7], [0, 1], {...clamp, easing: ease});
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#2F5A3A" />
          {[...Array(13)].map((_, r) => [...Array(9)].map((_, c) => random(`m${r}-${c}`) > 0.45 &&
            <rect key={`${r}-${c}`} x={c * 120 + (random(`mx${r}-${c}`) > 0.5 ? 0 : 60)} y={360 + r * 110} width={random(`mw${r}-${c}`) > 0.5 ? 120 : 22} height={random(`mw${r}-${c}`) > 0.5 ? 22 : 110} rx={8} fill="#1F3F28" />))}
          <Person look={CAST.daniel} x={420} y={1180} scale={0.85} pose="hold" face={flip > 0.5 ? 'smile' : 'worried'} frame={frame} />
          <g transform={`translate(560 900) rotate(${180 * (1 - flip)})`}>
            <rect x={-170} y={-120} width={340} height={240} rx={10} fill="#F3E3C2" stroke="#B9A888" strokeWidth={6} />
            <path d="M -130 60 L -60 -20 L 10 30 L 120 -70" stroke={RED} strokeWidth={8} fill="none" strokeDasharray="16 10" />
            <text x={0} y={-60} textAnchor="middle" fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>MAP</text>
          </g>
          <Pin x={760} y={760} size={130} mood={flip > 0.5 ? 'proud' : 'happy'} pose="up" mouth={mouth} frame={frame} />
          <ExampleTag name="Daniel" x={90} y={1500} o={interpolate(lk, [0.2, 0.5], [0, 1], clamp)} />
        </svg>
      </AbsoluteFill>
    );
  };

  // PROGRAMS: three arches; little people pass through them into a swimming pool marked "the pool"
  const programs = () => {
    const lk = k('programs'), b = beats('programs', 3, 0.15);
    const pool = interpolate(t, [S.programs.end - 2.2, S.programs.end - 1.4], [0, 1], clamp);
    const names = ['Federal Skilled Worker', 'Federal Skilled Trades', 'Canadian Experience Class'];
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Hall />
          <text x={540} y={450} textAnchor="middle" fontSize={50} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Qualify for at least one</text>
          {names.map((n, i) => {
            const g = glow(b[i]), x = 70 + i * 330;
            return (<g key={n} opacity={0.35 + 0.65 * g}>
              <path d={`M ${x} 1000 L ${x} 680 A 140 140 0 0 1 ${x + 280} 680 L ${x + 280} 1000 Z`} fill={mix('#2E3F78', GOLD, g)} />
              <path d={`M ${x + 40} 1000 L ${x + 40} 690 A 100 100 0 0 1 ${x + 240} 690 L ${x + 240} 1000 Z`} fill="#0B1230" />
              {n.split(' ').map((w, j) => <text key={j} x={x + 140} y={1060 + j * 42} textAnchor="middle" fontSize={34} fontWeight={700} fill={g > 0.5 ? GOLD : PAPER} style={{fontFamily: FONT}}>{w}</text>)}
            </g>);
          })}
          <g opacity={pool}>
            <rect x={140} y={1260} width={800} height={200} rx={100} fill="#2E86C9" />
            <ellipse cx={540} cy={1300} rx={360} ry={30} fill="#7CC4F2" opacity={0.6 + 0.2 * Math.sin(lk * 4)} />
            <text x={540} y={1395} textAnchor="middle" fontSize={56} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>The pool</text>
            {[0, 1, 2, 3].map((i) => { const q = ((lk * 0.9 + i * 0.25) % 1); return <circle key={i} cx={240 + i * 200} cy={1180 + Math.sin(q * Math.PI) * -80 + q * 120} r={22} fill={[GOLD, PAPER, GREEN, BLUE][i]} />; })}
          </g>
        </svg>
      </AbsoluteFill>
    );
  };

  // ROUNDS: three hallways light up: general, program, category
  const rounds = () => {
    const b = beats('rounds', 3, 0.22);
    const halls = [['General rounds', 'Anyone in the pool'], ['Program rounds', 'One program, or only nominees'], ['Category rounds', '10 categories']];
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#0B1230" />
          <text x={540} y={450} textAnchor="middle" fontSize={50} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Then IRCC invites, in rounds</text>
          {halls.map(([a, s], i) => {
            const g = glow(b[i]), y = 560 + i * 300;
            return (<g key={a}>
              <path d={`M 80 ${y} L 1000 ${y} L 860 ${y + 240} L 220 ${y + 240} Z`} fill={mix('#1E2B5E', '#FFE3A0', g * 0.9)} />
              <path d={`M 300 ${y + 40} L 780 ${y + 40} L 720 ${y + 200} L 360 ${y + 200} Z`} fill={mix('#0E1430', '#FFF4D6', g)} />
              <text x={540} y={y + 112} textAnchor="middle" fontSize={50} fontWeight={700} fill={g > 0.5 ? INK : PAPER} style={{fontFamily: FONT}}>{a}</text>
              <text x={540} y={y + 166} textAnchor="middle" fontSize={34} fill={g > 0.5 ? '#45506E' : SOFT} style={{fontFamily: FONT}}>{s}</text>
            </g>);
          })}
        </svg>
      </AbsoluteFill>
    );
  };

  // DOORS: the reset, the camera dollies into the hall of the 10 category doors, five, then three, then two
  const doors = (s: 'five' | 'three' | 'two') => {
    const lk = k(s);
    const push = interpolate(lk, [0, 0.4], [s === 'five' ? 0.8 : 0.95, 1], {...clamp, easing: ease});
    const sets: Record<string, {sign: string; sub?: string; badge?: string}[]> = {
      five: [{sign: 'Healthcare'}, {sign: 'STEM'}, {sign: 'Trades'}, {sign: 'Education'}, {sign: 'Transport'}],
      three: [{sign: 'Physicians', badge: 'CA'}, {sign: 'Senior managers', badge: 'CA'}, {sign: 'Researchers', badge: 'CA'}],
      two: [{sign: 'French', sub: 'NCLC 7, all 4'}, {sign: 'Military', sub: 'Own rules'}],
    };
    const items = sets[s], n = items.length;
    const b = beats(s, n, s === 'five' ? 0.55 : 0.3);
    const w = s === 'five' ? 170 : s === 'three' ? 260 : 340, gap = (940 - n * w) / Math.max(1, n - 1);
    const head = {five: ['Canada or abroad', '12 months, one listed job, past 3 years'], three: ['In Canada', '12 months of that experience in Canada'],
      two: ['Their own rules', 'French: no work rule · Military: special criteria']}[s];
    return (
      <AbsoluteFill style={{transform: `scale(${push})`, transformOrigin: '540px 1000px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Hall />
          <text x={540} y={460} textAnchor="middle" fontSize={62} fontWeight={700} fill={GOLD} style={{fontFamily: FONT}}>{head[0]}</text>
          <text x={540} y={520} textAnchor="middle" fontSize={36} fill={PAPER} style={{fontFamily: FONT}}>{head[1]}</text>
          {items.map((d, i) => <Door key={d.sign} x={70 + i * (w + gap)} y={700} w={w} h={s === 'five' ? 420 : 480} sign={d.sign} sub={d.sub} badge={d.badge} lit={glow(b[i])} open={glow(b[i]) * 0.5} />)}
          <Pin x={lerp(interpolate(lk, [0, len(s)], [0, 1], clamp), 120, 960)} y={1330} size={110} mood="happy" pose="point" mouth={mouth} frame={frame} />
          {s === 'three' && <text x={540} y={1300} textAnchor="middle" fontSize={32} fill={SOFT} style={{fontFamily: FONT}}>CA = experience in Canada</text>}
        </svg>
      </AbsoluteFill>
    );
  };

  const end = p.duration - t;
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {at('hook') && hook()}
      {at('maze') && maze()}
      {at('programs') && programs()}
      {at('rounds') && rounds()}
      {at('five') && doors('five')}
      {at('three') && doors('three')}
      {at('two') && doors('two')}
      {at('ask') && <AskScene k={k('ask')} frame={frame} fps={fps} text="Which door is yours?" sub="Comment your category" mouth={mouth} />}
      {at('outro') && <Outro k={k('outro')} end={end} frame={frame} fps={fps} mouth={mouth} follow="Follow. Every Sunday, we forecast all of them." legal={p.legal} />}
      {(() => {   // the chapter stays on screen while it runs (rulebook: chapters for any explainer)
        const ch = at('programs') ? '1. Get into the pool' : at('rounds') ? '2. How rounds invite' : at('five') || at('three') || at('two') ? '3. The ten categories' : null;
        return ch && <div style={{position: 'absolute', left: 0, width: W, top: 230, display: 'flex', justifyContent: 'center'}}>
          <div style={{background: 'rgba(10,16,48,0.88)', border: `4px solid ${GOLD}`, borderRadius: 40, padding: '12px 36px', fontFamily: FONT, fontWeight: 700, fontSize: 46, color: PAPER}}>{ch}</div></div>;
      })()}
      {!at('outro') && !at('programs') && !at('rounds') && !at('five') && !at('three') && !at('two') && <BrandBug />}
      {!at('outro') && !at('ask') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={at('rounds') ? 1480 : at('programs') ? 1500 : 1420} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const doorsSample: EpProps = {duration: 9, scenes: {hook: sp(0, 1), maze: sp(1, 2), programs: sp(2, 3), rounds: sp(3, 4), five: sp(4, 5), three: sp(5, 6), two: sp(6, 7), ask: sp(7, 8), outro: sp(8, 9)},
  mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice']};
