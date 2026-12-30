import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BrandBug, CAST, Cap, Captions, ExampleTag, GREEN, H, Outro, Person, Pin, Pop, RED, Span, W, clamp, ease, lerp, mix, setShapes, within} from './kit';

// "The 600-point letter" (tools/episodes.py: letter): Rosa, a cook, gets her provincial nomination at the end of a late shift.
// The gauge jumps by IRCC's 600 points, the last three nominee cutoffs rise out of the steam, and our estimate for next week.
export type EpProps = {duration: number; scenes: Record<string, Span>; mouth: number[]; shapes?: number[]; captions: Cap[]; speaking: [number, number][];
  lines: {scene: string; text: string; start: number; end: number}[]; legal: string[]; data?: Record<string, any>};

// a restaurant kitchen at night: tiles, hanging pans, the pass lamp, a stove with a flame, steam
export const Kitchen: React.FC<{frame: number; dim?: number}> = ({frame, dim = 0}) => {
  const t = frame / 30;
  return (
    <g>
      <defs>
        <linearGradient id="kw" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={mix('#2C3550', '#0C0F1C', dim)} /><stop offset="1" stopColor={mix('#1A2036', '#07090F', dim)} /></linearGradient>
        <radialGradient id="lamp9" cx="0.5" cy="0" r="0.8"><stop offset="0" stopColor="#FFC870" stopOpacity={0.55 * (1 - dim)} /><stop offset="1" stopColor="#FFC870" stopOpacity={0} /></radialGradient>
      </defs>
      <rect width={W} height={H} fill="url(#kw)" />
      {[...Array(12)].map((_, r) => [...Array(9)].map((_, c) => <rect key={`${r}-${c}`} x={c * 124 - (r % 2) * 62} y={300 + r * 70} width={118} height={64} rx={6} fill="#FFFFFF" opacity={0.035} />))}
      {/* hanging pans */}
      <rect x={120} y={340} width={840} height={10} rx={5} fill="#6F7891" />
      {[0, 1, 2, 3, 4].map((i) => { const sw = Math.sin(t * 1.3 + i) * 3;
        return <g key={i} transform={`translate(${190 + i * 170} 350) rotate(${sw})`}><line x1={0} y1={0} x2={0} y2={60} stroke="#6F7891" strokeWidth={6} />
          <circle cx={0} cy={60 + 50 + i % 2 * 12} r={50 + i % 2 * 12} fill={mix('#8C93A8', '#3B4152', dim)} /><rect x={-8} y={60} width={16} height={20} fill="#555C70" /></g>; })}
      <rect width={W} height={H} fill="url(#lamp9)" />
      {/* the stove and a pot */}
      <rect x={700} y={1180} width={320} height={40} rx={8} fill="#3C4150" />
      <path d={`M 800 1180 Q ${812 + Math.sin(t * 20) * 6} 1150 825 1180 Q ${838 + Math.sin(t * 17) * 6} 1140 850 1180 Z`} fill="#5BA8FF" opacity={0.9} />
      <rect x={760} y={1060} width={130} height={110} rx={14} fill="#A3A9BA" /><rect x={745} y={1052} width={160} height={18} rx={9} fill="#C3C8D6" />
      {[...Array(7)].map((_, i) => { const q = (t * 0.35 + i / 7) % 1;
        return <circle key={i} cx={825 + Math.sin(q * 6 + i) * 30} cy={1040 - q * 380} r={20 + q * 50} fill="#FFFFFF" opacity={0.12 * (1 - q)} />; })}
      {/* the steel counter */}
      <rect x={0} y={1230} width={W} height={60} fill="#B9C0CF" /><rect x={0} y={1290} width={W} height={630} fill="#4B5266" />
      <rect x={0} y={1230} width={W} height={8} fill="#E3E7EF" opacity={0.7} />
    </g>
  );
};

export const Envelope: React.FC<{x: number; y: number; s?: number; rot?: number; open?: number}> = ({x, y, s = 1, rot = 0, open = 0}) => (
  <g transform={`translate(${x} ${y}) rotate(${rot}) scale(${s})`}>
    <rect x={-170} y={-110} width={340} height={220} rx={14} fill="#FFFDF7" stroke="#D8CDB6" strokeWidth={4} />
    <path d={`M -170 -110 L 0 ${-110 + 120 * (1 - open) - 120 * open} L 170 -110`} fill="#F1E8D4" stroke="#D8CDB6" strokeWidth={4} />
    <text x={0} y={70} textAnchor="middle" fontSize={28} fontWeight={700} fill="#6B5B3E" style={{fontFamily: FONT}}>Nomination</text>
  </g>
);

export const Gauge: React.FC<{v: number; frame: number; pin?: boolean; mouth: number}> = ({v, frame, pin = true, mouth}) => {
  const a = -180 + (v / 1200) * 180, r = 380;   // 0 to 1,200 across the half circle
  const tip = [540 + Math.cos((a * Math.PI) / 180) * r, 1000 + Math.sin((a * Math.PI) / 180) * r];
  return (
    <g>
      <path d={`M ${540 - r} 1000 A ${r} ${r} 0 0 1 ${540 + r} 1000`} stroke="#2A3560" strokeWidth={70} fill="none" />
      <path d={`M ${540 - r} 1000 A ${r} ${r} 0 0 1 ${tip[0]} ${tip[1]}`} stroke={GOLD} strokeWidth={70} fill="none" />
      {[0, 300, 600, 900, 1200].map((x) => { const b = (-180 + (x / 1200) * 180) * Math.PI / 180;
        return <text key={x} x={540 + Math.cos(b) * (r + 80)} y={1000 + Math.sin(b) * (r + 80) + 14} textAnchor="middle" fontSize={36} fill={SOFT} style={{fontFamily: FONT}}>{x}</text>; })}
      <line x1={540} y1={1000} x2={tip[0]} y2={tip[1]} stroke={PAPER} strokeWidth={14} strokeLinecap="round" />
      <circle cx={540} cy={1000} r={30} fill={PAPER} />
      <text x={540} y={930} textAnchor="middle" fontSize={170} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{Math.round(v)}</text>
      {pin && <Pin x={tip[0]} y={tip[1] - 150} size={110} mood={v > 600 ? 'wow' : 'happy'} pose="up" mouth={mouth} frame={frame} />}
    </g>
  );
};

export const LetterNine: React.FC<EpProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const mouth = p.speaking.some(([a, b]) => t >= a && t < b) ? p.mouth[frame] ?? 0 : 0;
  const k = (s: string) => t - S[s].start, len = (s: string) => S[s].end - S[s].start, at = (s: string) => within(t, S[s]);
  const rounds: {cutoff: number; label: string; size: string}[] = p.data?.rounds ?? [];
  const fc = p.data?.forecast ?? {pct: 90, cutoff: 688, low: 593, high: 783, week: 'Jan 4 to 8'};

  // HOOK: the envelope slides along the counter; a gold +600 slams down in a burst of steam
  const hook = () => {
    const lk = k('hook');
    const slide = interpolate(lk, [0, 0.45], [1, 0], {...clamp, easing: Easing.out(Easing.cubic)});
    const slam = spring({frame: (lk - 0.5) * fps, fps, config: {damping: 8, stiffness: 160}});
    const shake = lk > 0.5 && lk < 0.8 ? Math.sin(lk * 100) * 14 * (0.8 - lk) / 0.3 : 0;
    return (
      <AbsoluteFill style={{transform: `translate(${shake}px, ${shake * 0.5}px) scale(${interpolate(lk, [0, len('hook')], [1.05, 1.15], clamp)})`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Kitchen frame={frame} dim={0.3} />
          <Envelope x={540 + slide * 700} y={1130} s={1.4} rot={-4 + slide * 10} />
          {lk > 0.5 && [...Array(18)].map((_, i) => { const q = Math.min(1, (lk - 0.5) * 1.6), a = (i / 18) * Math.PI * 2;
            return <circle key={i} cx={540 + Math.cos(a) * 260 * q} cy={1110 + Math.sin(a) * 160 * q} r={40 + 50 * q} fill="#FFFFFF" opacity={0.25 * (1 - q)} />; })}
          <g transform={`translate(560 1110) rotate(-12) scale(${lerp(slam, 3, 1)})`} opacity={Math.min(1, slam * 1.6)}>
            <rect x={-200} y={-90} width={400} height={180} rx={20} fill="none" stroke={GOLD} strokeWidth={14} />
            <text x={0} y={52} textAnchor="middle" fontSize={150} fontWeight={700} fill={GOLD} style={{fontFamily: FONT}}>+600</text>
          </g>
        </svg>
        <Pop words={['One', 'letter.', '+600', 'points.']} k={lk} fps={fps} top={380} size={108} gold={[2, 3]} delay={0.7} />
      </AbsoluteFill>
    );
  };

  // MEET: Rosa at the end of a late shift opens the mail; Pin peeks out of the pot
  const meet = () => {
    const lk = k('meet');
    const reveal = lk > len('meet') * 0.62;
    const peek = interpolate(lk, [0.6, 1.2], [0, 1], {...clamp, easing: ease});
    return (
      <AbsoluteFill style={{transform: `scale(${interpolate(lk, [0, len('meet')], [1, 1.08], clamp)})`, transformOrigin: '400px 1000px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Kitchen frame={frame} />
          <Person look={CAST.rosa} x={390} y={1000} pose={reveal ? 'up' : 'hold'} face={reveal ? 'joy' : 'tired'} frame={frame} />
          <rect x={290} y={1000} width={200} height={230} rx={20} fill="#F4F1EA" opacity={0.92} />{/* her apron */}
          {!reveal && <Envelope x={540} y={1110} s={0.55} rot={-8} open={interpolate(lk, [0.8, 1.6], [0, 1], clamp)} />}
          <g transform={`translate(825 ${1100 - peek * 120})`}><Pin x={0} y={0} size={110} mood={reveal ? 'wow' : 'happy'} pose={reveal ? 'up' : 'rest'} mouth={mouth} frame={frame} /></g>
          <rect x={745} y={1052} width={160} height={18} rx={9} fill="#C3C8D6" /><rect x={760} y={1070} width={130} height={100} rx={14} fill="#A3A9BA" />
          <ExampleTag name="Rosa" x={90} y={1500} o={interpolate(lk, [0.2, 0.5], [0, 1], clamp)} />
        </svg>
      </AbsoluteFill>
    );
  };

  // GAUGE: Core 106 + skills 13 = 119, then the nomination's 600 sends it to 719
  const gauge = () => {
    const lk = k('gauge');
    const gl = p.lines.filter((l) => l.scene === 'gauge'), hit = ((gl[2] as any)?.parts?.[1]?.start ?? S.gauge.start + len('gauge') * 0.5) - S.gauge.start;
    const jump = interpolate(lk, [hit - 0.1, hit + 0.5], [0, 1], {...clamp, easing: Easing.out(Easing.back(1.4))});   // lands on 'becomes seven nineteen'
    const v = interpolate(lk, [0, 0.8], [0, 119], {...clamp, easing: ease}) + 600 * jump;
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><radialGradient id="g9" cx="0.5" cy="0.5" r="0.7"><stop offset="0" stopColor="#24387A" /><stop offset="1" stopColor={INK} /></radialGradient></defs>
          <rect width={W} height={H} fill="url(#g9)" />
          {jump > 0 && jump < 1 && [...Array(24)].map((_, i) => <circle key={i} cx={540 + (random(`sx${i}`) - 0.5) * 900 * jump} cy={700 - random(`sy${i}`) * 500 * jump} r={6} fill={GOLD} opacity={1 - jump} />)}
          <Gauge v={v} frame={frame} mouth={mouth} />
          <g opacity={interpolate(lk, [0.3, 0.7], [0, 1], clamp) * (1 - jump * 0.6)}>
            <rect x={140} y={1080} width={800} height={110} rx={24} fill="#16224A" />
            <text x={540} y={1150} textAnchor="middle" fontSize={44} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Core 106 + Skills 13 = 119</text>
          </g>
          <g opacity={jump} transform={`translate(0 ${(1 - jump) * 40})`}>
            <rect x={90} y={1210} width={900} height={110} rx={24} fill={PAPER} />
            <text x={540} y={1280} textAnchor="middle" fontSize={38} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>IRCC: a nomination = 600 points</text>
          </g>
        </svg>
      </AbsoluteFill>
    );
  };

  // PROVINCE: a row of doors, one for each province or territory's program; one lights up and sends the letter
  const province = () => {
    const lk = k('province');
    const lit = 4, send = interpolate(lk, [1.0, 2.2], [0, 1], {...clamp, easing: ease});
    return (
      <AbsoluteFill style={{transform: `translateX(${interpolate(lk, [0, len('province')], [40, -40], clamp)}px)`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#1B2A5E" />
          <text x={540} y={500} textAnchor="middle" fontSize={56} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Provinces and territories</text>
          <text x={540} y={560} textAnchor="middle" fontSize={38} fill={SOFT} style={{fontFamily: FONT}}>run their own nominee programs</text>
          {[...Array(9)].map((_, i) => { const x = 60 + i * 110, on = i === lit && lk > 0.6;
            return <g key={i}><rect x={x} y={680} width={90} height={170} rx={10} fill={on ? GOLD : '#2E3F78'} /><circle cx={x + 72} cy={770} r={6} fill={on ? INK : SOFT} />
              {on && <rect x={x - 20} y={660} width={130} height={210} rx={16} fill={GOLD} opacity={0.25 + 0.15 * Math.sin(lk * 8)} />}</g>; })}
          <Envelope x={lerp(send, 60 + lit * 110 + 45, 540)} y={lerp(send, 760, 1120)} s={lerp(send, 0.25, 0.8)} rot={lerp(send, 0, -6)} />
          <Person look={CAST.rosa} x={760} y={1660} scale={0.6} pose={send > 0.9 ? 'up' : 'rest'} face={send > 0.9 ? 'smile' : 'calm'} frame={frame} />
          <ExampleTag name="Rosa" x={90} y={1540} />
        </svg>
        <div style={{position: 'absolute', left: 90, width: 900, top: 900, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 42, lineHeight: 1.3, color: GOLD, opacity: interpolate(lk, [len('province') * 0.5, len('province') * 0.6], [0, 1], clamp)}}>
          IRCC: ask provinces and territories<br />to consider you, while in the pool
        </div>
      </AbsoluteFill>
    );
  };

  // BARS: the reset; the kitchen dims, three nominee cutoffs rise out of the steam
  const bars = () => {
    const lk = k('bars'), ls = p.lines.filter((l) => l.scene === 'bars');
    const shake = lk < 0.3 ? Math.sin(lk * 120) * 18 : 0;
    return (
      <AbsoluteFill style={{transform: `translate(${shake}px, 0)`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Kitchen frame={frame} dim={0.85} />
          {rounds.map((r, i) => {
            const st = ls[i + 1] ? ls[i + 1].start - 0.2 : S.bars.start + 0.8 + i * 0.8;
            const g = interpolate(t, [st, st + 0.7], [0, 1], {...clamp, easing: ease});
            const h = (r.cutoff - 550) * 2.4 * g, x = 150 + i * 300;   // tallest (761) tops out below the headline
            return (<g key={i}>
              {[...Array(5)].map((_, j) => <circle key={j} cx={x + 90 + Math.sin(t * 2 + j) * 20} cy={1230 - h - 40 - j * 50 * g} r={40 + j * 12} fill="#FFFFFF" opacity={0.06 * g} />)}
              <rect x={x} y={1230 - h} width={180} height={h} rx={16} fill={i === rounds.length - 1 ? GOLD : '#E7E9F0'} opacity={0.92} />
              <text x={x + 90} y={1210 - h} textAnchor="middle" fontSize={68} fontWeight={700} fill={PAPER} opacity={g} style={{fontFamily: FONT}}>{r.cutoff}</text>
              <text x={x + 90} y={1300} textAnchor="middle" fontSize={32} fontWeight={700} fill={PAPER} opacity={g} style={{fontFamily: FONT}}>{r.label}</text>
              <text x={x + 90} y={1345} textAnchor="middle" fontSize={30} fill={SOFT} opacity={g} style={{fontFamily: FONT}}>{r.size}</text>
            </g>);
          })}
          <rect width={W} height={H} fill="#fff" opacity={interpolate(lk, [0, 0.12], [0.8, 0], clamp)} />
          {(() => { const st = ls[4]?.start ?? S.bars.end - 4, o = interpolate(t, [st, st + 0.5], [0, 1], clamp), cut = interpolate(t, [st + 1.2, st + 2.0], [0, 1], {...clamp, easing: ease});
            return <g opacity={o}>
              <rect x={70} y={1410} width={940} height={150} rx={28} fill={PAPER} />
              <text x={540} y={1478} textAnchor="middle" fontSize={50} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{rounds[rounds.length - 1]?.cutoff} − 600 = {cut > 0.98 ? (rounds[rounds.length - 1]?.cutoff ?? 600) - 600 : '?'}</text>
              <text x={540} y={1530} textAnchor="middle" fontSize={34} fill="#4A5572" style={{fontFamily: FONT}}>the lowest score in December, before the nomination</text>
            </g>; })()}
        </svg>
        <Pop words={['The', 'last', '3', 'nominee', 'rounds']} k={lk} fps={fps} top={380} size={84} gold={[3, 4]} />
      </AbsoluteFill>
    );
  };

  // FORECAST: the dial; the range as big as the headline; "DrawSight estimate" on screen the whole time
  const forecast = () => {
    const lk = k('forecast');
    const sweep = interpolate(lk, [0.2, 1.4], [0, fc.pct / 100], {...clamp, easing: ease});
    const not = interpolate(lk, [len('forecast') * 0.62, len('forecast') * 0.72], [0, 1], clamp);
    const r = 260, a = -90 + sweep * 360;
    const end = [540 + Math.cos((a * Math.PI) / 180) * r, 820 + Math.sin((a * Math.PI) / 180) * r];
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><radialGradient id="f9" cx="0.5" cy="0.4" r="0.7"><stop offset="0" stopColor="#24387A" /><stop offset="1" stopColor={INK} /></radialGradient></defs>
          <rect width={W} height={H} fill="url(#f9)" />
          <rect x={290} y={370} width={500} height={64} rx={32} fill={GOLD} />
          <text x={540} y={414} textAnchor="middle" fontSize={36} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>DrawSight estimate</text>
          <text x={540} y={500} textAnchor="middle" fontSize={40} fill={SOFT} style={{fontFamily: FONT}}>Nominee round · {fc.week}</text>
          <circle cx={540} cy={820} r={r} stroke="#2A3560" strokeWidth={50} fill="none" />
          <path d={`M 540 ${820 - r} A ${r} ${r} 0 ${sweep > 0.5 ? 1 : 0} 1 ${end[0]} ${end[1]}`} stroke={GOLD} strokeWidth={50} fill="none" strokeLinecap="round" />
          <text x={540} y={860} textAnchor="middle" fontSize={140} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{Math.round(sweep * 100)}%</text>
          <text x={540} y={1180} textAnchor="middle" fontSize={64} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Cutoff around {fc.cutoff}</text>
          <text x={540} y={1260} textAnchor="middle" fontSize={64} fontWeight={700} fill={GOLD} style={{fontFamily: FONT}}>Range {fc.low} to {fc.high}</text>
          <g opacity={not} transform={`translate(0 ${(1 - not) * 40})`}>
            <rect x={110} y={1300} width={860} height={90} rx={22} fill={PAPER} />
            <text x={540} y={1360} textAnchor="middle" fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Not the bar for everyone</text>
          </g>
          <Pin x={900} y={1100} size={110} mood="happy" pose="point" lean={-12} mouth={mouth} frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };


  // HOW: the two ways in, side by side: apply to a province's stream, or show interest in your profile and wait for a notification
  const how = () => {
    const lk = k('how'), ls = p.lines.filter((l) => l.scene === 'how');
    const on = (i: number, d = 0.5) => interpolate(t, [(ls[i]?.start ?? S.how.start + i * 3) - 0.2, (ls[i]?.start ?? S.how.start + i * 3) + d], [0, 1], {...clamp, easing: ease});
    const accept = on(4), notif = on(3);
    return (
      <AbsoluteFill style={{transform: `scale(${interpolate(lk, [0, len('how')], [1, 1.05], clamp)})`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Kitchen frame={frame} dim={0.55} />
          {/* way 1: a province's Express Entry stream */}
          <g opacity={on(1)} transform={`translate(${lerp(on(1), -200, 0)} 0)`}>
            <rect x={60} y={420} width={460} height={560} rx={30} fill="#16224A" stroke={GOLD} strokeWidth={6} />
            <circle cx={120} cy={480} r={36} fill={GOLD} /><text x={120} y={496} textAnchor="middle" fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>1</text>
            <text x={172} y={494} fontSize={34} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Apply to a stream</text>
            <rect x={110} y={560} width={360} height={240} rx={18} fill="#24387A" />
            {[0, 1, 2].map((j) => <g key={j}><rect x={140} y={600 + j * 64} width={30} height={30} rx={6} fill="none" stroke={PAPER} strokeWidth={4} />
              {on(1, 0.4 + j * 0.5) > 0.9 && <path d={`M 146 ${615 + j * 64} L 154 ${624 + j * 64} L 168 ${606 + j * 64}`} stroke={GREEN} strokeWidth={5} fill="none" />}
              <rect x={190} y={608 + j * 64} width={220 - j * 30} height={14} rx={7} fill="#5B6FA8" /></g>)}
            <text x={290} y={870} textAnchor="middle" fontSize={32} fill={SOFT} style={{fontFamily: FONT}}>if you meet its requirements</text>
            <text x={290} y={920} textAnchor="middle" fontSize={32} fill={SOFT} style={{fontFamily: FONT}}>(Express Entry stream)</text>
          </g>
          {/* way 2: interest in the profile, then a notification of interest */}
          <g opacity={on(2)} transform={`translate(${lerp(on(2), 200, 0)} 0)`}>
            <rect x={560} y={420} width={460} height={560} rx={30} fill="#16224A" stroke={GOLD} strokeWidth={6} />
            <circle cx={620} cy={480} r={36} fill={GOLD} /><text x={620} y={496} textAnchor="middle" fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>2</text>
            <text x={672} y={494} fontSize={34} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Show interest</text>
            <rect x={610} y={560} width={360} height={110} rx={18} fill="#24387A" />
            <text x={790} y={605} textAnchor="middle" fontSize={30} fill={SOFT} style={{fontFamily: FONT}}>Your profile: PNP interest</text>
            <text x={790} y={648} textAnchor="middle" fontSize={34} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>One province · or all</text>
            <g opacity={notif} transform={`translate(0 ${(1 - notif) * 30})`}>
              <rect x={610} y={700} width={360} height={150} rx={18} fill={PAPER} />
              <text x={790} y={750} textAnchor="middle" fontSize={30} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Notification of interest</text>
              <text x={790} y={800} textAnchor="middle" fontSize={28} fill={RED} style={{fontFamily: FONT}}>Not a nomination yet</text>
            </g>
          </g>
          {/* then: nominated, accept it within 30 days */}
          <g opacity={accept} transform={`translate(0 ${(1 - accept) * 40})`}>
            <rect x={160} y={1020} width={760} height={150} rx={30} fill={PAPER} />
            <text x={540} y={1080} textAnchor="middle" fontSize={40} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Nominated: accept it in your account</text>
            <rect x={380} y={1100} width={320} height={56} rx={28} fill={GREEN} />
            <text x={540} y={1140} textAnchor="middle" fontSize={34} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>within 30 days</text>
          </g>
          <Person look={CAST.rosa} x={900} y={1640} scale={0.5} pose={accept > 0.5 ? 'up' : 'chin'} face={accept > 0.5 ? 'smile' : 'calm'} frame={frame} />
          <Pin x={150} y={1330} size={100} mood="happy" pose="point" lean={8} mouth={mouth} frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };

  // RECAP: the three things to remember, as a card to screenshot
  const recap = () => {
    const lk = k('recap');
    const rows = ['A nomination adds 600 CRS points (once)', 'From a province: apply to a stream, or show interest', 'Nominee cutoffs already include the 600'];
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Kitchen frame={frame} dim={0.7} />
          <rect x={70} y={430} width={940} height={720} rx={40} fill={PAPER} />
          <text x={540} y={520} textAnchor="middle" fontSize={52} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Remember this</text>
          {rows.map((r, i) => { const o = interpolate(lk, [0.6 + i * 1.3, 1.0 + i * 1.3], [0, 1], clamp);
            return <g key={i} opacity={o}><circle cx={150} cy={630 + i * 170} r={40} fill={GOLD} />
              <path d={`M 130 ${630 + i * 170} L 146 ${646 + i * 170} L 172 ${614 + i * 170}`} stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" />
              <foreignObject x={210} y={590 + i * 170} width={760} height={120}><div style={{fontFamily: FONT, fontSize: 40, fontWeight: 700, color: INK, lineHeight: 1.2}}>{r}</div></foreignObject></g>; })}
          <Person look={CAST.rosa} x={860} y={1640} scale={0.5} pose="wave" face="smile" frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };

  const end = p.duration - t;
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {at('hook') && hook()}
      {at('meet') && meet()}
      {at('gauge') && gauge()}
      {at('how') && how()}
      {at('recap') && recap()}
      {at('bars') && bars()}
      {at('forecast') && forecast()}
      {at('ask') && <AskScene k={k('ask')} frame={frame} fps={fps} text="Did you know a nomination was worth 600?" sub="Yes or no, in the comments" mouth={mouth} />}
      {at('outro') && <Outro k={k('outro')} end={end} frame={frame} fps={fps} mouth={mouth} follow="Follow for next week's forecast, for every round." legal={p.legal} />}
      {(() => { const ch = at('gauge') ? '1. What a nomination is' : at('how') ? '2. How you get one' : at('bars') ? '3. Why nominee cutoffs look high' : at('forecast') ? "4. What's next" : null;
        return ch && <div style={{position: 'absolute', left: 0, width: W, top: 230, display: 'flex', justifyContent: 'center'}}>
          <div style={{background: 'rgba(10,16,48,0.88)', border: `4px solid ${GOLD}`, borderRadius: 40, padding: '10px 32px', fontFamily: FONT, fontWeight: 700, fontSize: 42, color: PAPER}}>{ch}</div></div>; })()}
      {!at('outro') && !at('gauge') && !at('how') && !at('bars') && !at('forecast') && <BrandBug />}
      {!at('outro') && !at('ask') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={at('forecast') ? 1430 : at('bars') ? 1590 : at('how') ? 1200 : at('recap') ? 1290 : 1340} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const letterSample: EpProps = {duration: 8, scenes: {hook: sp(0, 1), meet: sp(1, 2), gauge: sp(2, 3), province: sp(3, 4), bars: sp(4, 5), forecast: sp(5, 6), ask: sp(6, 7), outro: sp(7, 8)},
  mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice']};
