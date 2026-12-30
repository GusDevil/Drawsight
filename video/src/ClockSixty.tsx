import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BLUE, BrandBug, CAST, Cap, Captions, Confetti, ExampleTag, GREEN, H, Outro, Person, Pin, Pop, RED, Span, W, clamp, ease, lerp, mix, setShapes, within} from './kit';
import {Bed, Bedroom, Clock, Phone, WorldMap} from './HeroSixty';

// "The 60-day clock" v3 (tools/episodes.py: clock): Aminata's 60 days as a countdown story. Joy, the clock, the paperwork, the one
// document that sinks people, the twist (she asked early, IRCC's own tip), submitted with days to spare, and the two ways out.
type Line = {scene: string; text: string; start: number; end: number};
export type ClockProps = {duration: number; scenes: Record<string, Span>; mouth: number[]; shapes?: number[]; captions: Cap[]; speaking: [number, number][];
  lines: Line[]; source: string; legal: string[]};

const DOCS = [
  {label: 'Passport', line: 'The same one as in your profile', icon: 'P'},
  {label: 'Proof of work experience', line: 'Reference letters from employers', icon: 'W'},
  {label: 'Proof of funds', line: 'Most applicants show they can support themselves', icon: '$'},
  {label: 'Medical exam', line: 'From an IRCC panel physician, close to when you apply', icon: '+'},
  {label: 'Translations', line: 'Certified, for anything not in English or French', icon: 'T'},
];

export const Desk: React.FC<{frame: number; face: 'determined' | 'worried' | 'smile' | 'calm'; glow?: number}> = ({frame, face, glow = 0.12}) => (
  <g>
    <Person look={CAST.aminata} x={540} y={1260} pose="type" face={face} frame={frame} sitting />
    <rect x={60} y={1420} width={960} height={40} rx={10} fill="#6B4A33" />
    <rect x={90} y={1460} width={30} height={260} fill="#4E3524" /><rect x={960} y={1460} width={30} height={260} fill="#4E3524" />
    <path d="M 380 1420 L 700 1420 L 680 1250 L 400 1250 Z" fill="#AEB7CC" />
    <ellipse cx={540} cy={1170} rx={260} ry={150} fill="#9DB8FF" opacity={glow} />
    <circle cx={540} cy={1335} r={18} fill="#E9EDF5" />
    <rect x={740} y={1350} width={90} height={70} rx={10} fill={PAPER} /><path d="M 830 1365 Q 865 1385 830 1405" stroke={PAPER} strokeWidth={10} fill="none" />
  </g>
);

export const Office: React.FC<{tint?: number}> = ({tint = 0}) => (
  <g>
    <defs><linearGradient id="office3" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={mix('#2A3A6E', '#E9B98A', tint)} /><stop offset="1" stopColor={mix('#18244A', '#C7835A', tint)} /></linearGradient></defs>
    <rect width={W} height={H} fill="url(#office3)" />
    <rect x={120} y={430} width={300} height={380} rx={14} fill={mix('#3B4C86', '#F6D6A8', tint)} />
    <rect x={140} y={450} width={260} height={340} rx={8} fill={mix('#0B1230', '#FFE2B0', tint)} />
    {[...Array(14)].map((_, i) => <circle key={i} cx={150 + random(`st${i}`) * 240} cy={460 + random(`sy${i}`) * 200} r={2 + random(`sr${i}`) * 2} fill={PAPER} opacity={0.6 * (1 - tint)} />)}
  </g>
);

export const Card: React.FC<{x: number; y: number; w: number; label: string; line: string; icon: string; o: number; hi: number}> = ({x, y, w, label, line, icon, o, hi}) => (
  <g transform={`translate(${x} ${y})`} opacity={o}>
    <rect x={0} y={0} width={w} height={150} rx={24} fill={PAPER} stroke={GOLD} strokeWidth={hi * 6} />
    <circle cx={78} cy={75} r={48} fill={mix('#DCE3F2', GOLD, hi)} />
    <text x={78} y={92} textAnchor="middle" fontSize={50} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{icon}</text>
    <text x={150} y={66} fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{label}</text>
    <text x={150} y={114} fontSize={30} fill="#45506E" style={{fontFamily: FONT}}>{line}</text>
  </g>
);

export const ClockSixty: React.FC<ClockProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const talking = p.speaking.some(([a, b]) => t >= a && t < b);
  const mouth = talking ? p.mouth[frame] ?? 0 : 0;
  const k = (s: string) => t - S[s].start, len = (s: string) => S[s].end - S[s].start;
  const at = (s: string) => within(t, S[s]);
  const lines = (s: string) => p.lines.filter((l) => l.scene === s);

  // HOOK: the phone buzzes in the dark, a red 60 slams in behind it
  const hook = () => {
    const lk = k('hook');
    const buzz = lk < 0.5 ? Math.sin(lk * 120) * 10 * (0.5 - lk) : 0;
    const slam = spring({frame: (lk - 0.5) * fps, fps, config: {damping: 8, stiffness: 150}});
    const push = interpolate(lk, [0, len('hook')], [1, 1.18], clamp);
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#050915" />
          <g transform={`translate(540 860) scale(${lerp(slam, 3, 1.15) * push})`} opacity={Math.min(1, slam * 1.6)}>
            <text x={0} y={190} textAnchor="middle" fontSize={620} fontWeight={700} fill={RED} opacity={0.7} style={{fontFamily: FONT}}>60</text>
          </g>
          <g transform={`translate(${buzz} 0) scale(${push})`} style={{transformOrigin: '540px 960px'}}>
            <Phone x={540} y={1010} w={420} glow={1} rot={-4}>
              <text x={0} y={-300} textAnchor="middle" fontSize={110} fontWeight={300} fill={PAPER}>6:02</text>
            </Phone>
          </g>
          {/* the hook: the notification drops out of the phone, big enough to read at a glance */}
          {(() => { const d = spring({frame: (lk - 0.25) * fps, fps, config: {damping: 12, stiffness: 140}});
            return <g transform={`translate(${540 + buzz} ${lerp(d, 900, 790)}) rotate(-2) scale(${lerp(d, 0.5, 1)})`} opacity={Math.min(1, d * 2)}>
              <rect x={-440} y={-110} width={880} height={220} rx={40} fill={PAPER} />
              <rect x={-400} y={-70} width={90} height={90} rx={22} fill={BLUE} /><text x={-355} y={-7} textAnchor="middle" fontSize={56} fill={PAPER}>✉</text>
              <text x={-285} y={-38} fontSize={34} fontWeight={700} fill="#4A5572" style={{fontFamily: FONT}}>Mail · now</text>
              <text x={-285} y={30} fontSize={70} fontWeight={800} fill={INK} style={{fontFamily: FONT}}>Invitation to apply</text>
              <text x={-285} y={80} fontSize={30} fill="#4A5572" style={{fontFamily: FONT}}>Express Entry · example</text>
            </g>; })()}
        </svg>
        <Pop words={['60', 'days.', 'Starting', 'now.']} k={lk} fps={fps} top={330} size={110} gold={[0, 1]} delay={0.6} />
      </AbsoluteFill>
    );
  };

  // JOY and WHAT: the bedroom; Aminata celebrates, then the room freezes grey and the clock slams in
  const room = (s: 'joy' | 'what') => {
    const lk = k(s), joy = s === 'joy';
    const enter = joy ? interpolate(lk, [0, 0.28], [1, 0], clamp) : 0;
    const freeze = joy ? 0 : interpolate(lk, [0, 0.15], [0, 1], clamp);
    const ft = joy ? frame : Math.round(S.what.start * fps);
    const pinPop = joy ? spring({frame: (lk - 0.4) * fps, fps, config: {damping: 9, stiffness: 160}}) : 1;
    const spin = joy ? interpolate(lk, [0.9, 1.5], [0, 1], {...clamp, easing: ease}) : 0;
    const slam = spring({frame: lk * fps, fps, config: {damping: 7, stiffness: 140}});
    const shake = !joy && lk < 0.35 ? Math.sin(lk * 90) * 18 * (0.35 - lk) / 0.35 : 0;
    const card = interpolate(lk, [len('what') * 0.45, len('what') * 0.45 + 0.4], [0, 1], clamp);
    return (
      <AbsoluteFill style={{transform: `translateX(${enter * W}px) translate(${shake}px, ${shake * 0.6}px)`, filter: enter > 0.02 ? `blur(${enter * 40}px)` : undefined}}>
        <AbsoluteFill style={{filter: freeze ? `grayscale(${freeze}) brightness(${1 - 0.55 * freeze})` : undefined, transform: `scale(${joy ? 1 + interpolate(lk, [0, len('joy')], [0, 0.08], clamp) : 1.08})`, transformOrigin: '430px 1000px'}}>
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
            <Bedroom warm={0.35} lamp={1} frame={ft} />
            <Bed warm={0.35} frame={ft} />
            <Person look={CAST.aminata} x={420} y={1000} pose="up" face="joy" frame={ft} />
            <Pin x={530} y={790} size={150} pop={pinPop} spin={spin} mood="wow" pose={joy ? 'up' : 'rest'} mouth={joy ? mouth : 0} frame={ft} />
            {joy && lk > 0.4 && <Confetti t={lk - 0.4} cx={420} cy={760} />}
            <ExampleTag name="Aminata" x={560} y={1180} o={interpolate(lk, [0.2, 0.5], [0, 1], clamp)} />
          </svg>
        </AbsoluteFill>
        {!joy && (
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{position: 'absolute'}}>
            <rect width={W} height={H} fill="#000" opacity={0.4 * slam} />
            <g transform={`translate(540 ${lerp(card, 820, 700)}) scale(${lerp(slam, 2.6, 1) * lerp(card, 1, 0.72)})`} opacity={Math.min(1, slam * 2)}>
              <Clock x={0} y={0} r={330} t={lk} color={RED} left={interpolate(lk, [0.4, len('what')], [1, 0.96], clamp)} />
            </g>
            <g opacity={card} transform={`translate(0 ${(1 - card) * 60})`}>
              <rect x={90} y={1000} width={900} height={200} rx={28} fill={PAPER} />
              <text x={540} y={1080} textAnchor="middle" fontSize={44} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Your full PR application</text>
              <text x={540} y={1140} textAnchor="middle" fontSize={36} fill="#45506E" style={{fontFamily: FONT}}>IRCC: the invitation is valid for 60 days only</text>
            </g>
          </svg>
        )}
      </AbsoluteFill>
    );
  };

  // FORM: Day 59, the laptop; the checklist unrolls out of the screen like a receipt
  const form = () => {
    const lk = k('form');
    const tear = interpolate(lk, [0.1, 0.7], [0, 1], {...clamp, easing: Easing.in(Easing.quad)});
    const roll = interpolate(lk, [len('form') * 0.45, len('form') * 0.85], [0, 1], {...clamp, easing: ease});
    return (
      <AbsoluteFill style={{transform: `scale(${interpolate(lk, [0, len('form')], [1.06, 1], clamp)})`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Office />
          <g transform="translate(790 560)">
            <rect x={-130} y={-150} width={260} height={300} rx={20} fill={PAPER} />
            <rect x={-130} y={-150} width={260} height={70} rx={20} fill={RED} />
            <text x={0} y={-102} textAnchor="middle" fontSize={34} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>DAY</text>
            <text x={0} y={90} textAnchor="middle" fontSize={150} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>59</text>
            <g transform={`translate(${tear * -300} ${-80 + tear * tear * 700}) rotate(${-tear * 50})`} opacity={1 - tear}>
              <rect x={-130} y={0} width={260} height={230} rx={14} fill="#FFFDF7" stroke="#E4DCCB" strokeWidth={3} />
              <text x={0} y={170} textAnchor="middle" fontSize={150} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>60</text>
            </g>
          </g>
          <Desk frame={frame} face="determined" glow={0.12 + 0.05 * Math.sin(lk * 5)} />
          {/* the checklist rolls up out of the laptop */}
          <g transform={`translate(390 ${1250 - roll * 520})`} opacity={roll > 0 ? 1 : 0}>
            <rect x={0} y={0} width={300} height={roll * 520} fill="#FFFDF7" stroke="#E4DCCB" strokeWidth={3} />
            <text x={150} y={60} textAnchor="middle" fontSize={36} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Your checklist</text>
            {[...Array(6)].map((_, i) => (110 + i * 66 < roll * 520) && (
              <g key={i}><rect x={30} y={100 + i * 66} width={34} height={34} rx={6} fill="none" stroke={INK} strokeWidth={4} />
                <rect x={80} y={110 + i * 66} width={120 + random(`l${i}`) * 80} height={14} rx={7} fill="#C9D0E0" /></g>))}
          </g>
          <ExampleTag name="Aminata" x={90} y={1500} />
        </svg>
        <div style={{position: 'absolute', left: 90, width: 560, top: 380, fontFamily: FONT, fontWeight: 700, fontSize: 56, color: PAPER, textShadow: '0 4px 20px rgba(0,0,0,0.6)', opacity: interpolate(lk, [0.3, 0.7], [0, 1], clamp)}}>
          IRCC: start the form right away
        </div>
      </AbsoluteFill>
    );
  };

  // PAPERS: the documents fly in one by one, each with its one plain line
  const papers = () => {
    const lk = k('papers'), ls = lines('papers');
    const cur = ls.reduce((n, l, i) => (t >= l.start - 0.2 ? i : n), 0);
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><linearGradient id="pap" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#F3EBDA" /><stop offset="1" stopColor="#E4D6BC" /></linearGradient></defs>
          <rect width={W} height={H} fill="url(#pap)" />
          {[...Array(26)].map((_, i) => {   // loose sheets drifting behind: the paperwork pile-up
            const a = random(`pa${i}`) * Math.PI * 2, r = 380 + random(`pr${i}`) * 420;
            const x = 540 + Math.cos(a + lk * 0.35) * r, y = 960 + Math.sin(a + lk * 0.35) * r * 1.2;
            return <rect key={i} x={x - 50} y={y - 64} width={100} height={128} rx={6} fill="#FFFDF7" stroke="#D8CDB6" strokeWidth={3} opacity={0.75} transform={`rotate(${(a * 57 + lk * 40) % 360} ${x} ${y})`} />;
          })}
          <text x={540} y={420} textAnchor="middle" fontSize={64} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>In the application</text>
          {DOCS.map((d, i) => {
            const st = ls[i] ? ls[i].start - 0.25 : 999;
            const inn = spring({frame: (t - st) * fps, fps, config: {damping: 13, stiffness: 150}});
            const side = i % 2 ? 1 : -1;
            return <Card key={i} x={70 + side * (1 - inn) * 900} y={470 + i * 176} w={870} {...d} o={inn} hi={i === cur ? 1 : 0} />;
          })}
          <Pin x={880} y={1350} size={120} mood="happy" pose="wave" mouth={mouth} frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };

  // CRISIS: the music drops, one sheet stays blank and red
  const crisis = () => {
    const lk = k('crisis');
    const shake = lk < 0.3 ? Math.sin(lk * 120) * 20 : 0;
    const beat = 1 + 0.05 * Math.max(0, Math.sin(lk * 7.5)) ** 8;
    return (
      <AbsoluteFill style={{transform: `translate(${shake}px, ${-shake * 0.5}px)`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><radialGradient id="cr" cx="0.5" cy="0.55" r="0.6"><stop offset="0" stopColor="#4A1E24" /><stop offset="1" stopColor="#0A0710" /></radialGradient></defs>
          <rect width={W} height={H} fill="url(#cr)" />
          <g transform={`translate(540 1030) scale(${beat * interpolate(lk, [0, len('crisis')], [0.9, 1.05], clamp)})`}>
            <rect x={-230} y={-300} width={460} height={600} rx={20} fill="#FFFDF7" />
            <rect x={-230} y={-300} width={460} height={110} rx={20} fill={RED} />
            <text x={0} y={-228} textAnchor="middle" fontSize={40} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>DAY 41</text>
            <text x={0} y={110} textAnchor="middle" fontSize={300} fontWeight={700} fill={RED} opacity={0.85} style={{fontFamily: FONT}}>?</text>
          </g>
          <rect width={W} height={H} fill="#fff" opacity={interpolate(lk, [0, 0.12], [0.85, 0], clamp)} />
        </svg>
        <Pop words={['The', 'one', 'that', 'sinks', 'people.']} k={lk} fps={fps} top={330} size={100} gold={[3]} />
      </AbsoluteFill>
    );
  };

  // MAP: police certificates; the map, then pull back to Aminata, worried
  const map = () => {
    const lk = k('map');
    const pull = interpolate(lk, [len('map') * 0.55, len('map') * 0.75], [0, 1], {...clamp, easing: ease});
    const scale = lerp(pull, 1.7, 1), oy = lerp(pull, 520, 0);
    return (
      <AbsoluteFill style={{transform: `scale(${scale}) translateY(${oy / scale}px)`, transformOrigin: '540px 640px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Office />
          <g transform="translate(70 380)"><rect x={-16} y={-16} width={972} height={518} rx={24} fill="#0A1430" /><WorldMap t={lk} w={940} /></g>
          <g opacity={pull}>
            <rect x={70} y={900} width={940} height={110} rx={20} fill="#0A1430" opacity={0.94} />
            <text x={540} y={950} textAnchor="middle" fontSize={36} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Each country, 6+ months in a row, last 10 years</text>
            <text x={540} y={995} textAnchor="middle" fontSize={36} fill={SOFT} style={{fontFamily: FONT}}>From age 18 · IRCC, canada.ca</text>
          </g>
          <g transform="translate(0 100)" opacity={pull}><Desk frame={frame} face="worried" /></g>
          <g opacity={pull}><Pin x={190} y={1290} size={120} mood="wow" pose="rest" mouth={mouth} frame={frame} /></g>
        </svg>
      </AbsoluteFill>
    );
  };

  // TWIST: a sepia flashback card (6 months earlier, in the pool), then the present: the folder, already done
  const twist = () => {
    const lk = k('twist');
    const back = interpolate(lk, [0, 0.4, len('twist') * 0.55, len('twist') * 0.55 + 0.4], [0, 1, 1, 0], clamp);
    const folder = spring({frame: (lk - len('twist') * 0.55) * fps, fps, config: {damping: 11, stiffness: 120}});
    return (
      <AbsoluteFill>
        <AbsoluteFill style={{filter: `sepia(${back}) brightness(${1 - 0.15 * back})`}}>
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
            <Office tint={0.25 + 0.5 * (1 - back)} />
            <g transform="translate(0 100)"><Desk frame={frame} face={back > 0.5 ? 'determined' : 'smile'} /></g>
            {back > 0.3 && [...Array(4)].map((_, i) => {   // requests flying out, months ago
              const q = ((lk * 0.7 + i * 0.25) % 1);
              return <g key={i} transform={`translate(${540 + q * (i % 2 ? 420 : -420)} ${1150 - q * 650}) rotate(${q * 30})`} opacity={1 - q}>
                <rect x={-50} y={-32} width={100} height={64} rx={6} fill={PAPER} /><path d="M -50 -32 L 0 8 L 50 -32" stroke="#B9A888" strokeWidth={4} fill="none" /></g>;
            })}
            <g transform={`translate(540 ${1130 - folder * 260}) scale(${folder})`}>
              <rect x={-230} y={-150} width={460} height={300} rx={18} fill="#E8B25A" />
              <rect x={-230} y={-190} width={190} height={60} rx={14} fill="#E8B25A" />
              <text x={0} y={-50} textAnchor="middle" fontSize={40} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Police certificates</text>
              <g transform="translate(0 50)"><circle r={62} fill={GREEN} /><path d="M -28 2 L -6 24 L 32 -22" stroke={PAPER} strokeWidth={14} fill="none" strokeLinecap="round" strokeLinejoin="round" /></g>
            </g>
          </svg>
        </AbsoluteFill>
        <div style={{position: 'absolute', left: 140, width: 800, top: 380, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 52, color: INK, background: '#F3E3C2', borderRadius: 18, padding: '18px 0',
          opacity: back, transform: `rotate(-2deg) scale(${0.9 + 0.1 * back})`, boxShadow: '0 10px 30px rgba(0,0,0,0.35)'}}>6 months earlier · in the pool</div>
        <div style={{position: 'absolute', left: 90, width: 900, top: 380, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 44, color: PAPER, background: 'rgba(10,20,48,0.85)', borderRadius: 18, padding: '18px 20px',
          opacity: folder * (1 - back)}}>IRCC: consider asking as soon as your profile is in the pool</div>
      </AbsoluteFill>
    );
  };

  // LATE: if one is still late; the letter of explanation and the proof, an officer decides
  const late = () => {
    const lk = k('late');
    const a = spring({frame: lk * fps, fps, config: {damping: 13}}), b = spring({frame: (lk - 1.2) * fps, fps, config: {damping: 13}}), c = spring({frame: (lk - 2.6) * fps, fps, config: {damping: 9}});
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#1C2A58" />
          <g transform={`translate(${300 - (1 - a) * 600} 900) rotate(-4)`}>
            <rect x={-220} y={-300} width={440} height={600} rx={16} fill="#FFFDF7" />
            <text x={0} y={-220} textAnchor="middle" fontSize={38} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Letter of</text>
            <text x={0} y={-174} textAnchor="middle" fontSize={38} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>explanation</text>
            {[...Array(8)].map((_, i) => <rect key={i} x={-170} y={-120 + i * 46} width={300 - (i % 3) * 50} height={14} rx={7} fill="#C9D0E0" />)}
          </g>
          <g transform={`translate(${790 + (1 - b) * 600} 960) rotate(5)`}>
            <rect x={-200} y={-240} width={400} height={480} rx={16} fill="#EAF2FF" />
            <text x={0} y={-170} textAnchor="middle" fontSize={38} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Proof you tried</text>
            {['Receipt', 'Tracking number', 'Agency reply'].map((s, i) => <g key={s}><circle cx={-140} cy={-80 + i * 90} r={14} fill={GOLD} />
              <text x={-110} y={-68 + i * 90} fontSize={36} fill={INK} style={{fontFamily: FONT}}>{s}</text></g>)}
          </g>
          <g transform={`translate(540 1275) scale(${lerp(c, 2.2, 1)}) rotate(-8)`} opacity={Math.min(1, c * 1.5)}>
            <rect x={-280} y={-60} width={560} height={120} rx={14} fill="none" stroke={RED} strokeWidth={10} />
            <text x={0} y={18} textAnchor="middle" fontSize={56} fontWeight={700} fill={RED} style={{fontFamily: FONT}}>An officer decides</text>
          </g>
        </svg>
      </AbsoluteFill>
    );
  };

  // SUBMIT: fees paid, submit pressed; the room turns warm, the clock turns green at Day 3
  const submit = () => {
    const lk = k('submit');
    const warm = interpolate(lk, [0, 1.4], [0.2, 1], {...clamp, easing: ease});
    const press = interpolate(lk, [0.9, 1.1, 1.3], [1, 0.9, 1], clamp);
    const done = lk > 1.15;
    return (
      <AbsoluteFill style={{transform: `scale(${interpolate(lk, [0, len('submit')], [1.1, 1], {...clamp, easing: ease})})`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Bedroom warm={warm} lamp={0.5} frame={frame} />
          <Bed warm={warm} frame={frame} />
          <Person look={CAST.aminata} x={420} y={1000} pose={done ? 'up' : 'type'} face={done ? 'smile' : 'determined'} frame={frame} />
          <g transform={`translate(560 760) scale(${press})`}>
            <rect x={0} y={0} width={420} height={130} rx={30} fill={done ? GREEN : GOLD} />
            <text x={210} y={84} textAnchor="middle" fontSize={56} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{done ? 'Submitted' : 'Submit'}</text>
          </g>
          <g transform={`translate(820 450) scale(${0.36 + 0.02 * Math.sin(lk * 4)})`}><Clock x={0} y={0} r={330} t={lk} color={mix(RED, GREEN, warm)} left={0.05} label="DAYS LEFT" num="3" /></g>
          <Pin x={250} y={760} size={140} mood="proud" pose="up" mouth={mouth} frame={frame} />
          {done && <Confetti t={lk - 1.15} cx={770} cy={800} />}
          <ExampleTag name="Aminata" x={560} y={1180} />
        </svg>
      </AbsoluteFill>
    );
  };

  // FORK: the two ways out, on two roads
  const fork = () => {
    const lk = k('fork'), ls = lines('fork');
    const second = ls[1] ? t >= ls[1].start - 0.2 : false;
    const l = spring({frame: lk * fps, fps, config: {damping: 13}}), r = spring({frame: (t - ((ls[1]?.start ?? 99) - 0.2)) * fps, fps, config: {damping: 13}});
    const focus = second ? 1 : 0;
    return (
      <AbsoluteFill style={{transform: `translateX(${lerp(interpolate(t, [(ls[1]?.start ?? 99) - 0.4, (ls[1]?.start ?? 99)], [0, 1], {...clamp, easing: ease}), 60, -60)}px)`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><linearGradient id="dusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#24387A" /><stop offset="1" stopColor="#E9A86B" /></linearGradient></defs>
          <rect width={W} height={1100} fill="url(#dusk)" />
          <rect y={1100} width={W} height={820} fill="#2F4B33" />
          <path d="M 470 1920 L 520 1100 L 560 1100 L 610 1920 Z" fill="#6E6A60" />
          <path d="M 520 1300 Q 300 1180 60 1120 L 120 1100 Q 320 1150 540 1260 Z" fill="#6E6A60" />
          <path d="M 560 1300 Q 780 1180 1020 1120 L 960 1100 Q 760 1150 540 1260 Z" fill="#6E6A60" />
          <g transform={`translate(260 ${560 + (1 - l) * 300})`} opacity={l * (second ? 0.55 : 1)}>
            <rect x={-200} y={-200} width={400} height={400} rx={24} fill={PAPER} stroke={RED} strokeWidth={8} />
            <text x={0} y={-120} textAnchor="middle" fontSize={44} fontWeight={700} fill={RED} style={{fontFamily: FONT}}>Miss day 60</text>
            {['The invitation', 'expires. Your', 'profile is removed', 'from the pool.'].map((s, i) => <text key={i} x={0} y={-50 + i * 54} textAnchor="middle" fontSize={38} fill={INK} style={{fontFamily: FONT}}>{s}</text>)}
            <rect x={-12} y={200} width={24} height={320} fill="#5A4636" />
          </g>
          <g transform={`translate(820 ${560 + (1 - (second ? r : 0)) * 300})`} opacity={second ? r : 0}>
            <rect x={-200} y={-200} width={400} height={400} rx={24} fill={PAPER} stroke={GREEN} strokeWidth={8 + focus * 4} />
            <text x={0} y={-120} textAnchor="middle" fontSize={44} fontWeight={700} fill={GREEN} style={{fontFamily: FONT}}>Decline it</text>
            {['Back into', 'the pool. No', 'guarantee of', 'another invitation.'].map((s, i) => <text key={i} x={0} y={-50 + i * 54} textAnchor="middle" fontSize={38} fill={INK} style={{fontFamily: FONT}}>{s}</text>)}
            <rect x={-12} y={200} width={24} height={320} fill="#5A4636" />
          </g>
          <Pin x={540} y={1330} size={170} mood={second ? 'happy' : 'wow'} pose="point" lean={second ? 14 : -14} mouth={mouth} frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };

  const end = p.duration - t;
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {at('hook') && hook()}
      {at('joy') && room('joy')}
      {at('what') && room('what')}
      {at('form') && form()}
      {at('papers') && papers()}
      {at('crisis') && crisis()}
      {at('map') && map()}
      {at('twist') && twist()}
      {at('late') && late()}
      {at('submit') && submit()}
      {at('fork') && fork()}
      {at('ask') && <AskScene k={k('ask')} frame={frame} fps={fps} text="Which document took you longest?" mouth={mouth} />}
      {at('outro') && <Outro k={k('outro')} end={end} frame={frame} fps={fps} mouth={mouth} follow="Save this for your day 60. Follow so you're ready before it comes." legal={p.legal} />}
      {!at('outro') && <BrandBug />}
      {!at('outro') && !at('ask') && !at('crisis') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={at('papers') ? 1400 : at('fork') ? 1560 : at('late') ? 1420 : at('map') ? 1660 : 1340} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const clockSample: ClockProps = {duration: 13, scenes: {hook: sp(0, 1), joy: sp(1, 2), what: sp(2, 3), form: sp(3, 4), papers: sp(4, 5), crisis: sp(5, 6), map: sp(6, 7),
  twist: sp(7, 8), late: sp(8, 9), submit: sp(9, 10), fork: sp(10, 11), ask: sp(11, 12), outro: sp(12, 13)}, mouth: [], captions: [], speaking: [], lines: [], source: 'Source: IRCC, canada.ca', legal: ['Not immigration advice']};
