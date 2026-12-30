import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BrandBug, CAST, Captions, ExampleTag, GREEN, H, Outro, Person, Pin, Pop, RED, W, clamp, ease, lerp, mix, setShapes, within} from './kit';
import {Bed, Bedroom, Phone} from './HeroSixty';
import type {EpProps} from './LetterNine';

// "Refresh. Refresh. Refresh." (tools/episodes.py: refresh): Luc refreshes IRCC's rounds page at 1 AM until a round lands as a
// wall of numbers; Pin's magnifying glass picks out what each field means, using IRCC's own round 457 as the example.
type Field = {label: string; value: string; means: string};

export const RefreshTwelve: React.FC<EpProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const mouth = p.speaking.some(([a, b]) => t >= a && t < b) ? p.mouth[frame] ?? 0 : 0;
  const k = (s: string) => t - S[s].start, len = (s: string) => S[s].end - S[s].start, at = (s: string) => within(t, S[s]);
  const fields: Field[] = p.data?.fields ?? [];
  const round: string = p.data?.round ?? '';

  // HOOK: the refresh arrow spins full-frame, the counter climbs
  const hook = () => {
    const lk = k('hook');
    const n = 15 + Math.floor(lk / 0.55);
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#03060F" />
          <circle cx={540} cy={960} r={420} fill="#5B8DEF" opacity={0.08 + 0.05 * Math.sin(lk * 10)} />
          <g transform={`translate(540 960) rotate(${lk * 540})`}>
            <path d="M 0 -260 A 260 260 0 1 1 -225 130" stroke={PAPER} strokeWidth={46} fill="none" strokeLinecap="round" />
            <path d="M -300 60 L -225 160 L -130 85" stroke={PAPER} strokeWidth={46} fill="none" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        </svg>
        <div style={{position: 'absolute', left: 0, width: W, top: 1360, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 80, color: GOLD}}>Refresh #{n}</div>
        <Pop words={['Refresh.', 'Refresh.', 'Refresh.']} k={lk} fps={fps} top={380} size={100} gold={[2]} delay={0.05} />
      </AbsoluteFill>
    );
  };

  // LUC: 1:12 AM under the blanket, lit only by the phone; Pin asleep on the pillow, then awake
  const luc = () => {
    const lk = k('luc');
    const awake = lk > len('luc') * 0.5;
    return (
      <AbsoluteFill style={{transform: `scale(${interpolate(lk, [0, len('luc')], [1.12, 1.02], {...clamp, easing: ease})})`, transformOrigin: '430px 1000px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Bedroom warm={0} lamp={0} frame={frame} />
          <Bed warm={0} frame={frame} />
          <Person look={CAST.luc} x={430} y={1040} pose="hold" face="tired" frame={frame} />
          <path d="M 180 1130 Q 430 1080 700 1130 L 760 1330 L 140 1330 Z" fill="#3C4F8A" />{/* the blanket */}
          <ellipse cx={430} cy={880} rx={210} ry={170} fill="#9DB8FF" opacity={0.16 + 0.05 * Math.sin(lk * 9)} />
          <Phone x={560} y={1010} w={90} glow={1} rot={-14} />
          <Pin x={760} y={890} size={120} mood={awake ? 'wow' : 'proud'} pose="rest" lean={awake ? 0 : 50} mouth={awake ? mouth : 0} frame={frame} />
          {!awake && [0, 1, 2].map((i) => <text key={i} x={840 + i * 26} y={850 - ((lk * 40 + i * 30) % 90)} fontSize={34 + i * 8} fontWeight={700} fill={SOFT} opacity={0.7} style={{fontFamily: FONT}}>z</text>)}
          <g transform="translate(860 1180)"><rect x={-90} y={-46} width={180} height={92} rx={14} fill="#0A0F20" /><text x={0} y={20} textAnchor="middle" fontSize={48} fontWeight={700} fill={RED} style={{fontFamily: FONT}}>1:12</text></g>
          <ExampleTag name="Luc" x={90} y={1500} o={interpolate(lk, [0.2, 0.5], [0, 1], clamp)} />
        </svg>
      </AbsoluteFill>
    );
  };

  // WALL: a round lands; numbers burst across the whole screen
  const wall = () => {
    const lk = k('wall');
    const burst = interpolate(lk, [0.3, 1.2], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
    const shake = lk > 0.3 && lk < 0.6 ? Math.sin(lk * 110) * 16 : 0;
    return (
      <AbsoluteFill style={{transform: `translate(${shake}px, ${-shake * 0.4}px)`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#0B1430" />
          {[...Array(90)].map((_, i) => {
            const a = random(`wa${i}`) * Math.PI * 2, d = 80 + random(`wd${i}`) * 900;
            const x = 540 + Math.cos(a) * d * burst, y = 960 + Math.sin(a) * d * burst * 1.4;
            const txt = [String(400 + Math.floor(random(`wn${i}`) * 300)), `${Math.floor(random(`wm${i}`) * 9000).toLocaleString('en-CA')}`, 'UTC', '2026-12-07', 'CRS'][i % 5];
            return <text key={i} x={x} y={y} textAnchor="middle" fontSize={28 + random(`wf${i}`) * 50} fontWeight={700} fill={i % 7 ? PAPER : GOLD} opacity={0.25 + 0.6 * burst * random(`wo${i}`)} style={{fontFamily: FONT}}>{txt}</text>;
          })}
          <rect width={W} height={H} fill="#fff" opacity={interpolate(lk, [0.3, 0.45], [0.7, 0], clamp)} />
        </svg>
        <Pop words={['A', 'wall', 'of', 'numbers.']} k={lk} fps={fps} top={380} size={104} gold={[1]} delay={0.6} />
      </AbsoluteFill>
    );
  };

  // FIELDS: the round as IRCC lists it; Pin's magnifying glass lights each field with its plain meaning
  const fieldScene = () => {
    const lk = k('fields'), ls = p.lines.filter((l) => l.scene === 'fields');
    const cur = ls.reduce((n, l, i) => (t >= l.start - 0.2 ? i : n), 0);
    const y = (i: number) => 560 + i * 200;
    const glassY = lerp(interpolate(t, [ls[cur]?.start - 0.4, ls[cur]?.start - 0.05], [0, 1], {...clamp, easing: ease}), y(Math.max(0, cur - 1)), y(cur));
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#EEF1F7" />
          <rect x={60} y={390} width={960} height={110} rx={20} fill={INK} />
          <text x={540} y={462} textAnchor="middle" fontSize={44} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{round}</text>
          {fields.map((f, i) => {
            const on = i === cur, seen = i <= cur;
            return (<g key={i} opacity={seen ? 1 : 0.35}>
              <rect x={60} y={y(i) - 70} width={880} height={170} rx={20} fill={on ? PAPER : '#E1E6F0'} stroke={on ? GOLD : 'none'} strokeWidth={6} />
              <text x={100} y={y(i) - 10} fontSize={38} fontWeight={700} fill="#45506E" style={{fontFamily: FONT}}>{f.label}</text>
              <text x={100} y={y(i) + 48} fontSize={46} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{f.value}</text>
              {on && <text x={100} y={y(i) + 92} fontSize={32} fill={mix(GOLD, '#000000', 0.25)} style={{fontFamily: FONT}}>{f.means}</text>}
            </g>);
          })}
          <g transform={`translate(890 ${glassY - 10})`}>
            <circle r={66} fill="#FFFFFF" opacity={0.35} stroke={INK} strokeWidth={12} />
            <line x1={48} y1={48} x2={110} y2={110} stroke={INK} strokeWidth={18} strokeLinecap="round" />
          </g>
          <Pin x={920} y={240} size={90} mood="happy" pose="point" lean={-14} mouth={mouth} frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };

  // COMPARE: the reset; whip back to Luc, his score slides next to the lowest score invited
  const compare = () => {
    const lk = k('compare');
    const whip = interpolate(lk, [0, 0.3], [1, 0], {...clamp, easing: ease});
    const slide = spring({frame: (lk - 0.8) * fps, fps, config: {damping: 13}});
    const cat = interpolate(lk, [len('compare') * 0.55, len('compare') * 0.65], [0, 1], clamp);
    return (
      <AbsoluteFill style={{transform: `translateX(${whip * -W}px)`, filter: whip > 0.02 ? `blur(${whip * 40}px)` : undefined}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#1B2A5E" />
          <Person look={CAST.luc} x={300} y={1240} scale={0.85} pose="chin" face="calm" frame={frame} />
          <ExampleTag name="Luc" x={90} y={1500} />
          <g transform={`translate(${lerp(slide, 1300, 700)} 760)`}>
            <rect x={-220} y={-110} width={440} height={220} rx={24} fill={PAPER} />
            <text x={0} y={-40} textAnchor="middle" fontSize={36} fontWeight={700} fill="#45506E" style={{fontFamily: FONT}}>Your score</text>
            <text x={0} y={70} textAnchor="middle" fontSize={110} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>vs</text>
          </g>
          <g transform="translate(700 1030)">
            <rect x={-220} y={-110} width={440} height={220} rx={24} fill={GOLD} />
            <text x={0} y={-40} textAnchor="middle" fontSize={34} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Lowest score invited</text>
            <text x={0} y={60} textAnchor="middle" fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>in rounds you're</text>
            <text x={0} y={100} textAnchor="middle" fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>eligible for</text>
          </g>
          <g opacity={cat} transform={`translate(0 ${(1 - cat) * 40})`}>
            <rect x={100} y={1170} width={880} height={110} rx={24} fill={PAPER} />
            <text x={540} y={1240} textAnchor="middle" fontSize={40} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Category rounds: only if you're in it</text>
          </g>
        </svg>
      </AbsoluteFill>
    );
  };

  const end = p.duration - t;
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {at('hook') && hook()}
      {at('luc') && luc()}
      {at('wall') && wall()}
      {at('fields') && fieldScene()}
      {at('compare') && compare()}
      {at('ask') && <AskScene k={k('ask')} frame={frame} fps={fps} text="How many times did you refresh last round?" sub="Be honest, in the comments" mouth={mouth} />}
      {at('outro') && <Outro k={k('outro')} end={end} frame={frame} fps={fps} mouth={mouth} follow="Put the phone down. Follow, and we post every round for you." legal={p.legal} />}
      {!at('outro') && <BrandBug />}
      {!at('outro') && !at('ask') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={at('fields') ? 1420 : at('compare') ? 1310 : 1340} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const refreshSample: EpProps = {duration: 7, scenes: {hook: sp(0, 1), luc: sp(1, 2), wall: sp(2, 3), fields: sp(3, 4), compare: sp(4, 5), ask: sp(5, 6), outro: sp(6, 7)},
  mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice']};
