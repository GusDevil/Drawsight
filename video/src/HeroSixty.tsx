import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';

// Hero episode "The 60-day clock" (tools/hero_episode.py): eight full-frame scenes on the brief's beats, timed by Pin's voice.
// Every shot moves: camera pushes and pulls, a whip pan, a freeze, a split screen, a map pull-back. Pin's mouth follows the
// voice's loudness frame by frame. Aminata is one of DrawSight's example people and is always tagged as an example.

type Span = {start: number; end: number};
export type HeroProps = {duration: number; scenes: Record<string, Span>; mouth: number[]; captions: {start: number; end: number; text: string}[];
  speaking: [number, number][]; checks: number[]; source: string};

const W = 1080, H = 1920;
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const ease = Easing.bezier(0.33, 0, 0.2, 1);
const lerp = (t: number, a: number, b: number) => a + (b - a) * t;
const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
const mix = (a: string, b: string, t: number) => `rgb(${hex(a).map((x, i) => Math.round(lerp(Math.max(0, Math.min(1, t)), x, hex(b)[i]))).join(',')})`;
const RED = '#E0533D', GREEN = '#3FB47A';
const SKIN = '#6E4430', HAIR = '#141212', SHIRT = '#D4983A';   // content/cast.json: aminata

// ---------- Pin, DrawSight's host: a gold map pin with a paper face ----------
const PinFace: React.FC<{mood: string; mouth: number; blink: number}> = ({mood, mouth, blink}) => {
  const eyes = mood === 'wow'
    ? <><circle cx={-28} cy={50} r={17 * Math.max(blink, 0.15)} fill={INK} /><circle cx={28} cy={50} r={17 * Math.max(blink, 0.15)} fill={INK} /></>
    : mood === 'proud'
      ? <><path d="M -42 58 Q -28 42 -14 58" stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" /><path d="M 14 58 Q 28 42 42 58" stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" /></>
      : <><ellipse cx={-28} cy={55} rx={12} ry={17 * blink} fill={INK} /><ellipse cx={28} cy={55} rx={12} ry={17 * blink} fill={INK} /></>;
  const m = Math.max(0, Math.min(1, mouth));
  return (<g>{eyes}
    {m > 0.08
      ? <ellipse cx={0} cy={104} rx={18 + 10 * m} ry={6 + 20 * m} fill={INK} />
      : <path d={mood === 'wow' ? 'M -14 104 Q 0 116 14 104' : 'M -30 98 Q 0 124 30 98'} stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" />}
  </g>);
};

const Pin: React.FC<{x: number; y: number; size: number; mouth?: number; mood?: string; pose?: string; spin?: number; lean?: number; frame: number; pop?: number}> =
  ({x, y, size, mouth = 0, mood = 'happy', pose = 'rest', spin = 0, lean = 0, frame, pop = 1}) => {
  const s = size / 300 * pop;
  const blink = (frame % 97) < 4 ? 0.1 : 1;
  const breath = 1 + 0.015 * Math.sin(frame / 14);
  const arm = (side: number) => {
    const wave = Math.sin(frame / 3.2) * 26;
    const tips: Record<string, [number, number]> = {rest: [170 * side, 150], up: [150 * side, -40], point: side > 0 ? [205, 70] : [-170, 150],
      wave: side > 0 ? [160 + wave * 0.3, -30 + wave] : [-170, 150], hips: [130 * side, 190]};
    const [tx, ty] = tips[pose] ?? tips.rest;
    return <line x1={112 * side} y1={120} x2={tx} y2={ty} stroke={GOLD} strokeWidth={15} strokeLinecap="round" />;
  };
  return (
    <g transform={`translate(${x} ${y}) rotate(${lean}) scale(${s * Math.cos(spin * Math.PI * 2)} ${s * breath})`}>
      <ellipse cx={0} cy={300} rx={70} ry={12} fill="#000" opacity={0.28} />
      {arm(-1)}{arm(1)}
      <path d="M0 290 C -40 220 -120 160 -120 80 A 120 120 0 1 1 120 80 C 120 160 40 220 0 290 Z" fill={GOLD} />
      <path d="M -88 10 A 120 120 0 0 1 40 -38" stroke="#F3D17F" strokeWidth={10} fill="none" strokeLinecap="round" opacity={0.7} />
      <circle cx={0} cy={70} r={78} fill={PAPER} />
      {Math.abs(Math.cos(spin * Math.PI * 2)) > 0.25 && <PinFace mood={mood} mouth={mouth} blink={blink} />}
    </g>
  );
};

// ---------- Aminata (example person), full body ----------
const Aminata: React.FC<{x: number; y: number; scale?: number; pose: 'up' | 'rest' | 'type' | 'hold'; face: 'jaw' | 'smile' | 'determined' | 'calm'; frame: number; sitting?: boolean}> =
  ({x, y, scale = 1, pose, face, frame, sitting = true}) => {
  const bob = Math.sin(frame / 18) * 3;
  const shoulder = 0;
  // arms: [upper angle, forearm angle] in degrees from straight down, per side
  const wig = Math.sin(frame / 2.5) * 6;
  const A: Record<string, [[number, number], [number, number]]> = {
    up: [[-150 + wig, -170 + wig], [150 - wig, 170 - wig]], rest: [[-12, -6], [12, 6]], type: [[-25, -95 + wig * 0.6], [25, 95 - wig * 0.6]], hold: [[-20, -120], [18, 8]]};
  const [L, R] = A[pose];
  const limb = (side: number, [a1, a2]: [number, number]) => {
    const r1 = (a1 * Math.PI) / 180, r2 = (a2 * Math.PI) / 180;
    const sx = 92 * side, sy = 30, ex = sx + Math.sin(r1) * 120 * -1 * -1, ey = sy + Math.cos(r1) * 120;
    const hx = ex + Math.sin(r2) * 110, hy = ey + Math.cos(r2) * 110;
    return (<g>
      <path d={`M ${sx} ${sy} L ${ex} ${ey}`} stroke={SHIRT} strokeWidth={46} strokeLinecap="round" />
      <path d={`M ${ex} ${ey} L ${hx} ${hy}`} stroke={SKIN} strokeWidth={34} strokeLinecap="round" />
      <circle cx={hx} cy={hy} r={22} fill={SKIN} />
    </g>);
  };
  const brows = face === 'jaw' ? [-14, -14] : face === 'determined' ? [8, -8] : [0, 0];
  return (
    <g transform={`translate(${x} ${y + bob}) scale(${scale})`}>
      {!sitting && <rect x={-70} y={260} width={140} height={260} rx={40} fill="#2B3A63" />}
      {/* torso */}
      <path d="M -105 40 Q -110 -10 -60 -20 L 60 -20 Q 110 -10 105 40 L 95 300 L -95 300 Z" fill={SHIRT} />
      <path d="M -40 -20 Q 0 30 40 -20" fill={mix(SHIRT, '#000000', 0.25)} />
      {limb(-1, L)}{limb(1, R)}
      {/* neck and head */}
      <rect x={-24} y={-70} width={48} height={60} fill={SKIN} />
      <circle cx={0} cy={-150} r={92} fill={SKIN} />
      <path d="M -94 -165 Q -90 -258 0 -258 Q 90 -258 94 -165 Q 60 -215 0 -212 Q -60 -215 -94 -165 Z" fill={HAIR} />
      <circle cx={0} cy={-275} r={52} fill={HAIR} />
      <ellipse cx={-92} cy={-148} rx={14} ry={22} fill={SKIN} /><ellipse cx={92} cy={-148} rx={14} ry={22} fill={SKIN} />
      {/* face */}
      <line x1={-52} y1={-190 + brows[0]} x2={-18} y2={-188 + brows[1] * -0.2} stroke={HAIR} strokeWidth={8} strokeLinecap="round" />
      <line x1={18} y1={-188 + brows[1] * -0.2} x2={52} y2={-190 + brows[0]} stroke={HAIR} strokeWidth={8} strokeLinecap="round" />
      {face === 'smile'
        ? <><path d="M -50 -158 Q -35 -170 -20 -158" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" /><path d="M 20 -158 Q 35 -170 50 -158" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" /></>
        : <><ellipse cx={-35} cy={-158} rx={9} ry={face === 'jaw' ? 15 : (frame % 113) < 4 ? 1 : 12} fill={INK} /><ellipse cx={35} cy={-158} rx={9} ry={face === 'jaw' ? 15 : (frame % 113) < 4 ? 1 : 12} fill={INK} /></>}
      {face === 'jaw' ? <ellipse cx={0} cy={-100} rx={20} ry={30} fill="#3A1A12" />
        : face === 'smile' ? <path d="M -38 -112 Q 0 -70 38 -112 Z" fill="#3A1A12" />
          : face === 'determined' ? <path d="M -26 -104 Q 0 -96 26 -104" stroke="#3A1A12" strokeWidth={7} fill="none" strokeLinecap="round" />
            : <path d="M -26 -106 Q 0 -92 26 -106" stroke="#3A1A12" strokeWidth={7} fill="none" strokeLinecap="round" />}
      <ellipse cx={-62} cy={-118} rx={16} ry={9} fill="#C46A55" opacity={0.35} /><ellipse cx={62} cy={-118} rx={16} ry={9} fill="#C46A55" opacity={0.35} />
    </g>
  );
};

const ExampleTag: React.FC<{x: number; y: number; o?: number}> = ({x, y, o = 1}) => (
  <g transform={`translate(${x} ${y})`} opacity={o}>
    <rect x={0} y={0} width={300} height={54} rx={27} fill={INK} opacity={0.85} stroke={GOLD} strokeWidth={3} />
    <text x={150} y={36} textAnchor="middle" fontSize={26} fontWeight={700} fill={PAPER} letterSpacing={2}>EXAMPLE · AMINATA</text>
  </g>
);

// ---------- the bedroom (S1 behind the phone, S2, S3, S7) ----------
const Bedroom: React.FC<{warm: number; lamp: number; frame: number; px?: number}> = ({warm, lamp, frame, px = 0}) => {
  const wall = mix('#1B2347', '#E9B98A', warm), wall2 = mix('#0E1430', '#D9925F', warm);
  const sky1 = mix('#0B1230', '#FFD79A', warm), sky2 = mix('#2A2E63', '#FF9F6B', warm), sky3 = mix('#5B3B6E', '#FFE9C2', warm);
  return (
    <g>
      <defs>
        <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={wall} /><stop offset="1" stopColor={wall2} /></linearGradient>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={sky1} /><stop offset="0.7" stopColor={sky2} /><stop offset="1" stopColor={sky3} /></linearGradient>
        <radialGradient id="lamp" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stopColor="#FFD58A" stopOpacity={0.55 * lamp} /><stop offset="1" stopColor="#FFD58A" stopOpacity={0} /></radialGradient>
        <linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={mix('#2A1E1A', '#8A5A3C', warm)} /><stop offset="1" stopColor={mix('#140E0C', '#5E3B27', warm)} /></linearGradient>
      </defs>
      <g transform={`translate(${px * 0.3} 0)`}>
        <rect x={-200} y={0} width={W + 400} height={1560} fill="url(#wall)" />
        {/* window */}
        <rect x={600} y={330} width={380} height={470} rx={10} fill="url(#sky)" />
        {warm > 0.05 && <circle cx={800} cy={760} r={110} fill="#FFE7A8" opacity={0.8 * warm} />}
        {[...Array(14)].map((_, i) => <circle key={i} cx={620 + random(`st${i}`) * 340} cy={350 + random(`sy${i}`) * 300} r={2 + random(`sr${i}`) * 2} fill="#fff" opacity={(1 - warm) * (0.4 + 0.4 * Math.sin(frame / 9 + i))} />)}
        <path d="M 790 330 L 790 800 M 600 565 L 980 565" stroke={mix('#2D3560', '#F6E2C4', warm)} strokeWidth={14} />
        <rect x={590} y={320} width={400} height={490} rx={14} fill="none" stroke={mix('#2D3560', '#F6E2C4', warm)} strokeWidth={18} />
        <path d={`M 560 300 Q ${600 + Math.sin(frame / 30) * 6} 560 575 850 L 520 850 Q 540 560 520 300 Z`} fill={mix('#3B2F5C', '#C0533F', warm)} />
        <path d={`M 1020 300 Q ${985 + Math.sin(frame / 33) * 6} 560 1005 850 L 1060 850 Q 1040 560 1060 300 Z`} fill={mix('#3B2F5C', '#C0533F', warm)} />
        {/* frame on the wall */}
        <rect x={110} y={420} width={260} height={190} rx={8} fill={mix('#232B52', '#F3D9B6', warm)} stroke={mix('#36406E', '#B9814F', warm)} strokeWidth={12} />
        <path d="M 130 590 L 200 500 L 250 560 L 290 520 L 350 590 Z" fill={mix('#2E3A66', '#6FA58E', warm)} />
        <circle cx={310} cy={470} r={22} fill={mix('#3A4678', '#F2B65B', warm)} />
      </g>
      {/* light from the window on a warm morning */}
      {warm > 0.05 && [0, 1, 2].map((i) => <polygon key={i} points={`${640 + i * 110},800 ${700 + i * 110},800 ${330 + i * 150},1560 ${180 + i * 150},1560`} fill="#FFE2A6" opacity={warm * (0.10 + 0.04 * Math.sin(frame / 20 + i))} />)}
      <rect x={-200} y={1540} width={W + 400} height={400} fill="url(#floor)" />
      <ellipse cx={540} cy={1730} rx={430} ry={90} fill={mix('#2B2F57', '#C9785A', warm)} opacity={0.8} />
      {/* nightstand and lamp */}
      <circle cx={890} cy={1010} r={260} fill="url(#lamp)" />
      <rect x={790} y={1240} width={220} height={300} rx={14} fill={mix('#2A2140', '#9A6644', warm)} />
      <rect x={810} y={1330} width={180} height={12} rx={6} fill={mix('#1A1430', '#7A4E33', warm)} />
      <rect x={880} y={1130} width={14} height={110} fill={mix('#6E6A88', '#E9D9C0', warm)} />
      <path d="M 820 1130 L 955 1130 L 925 1040 L 850 1040 Z" fill={mix('#B99A6A', '#FFE3B0', Math.max(warm, lamp * 0.8))} />
    </g>
  );
};

const Bed: React.FC<{warm: number; frame: number}> = ({warm, frame}) => (
  <g>
    <rect x={60} y={880} width={700} height={260} rx={40} fill={mix('#2E2650', '#8B5638', warm)} />
    <rect x={40} y={1140} width={760} height={120} rx={20} fill={mix('#E7E2F0', '#FFF5E6', warm)} opacity={0.9} />
    <ellipse cx={250} cy={1110} rx={150} ry={60} fill={mix('#C9C4DA', '#FFFFFF', warm)} />
    <path d={`M 20 1200 Q 300 ${1150 + Math.sin(frame / 25) * 6} 780 1190 L 800 1560 L 20 1560 Z`} fill={mix('#3E5C9A', '#5F8FD0', warm)} />
    <path d="M 120 1300 Q 400 1260 700 1320" stroke={mix('#2F4A80', '#4C79B8', warm)} strokeWidth={10} fill="none" />
    <path d="M 160 1430 Q 420 1390 740 1450" stroke={mix('#2F4A80', '#4C79B8', warm)} strokeWidth={10} fill="none" />
  </g>
);

const Phone: React.FC<{x: number; y: number; w: number; glow: number; rot?: number; children?: React.ReactNode}> = ({x, y, w, glow, rot = 0, children}) => {
  const h = w * 2.05;
  return (
    <g transform={`translate(${x} ${y}) rotate(${rot})`}>
      <rect x={-w / 2 - 14} y={-h / 2 - 14} width={w + 28} height={h + 28} rx={w * 0.14} fill="#0A0D18" />
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={w * 0.11} fill={mix('#141B3A', '#25356E', glow)} />
      <rect x={-w * 0.16} y={-h / 2 + 18} width={w * 0.32} height={w * 0.06} rx={w * 0.03} fill="#0A0D18" />
      {children}
    </g>
  );
};

// ---------- small pieces ----------
const Confetti: React.FC<{t: number; cx: number; cy: number}> = ({t, cx, cy}) => (
  <g>{[...Array(90)].map((_, i) => {
    const a = random(`a${i}`) * Math.PI * 2, v = 500 + random(`v${i}`) * 900;
    const x = cx + Math.cos(a) * v * t * 0.8, y = cy - Math.abs(Math.sin(a)) * v * t + 900 * t * t;
    const c = [GOLD, '#E0533D', '#3FB47A', '#5B8DEF', PAPER][i % 5];
    return <rect key={i} x={x} y={y} width={14} height={24} fill={c} opacity={Math.max(0, 1 - t / 2.2)} transform={`rotate(${t * 720 * (random(`r${i}`) - 0.5)} ${x} ${y})`} />;
  })}</g>
);

const Clock: React.FC<{x: number; y: number; r: number; t: number; color: string; left: number; label?: string}> = ({x, y, r, t, color, left, label = 'DAYS'}) => {
  const tick = Math.floor(t);   // the hand jumps once a second
  return (
    <g transform={`translate(${x} ${y})`}>
      <circle r={r + 28} fill="#000" opacity={0.35} />
      <circle r={r} fill={INK} stroke={PAPER} strokeWidth={14} />
      <circle r={r - 34} fill="none" stroke={color} strokeWidth={26} strokeDasharray={`${2 * Math.PI * (r - 34) * left} 9999`} transform="rotate(-90)" strokeLinecap="round" />
      {[...Array(60)].map((_, i) => <line key={i} x1={0} y1={-(r - 8)} x2={0} y2={-(r - (i % 5 ? 18 : 30))} stroke={SOFT} strokeWidth={i % 5 ? 3 : 7} transform={`rotate(${i * 6})`} />)}
      <line x1={0} y1={30} x2={0} y2={-(r - 50)} stroke={color} strokeWidth={8} strokeLinecap="round" transform={`rotate(${tick * 6 + 6 * spring({frame: (t % 1) * 30, fps: 30, config: {damping: 9, stiffness: 300}})})`} />
      <circle r={14} fill={color} />
      <text y={r * 0.08} textAnchor="middle" fontSize={r * 0.62} fontWeight={700} fill={PAPER}>60</text>
      <text y={r * 0.38} textAnchor="middle" fontSize={r * 0.17} fontWeight={700} fill={color} letterSpacing={8}>{label}</text>
    </g>
  );
};

const ITEMS = ['Passport', 'Police certificates', 'Medical exam', 'Proof of funds', 'Reference letters'];
const Checklist: React.FC<{x: number; y: number; w: number; t: number; checks: number[]; scale?: number; glow?: number}> = ({x, y, w, t, checks, scale = 1, glow = 0}) => (
  <g transform={`translate(${x} ${y}) scale(${scale})`}>
    <rect x={0} y={0} width={w} height={760} rx={28} fill={PAPER} />
    {glow > 0 && <rect x={-8} y={-8} width={w + 16} height={776} rx={34} fill="none" stroke={GREEN} strokeWidth={10} opacity={glow} />}
    <text x={36} y={84} fontSize={40} fontWeight={700} fill={INK}>After the invitation</text>
    <rect x={36} y={108} width={120} height={8} rx={4} fill={GOLD} />
    {ITEMS.map((it, i) => {
      const k = t - checks[i];
      const inn = interpolate(k, [-0.5, -0.15], [0, 1], clamp), done = interpolate(k, [0, 0.25], [0, 1], clamp);
      return (<g key={it} transform={`translate(${36 + (1 - inn) * 60} ${160 + i * 118})`} opacity={inn}>
        <rect x={0} y={0} width={72} height={72} rx={16} fill={done > 0.99 ? GREEN : 'none'} stroke={done > 0 ? GREEN : SOFT} strokeWidth={6} />
        <path d="M 16 38 L 32 54 L 58 20" stroke={PAPER} strokeWidth={10} fill="none" strokeLinecap="round" strokeLinejoin="round" strokeDasharray={70} strokeDashoffset={70 * (1 - done)} />
        <text x={96} y={50} fontSize={34} fontWeight={700} fill={INK} opacity={0.4 + 0.6 * inn}>{it}</text>
      </g>);
    })}
  </g>
);

// A hand-drawn world, dotted (equirectangular, 1000 x 500)
const LAND = [
  'M 60 90 L 160 60 L 270 50 L 330 70 L 350 110 L 320 150 L 300 190 L 270 220 L 240 250 L 215 230 L 180 180 L 120 150 L 70 130 Z',
  'M 250 260 L 300 255 L 340 290 L 330 340 L 300 390 L 280 430 L 265 400 L 255 330 Z',
  'M 450 70 L 540 55 L 580 80 L 560 120 L 520 135 L 470 130 L 455 100 Z',
  'M 440 165 L 520 150 L 580 175 L 600 230 L 570 300 L 545 360 L 520 380 L 500 330 L 480 260 L 445 230 Z',
  'M 580 60 L 760 40 L 900 60 L 950 110 L 900 160 L 820 190 L 760 230 L 700 220 L 650 180 L 600 140 Z',
  'M 800 300 L 880 290 L 910 330 L 880 370 L 820 360 Z',
];
const WorldMap: React.FC<{t: number; w: number}> = ({t, w}) => {
  const s = w / 1000;
  const home = [282, 129], a = [452, 209], b = [506, 114];
  const arc = (p: number[], q: number[]) => `M ${p[0]} ${p[1]} Q ${(p[0] + q[0]) / 2} ${Math.min(p[1], q[1]) - 90} ${q[0]} ${q[1]}`;
  const draw = (d: number) => interpolate(t, [d, d + 1.1], [1, 0], {...clamp, easing: ease});
  return (
    <g transform={`scale(${s})`}>
      <defs><pattern id="dots" width="9" height="9" patternUnits="userSpaceOnUse"><circle cx="4.5" cy="4.5" r="2.6" fill="#5C7BBF" /></pattern></defs>
      <rect x={0} y={0} width={1000} height={500} rx={18} fill="#0B1A3A" />
      {LAND.map((d, i) => <path key={i} d={d} fill="url(#dots)" />)}
      {[a, b].map((p, i) => <path key={i} d={arc(p, home)} stroke={GOLD} strokeWidth={4} fill="none" strokeDasharray={600} strokeDashoffset={600 * draw(0.3 + i * 0.5)} strokeLinecap="round" />)}
      {[home, a, b].map((p, i) => <circle key={i} cx={p[0]} cy={p[1]} r={9 + 3 * Math.sin(t * 6 + i)} fill={i ? '#E0533D' : GOLD} />)}
      {[a, b].map((p, i) => {
        const o = interpolate(t, [1.4 + i * 0.4, 1.8 + i * 0.4], [0, 1], clamp);
        return (<g key={i} transform={`translate(${p[0] + (i ? 30 : -150)} ${p[1] + (i ? -95 : 30)})`} opacity={o}>
          <rect width={150} height={58} rx={12} fill={PAPER} />
          <circle cx={26} cy={29} r={17} fill="none" stroke={RED} strokeWidth={4} />
          <line x1={26} y1={29} x2={26} y2={17} stroke={RED} strokeWidth={4} strokeLinecap="round" transform={`rotate(${t * 240} 26 29)`} />
          <text x={52} y={24} fontSize={15} fontWeight={700} fill={INK}>can take</text>
          <text x={52} y={44} fontSize={15} fontWeight={700} fill={INK}>a long time</text>
        </g>);
      })}
    </g>
  );
};

// ---------- the episode ----------
const inSpan = (t: number, s: Span) => t >= s.start && t < s.end;

export const HeroSixty: React.FC<HeroProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const S = p.scenes;
  const m = p.mouth[frame] ?? 0;
  const talking = p.speaking.some(([a, b]) => t >= a && t < b);
  const mouth = talking ? m : 0;
  const local = (k: string) => t - S[k].start;
  const len = (k: string) => S[k].end - S[k].start;
  const cap = p.captions.find((c) => t >= c.start && t < c.end);
  const whip = 0.28;

  // S1: the phone in the dark, pushed in
  const s1 = () => {
    const k = local('s1');
    const push = interpolate(k, [0, len('s1')], [1, 1.32], {...clamp, easing: Easing.in(Easing.quad)});
    const out = interpolate(t, [S.s2.start - 0.02, S.s2.start + whip], [0, -1], clamp);
    const notif = spring({frame: (k - 0.35) * fps, fps, config: {damping: 14, stiffness: 120}});
    const words = ['You', 'got', 'the', 'email.'];
    return (
      <AbsoluteFill style={{transform: `translateX(${out * W}px)`, filter: out < -0.02 ? `blur(${-out * 40}px)` : undefined}}>
        <AbsoluteFill style={{filter: 'blur(10px) brightness(0.45)', transform: `scale(${1.1 + (push - 1) * 0.4})`}}>
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}><Bedroom warm={0} lamp={0} frame={frame} /><Bed warm={0} frame={frame} /></svg>
        </AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{position: 'absolute', transform: `scale(${push})`, transformOrigin: '540px 900px'}}>
          <defs><radialGradient id="glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stopColor="#7FA2FF" stopOpacity={0.55} /><stop offset="1" stopColor="#7FA2FF" stopOpacity={0} /></radialGradient></defs>
          <circle cx={540} cy={900} r={720} fill="url(#glow)" opacity={0.6 + 0.4 * notif} />
          <Phone x={540} y={910} w={560} glow={0.4 + 0.6 * notif} rot={-3}>
            <text x={0} y={-400} textAnchor="middle" fontSize={150} fontWeight={300} fill={PAPER}>6:02</text>
            <text x={0} y={-340} textAnchor="middle" fontSize={32} fill={SOFT}>Tuesday morning</text>
            <g transform={`translate(0 ${-230 + (1 - notif) * -260})`} opacity={Math.min(1, notif * 1.4)}>
              <rect x={-250} y={-70} width={500} height={150} rx={30} fill={PAPER} opacity={0.96} />
              <rect x={-224} y={-44} width={64} height={64} rx={14} fill={INK} />
              <path d="M -214 -30 L -192 -10 L -170 -30" stroke={GOLD} strokeWidth={5} fill="none" /><rect x={-214} y={-32} width={44} height={34} rx={4} fill="none" stroke={GOLD} strokeWidth={5} />
              <text x={-140} y={-16} fontSize={26} fontWeight={700} fill={INK}>Mail · now</text>
              <text x={-140} y={24} fontSize={32} fontWeight={700} fill={INK}>Invitation to apply</text>
              <text x={-140} y={58} fontSize={24} fill="#4A5572">Express Entry · example</text>
            </g>
          </Phone>
        </svg>
        <div style={{position: 'absolute', left: 90, width: 900, top: 820, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 118, lineHeight: 1.05, color: PAPER, textShadow: '0 8px 40px rgba(0,0,0,0.85)'}}>
          {words.map((w, i) => {
            const pop = spring({frame: (k - 1.2 - i * 0.16) * fps, fps, config: {damping: 10, stiffness: 180}});
            return <span key={w} style={{display: 'inline-block', margin: '0 14px', transform: `scale(${pop}) translateY(${(1 - pop) * 40}px)`, opacity: pop, color: i === 3 ? GOLD : PAPER}}>{w}</span>;
          })}
        </div>
      </AbsoluteFill>
    );
  };

  // the bedroom with Aminata and Pin: S2 (celebrate), S3 (frozen, grey), S7 (warm morning)
  const room = (k: string) => {
    const lk = local(k);
    const s2 = k === 's2', s3 = k === 's3', s7 = k === 's7';
    const enter = s2 ? interpolate(t, [S.s2.start - 0.02, S.s2.start + whip], [1, 0], clamp) : 0;
    const zoom = s2 ? 1.0 + 0.06 * Math.sin(lk * 3) * Math.exp(-lk) + interpolate(lk, [0, len('s2')], [0, 0.08], clamp)
      : s3 ? 1.08 : interpolate(lk, [0, len('s7')], [1.12, 1.0], {...clamp, easing: ease});
    const freeze = s3 ? interpolate(lk, [0, 0.12], [0, 1], clamp) : 0;
    const warm = s7 ? interpolate(lk, [0, 1.6], [0.1, 1], {...clamp, easing: ease}) : 0;
    const pinPop = s2 ? spring({frame: (lk - 0.45) * fps, fps, config: {damping: 9, stiffness: 160}}) : 1;
    const spin = s2 ? interpolate(lk, [0.95, 1.55], [0, 1], {...clamp, easing: ease}) : 0;
    const pose = s7 ? 'hold' : 'up';
    const face = s7 ? (lk > 0.8 ? 'smile' : 'calm') : 'jaw';
    const ft = s3 ? Math.round(S.s3.start * fps) : frame;   // S3 holds S2's last moment
    return (
      <AbsoluteFill style={{transform: `translateX(${enter * W}px) scale(${zoom})`, transformOrigin: '430px 1000px', filter: enter > 0.02 ? `blur(${enter * 40}px)` : undefined}}>
        <AbsoluteFill style={{filter: freeze ? `grayscale(${freeze}) brightness(${1 - 0.55 * freeze})` : undefined}}>
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
            <Bedroom warm={warm} lamp={s7 ? 0.4 : 1} frame={ft} px={s2 ? -lk * 20 : 0} />
            <Bed warm={warm} frame={ft} />
            <Aminata x={420} y={1000} pose={pose} face={face} frame={ft} />
            {s7 && <Phone x={300} y={1160} w={90} glow={1} rot={-20} />}
            <Pin x={530} y={790} size={150} pop={pinPop} spin={spin} mood={s7 ? 'proud' : 'wow'} pose={s2 ? 'up' : s7 ? 'wave' : 'rest'} mouth={s3 ? 0 : mouth} frame={ft} />
            {s2 && lk > 0.45 && <Confetti t={lk - 0.45} cx={420} cy={760} />}
            <ExampleTag x={560} y={1180} o={interpolate(lk, [0.2, 0.5], [0, 1], clamp)} />
          </svg>
        </AbsoluteFill>
        {s3 && (() => {   // the clock slams in, the room dims behind it
          const slam = spring({frame: lk * fps, fps, config: {damping: 7, stiffness: 140}});
          const shake = lk < 0.35 ? Math.sin(lk * 90) * 18 * (0.35 - lk) / 0.35 : 0;
          return (
            <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{position: 'absolute', transform: `translate(${shake}px, ${shake * 0.6}px)`}}>
              <rect width={W} height={H} fill="#000" opacity={0.35 * slam} />
              <g transform={`translate(540 860) scale(${lerp(slam, 2.6, 1)})`} opacity={Math.min(1, slam * 2)}>
                <Clock x={0} y={0} r={330} t={lk} color={RED} left={interpolate(lk, [0.4, len('s3')], [1, 0.93], clamp)} />
              </g>
            </svg>
          );
        })()}
        {s7 && (() => {   // the countdown turns green as the list completes
          const g = interpolate(lk, [0.4, 1.6], [0, 1], clamp);
          return (
            <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{position: 'absolute'}}>
              <g transform={`translate(830 470) scale(${0.36 + 0.03 * Math.sin(lk * 4)})`}><Clock x={0} y={0} r={330} t={lk} color={mix(RED, GREEN, g)} left={1} /></g>
              <Checklist x={600} y={640} w={560} t={99} checks={p.checks} scale={0.62} glow={g} />
            </svg>
          );
        })()}
      </AbsoluteFill>
    );
  };

  // S4: split screen, the calendar loses pages while the list builds
  const s4 = () => {
    const k = local('s4');
    const inn = interpolate(k, [0, 0.35], [0, 1], {...clamp, easing: ease});
    const flips = Math.floor(Math.max(0, k - 0.3) / 0.45), part = (Math.max(0, k - 0.3) % 0.45) / 0.45;
    const row = (i: number) => 160 + i * 118;
    const idx = p.checks.reduce((n, c, i) => (t >= c - 0.3 ? i : n), 0);
    const from = row(Math.max(0, idx - 1)), to = row(idx);
    const since = t - p.checks[idx] + 0.3;
    const pinY = 450 + lerp(interpolate(since, [0, 0.3], [0, 1], {...clamp, easing: ease}), from, to);
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#13204A" />
          <rect x={540 - 540 * (1 - inn)} y={0} width={540} height={H} fill="#F1EBDD" />
          <line x1={540} y1={260} x2={540} y2={1660} stroke={GOLD} strokeWidth={8} strokeDasharray={1400} strokeDashoffset={1400 * (1 - inn)} />
          {/* the calendar */}
          <g transform={`translate(${270 - 400 * (1 - inn)} 860)`}>
            <rect x={-200} y={-250} width={400} height={500} rx={26} fill={PAPER} />
            <rect x={-200} y={-250} width={400} height={110} rx={26} fill={RED} />
            <text x={0} y={-175} textAnchor="middle" fontSize={44} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>DAYS LEFT</text>
            <text x={0} y={120} textAnchor="middle" fontSize={230} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{Math.max(1, 60 - flips - 1)}</text>
            <g transform={`translate(0 ${-140}) rotate(${-part * 70}) translate(${part * -260} ${-part * 520})`} opacity={1 - part}>
              <rect x={-200} y={0} width={400} height={390} rx={20} fill="#FFFDF7" stroke="#E4DCCB" strokeWidth={3} />
              <text x={0} y={260} textAnchor="middle" fontSize={230} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{60 - flips}</text>
            </g>
            {[0, 1, 2].map((i) => <circle key={i} cx={-110 + i * 110} cy={-250} r={16} fill="#5C6684" />)}
          </g>
          <Checklist x={575 + 400 * (1 - inn)} y={450} w={470} t={t} checks={p.checks} />
          <Pin x={500} y={pinY - 30} size={110} mood="happy" pose="point" lean={8} mouth={mouth} frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };

  // S5: the reset; record scratch, Pin leans into the camera
  const s5 = () => {
    const k = local('s5');
    const shake = k < 0.3 ? Math.sin(k * 120) * 22 : 0;
    const push = interpolate(k, [0, len('s5')], [0.92, 1.08], {...clamp, easing: ease});
    const flash = interpolate(k, [0, 0.12], [0.9, 0], clamp);
    const words = ['The', 'one', 'people', 'miss?'];
    return (
      <AbsoluteFill style={{transform: `translate(${shake}px, ${-shake * 0.5}px)`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><radialGradient id="spot" cx="0.5" cy="0.55" r="0.6"><stop offset="0" stopColor="#3D5BA8" /><stop offset="1" stopColor="#0A1230" /></radialGradient></defs>
          <rect width={W} height={H} fill="url(#spot)" />
          {[...Array(16)].map((_, i) => <rect key={i} x={540} y={-40} width={8} height={1400} fill={GOLD} opacity={0.07} transform={`rotate(${i * 22.5 + k * 25} 540 1050)`} />)}
          <g transform={`translate(540 1050) scale(${push}) translate(-540 -1050)`}>
            <Pin x={540} y={760} size={620} mood="wow" pose="up" lean={-7 + Math.sin(k * 3) * 2} mouth={mouth} frame={frame} />
          </g>
          <rect width={W} height={H} fill="#fff" opacity={flash} />
        </svg>
        <div style={{position: 'absolute', left: 80, width: 920, top: 320, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 104, lineHeight: 1.05, color: PAPER, textShadow: '0 6px 30px rgba(0,0,0,0.7)'}}>
          {words.map((w, i) => {
            const pop = spring({frame: (k - 0.25 - i * 0.12) * fps, fps, config: {damping: 11, stiffness: 200}});
            return <span key={w} style={{display: 'inline-block', margin: '0 12px', transform: `scale(${pop})`, opacity: pop, color: i === 3 ? GOLD : PAPER}}>{w}</span>;
          })}
        </div>
      </AbsoluteFill>
    );
  };

  // S6: close on the map, lines to two countries, then pull back to Aminata at her desk
  const s6 = () => {
    const k = local('s6');
    const pull = interpolate(k, [len('s6') * 0.42, len('s6') * 0.62], [0, 1], {...clamp, easing: ease});
    const scale = lerp(pull, 1.75, 1), oy = lerp(pull, 520, 0);
    return (
      <AbsoluteFill style={{transform: `scale(${scale}) translateY(${oy / scale}px)`, transformOrigin: '540px 640px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><linearGradient id="office" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2A3A6E" /><stop offset="1" stopColor="#18244A" /></linearGradient></defs>
          <rect width={W} height={H} fill="url(#office)" />
          <g transform="translate(70 380)"><rect x={-16} y={-16} width={972} height={518} rx={24} fill="#0A1430" /><WorldMap t={k} w={940} />
            <rect x={150} y={452} width={640} height={36} rx={18} fill="#0A1430" opacity={0.9} /><text x={470} y={477} textAnchor="middle" fontSize={19} fill={SOFT} style={{fontFamily: FONT}}>IRCC, canada.ca: each country you stayed in 6+ months in a row, last 10 years</text></g>
          <rect x={130} y={940} width={200} height={14} rx={7} fill="#3B4C86" />
          {[0, 1, 2].map((i) => <rect key={i} x={150 + i * 50} y={872} width={36} height={68} rx={4} fill={['#E0533D', GOLD, '#5B8DEF'][i]} />)}
          <rect x={760} y={880} width={110} height={110} rx={6} fill="#F2E27A" transform={`rotate(4 815 935)`} />
          <text x={815} y={928} textAnchor="middle" fontSize={20} fontWeight={700} fill={INK} transform="rotate(4 815 935)" style={{fontFamily: FONT}}>day 1:</text>
          <text x={815} y={954} textAnchor="middle" fontSize={20} fontWeight={700} fill={INK} transform="rotate(4 815 935)" style={{fontFamily: FONT}}>the list</text>
          <Aminata x={540} y={1260} pose="type" face="determined" frame={frame} sitting />
          {/* desk and laptop (its screen lights her face) */}
          <rect x={60} y={1420} width={960} height={40} rx={10} fill="#6B4A33" />
          <rect x={90} y={1460} width={30} height={260} fill="#4E3524" /><rect x={960} y={1460} width={30} height={260} fill="#4E3524" />
          <path d="M 380 1420 L 700 1420 L 680 1250 L 400 1250 Z" fill="#AEB7CC" />
          <ellipse cx={540} cy={1170} rx={260} ry={150} fill="#9DB8FF" opacity={0.12 + 0.04 * Math.sin(k * 5)} />
          <circle cx={540} cy={1335} r={18} fill="#E9EDF5" />
          <rect x={720} y={1350} width={90} height={70} rx={10} fill={PAPER} /><path d="M 810 1365 Q 845 1385 810 1405" stroke={PAPER} strokeWidth={10} fill="none" />
          <ExampleTag x={700} y={1500} o={pull} />
          <g opacity={pull}><Pin x={210} y={1180} size={130} mood="happy" pose="point" lean={6} mouth={mouth} frame={frame} /></g>
        </svg>
      </AbsoluteFill>
    );
  };

  // S8: Pin waves; the domain and handles only in the last 1.5 s
  const s8 = () => {
    const k = local('s8'), end = p.duration - t;
    const inn = spring({frame: k * fps, fps, config: {damping: 12}});
    const brand = interpolate(end, [1.1, 1.5], [1, 0], clamp);
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <defs><radialGradient id="out" cx="0.5" cy="0.45" r="0.7"><stop offset="0" stopColor="#24387A" /><stop offset="1" stopColor={INK} /></radialGradient></defs>
          <rect width={W} height={H} fill="url(#out)" />
          {[...Array(24)].map((_, i) => <circle key={i} cx={random(`ox${i}`) * W} cy={300 + random(`oy${i}`) * 1200} r={3 + random(`os${i}`) * 5} fill={GOLD} opacity={0.25 + 0.25 * Math.sin(k * 3 + i)} />)}
          <g transform={`translate(540 ${640 + (1 - inn) * 300})`}><Pin x={0} y={0} size={360} mood="proud" pose="wave" mouth={mouth} frame={frame} /></g>
          <text x={540} y={1130} textAnchor="middle" fontSize={120} fontWeight={700} fill={PAPER} opacity={inn} style={{fontFamily: FONT}}>DrawSight</text>
          <rect x={460} y={1160} width={160 * inn} height={10} fill={GOLD} />
          <g opacity={brand}>
            <text x={540} y={1260} textAnchor="middle" fontSize={50} fontWeight={700} fill={GOLD} style={{fontFamily: FONT}}>expressentrydrawsight.com</text>
            <text x={540} y={1320} textAnchor="middle" fontSize={32} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Instagram @drawsight · Telegram t.me/DrawSight</text>
          </g>
          <text x={540} y={1410} textAnchor="middle" fontSize={28} fill={SOFT} style={{fontFamily: FONT}}>Source: IRCC, canada.ca · Not immigration advice</text>
          <text x={540} y={1452} textAnchor="middle" fontSize={24} fill={SOFT} style={{fontFamily: FONT}}>Narration in this video is AI-generated.</text>
        </svg>
      </AbsoluteFill>
    );
  };

  const showRoom = (k: string) => inSpan(t, S[k]);
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {t < S.s2.start + whip && s1()}
      {(showRoom('s2') || showRoom('s3')) && room(showRoom('s2') ? 's2' : 's3')}
      {showRoom('s4') && s4()}
      {showRoom('s5') && s5()}
      {showRoom('s6') && s6()}
      {showRoom('s7') && room('s7')}
      {showRoom('s8') && s8()}
      {/* brand bug and source, always inside the safe zone */}
      {t < S.s8.start && (
        <div style={{position: 'absolute', left: 80, top: 286, display: 'flex', alignItems: 'center', gap: 14, fontFamily: FONT}}>
          <div style={{width: 16, height: 16, borderRadius: 8, background: GOLD}} />
          <div style={{color: PAPER, fontSize: 32, fontWeight: 700, textShadow: '0 2px 12px rgba(0,0,0,0.6)'}}>DrawSight</div>
        </div>
      )}
      {cap && !inSpan(t, S.s5) && t >= 0.5 && (() => {
        const pop = spring({frame: (t - cap.start) * fps, fps, config: {damping: 14, stiffness: 220}});
        return (
          <div style={{position: 'absolute', left: 80, width: 880, top: 1340, display: 'flex', justifyContent: 'center'}}>
            <div style={{fontFamily: FONT, fontWeight: 700, fontSize: 60, color: PAPER, background: 'rgba(10,16,40,0.78)', borderRadius: 22, padding: '14px 30px',
              transform: `scale(${0.9 + 0.1 * pop})`, opacity: pop, textAlign: 'center', boxShadow: '0 10px 40px rgba(0,0,0,0.4)'}}>{cap.text}</div>
          </div>
        );
      })()}
    </AbsoluteFill>
  );
};

export const sample: HeroProps = {duration: 6, scenes: {s1: {start: 0, end: 3}, s2: {start: 3, end: 6}, s3: {start: 6, end: 7}, s4: {start: 7, end: 8},
  s5: {start: 8, end: 9}, s6: {start: 9, end: 10}, s7: {start: 10, end: 11}, s8: {start: 11, end: 12}}, mouth: [], captions: [], speaking: [], checks: [7.2, 7.4, 7.6, 7.8, 8], source: 'Source: IRCC, canada.ca'};
