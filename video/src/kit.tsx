import React from 'react';
import {Easing, random} from 'remotion';
import {GOLD, INK, PAPER} from './parts';

// The episode kit shared by DrawSight's full-frame episodes (HeroSixty, Episode*): helpers, Pin, the example people, confetti.
export const W = 1080, H = 1920;
export const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const ease = Easing.bezier(0.33, 0, 0.2, 1);
export const lerp = (t: number, a: number, b: number) => a + (b - a) * t;
const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
export const mix = (a: string, b: string, t: number) => `rgb(${hex(a).map((x, i) => Math.round(lerp(Math.max(0, Math.min(1, t)), x, hex(b)[i]))).join(',')})`;
export const RED = '#E0533D', GREEN = '#3FB47A', BLUE = '#5B8DEF';
// content/cast.json
export const CAST = {
  amara: {skin: '#8D5A3B', hair: '#1E1A1A', shirt: '#3E9C8F', style: 'bun'},
  luc: {skin: '#E8C4A6', hair: '#6B4A2E', shirt: '#3C5A99', style: 'short'},
  mei: {skin: '#E9C3A0', hair: '#2B2B33', shirt: '#4F7CAC', style: 'bun'},
  daniel: {skin: '#C99772', hair: '#2A2320', shirt: '#7A6A9C', style: 'short'},
  jo: {skin: '#F0CDB2', hair: '#B5532A', shirt: '#C47A2C', style: 'short'},
  rosa: {skin: '#C68E68', hair: '#4A3226', shirt: '#B84A4A', style: 'long'},
  ravi: {skin: '#9C6B4A', hair: '#1C1C1C', shirt: '#5B8C4A', style: 'short'},
  noor: {skin: '#B88262', hair: '#2E2622', shirt: '#8E5B9C', style: 'long'},
  elena: {skin: '#EAC9AE', hair: '#8A8A8A', shirt: '#4A7C8C', style: 'bun'},
  yusuf: {skin: '#A8754F', hair: '#1E1A18', shirt: '#2F7A9E', style: 'short'},
  aminata: {skin: '#6E4430', hair: '#141212', shirt: '#D4983A', style: 'bun'},
  ines: {skin: '#D9A982', hair: '#3A2A22', shirt: '#3E8E7E', style: 'long'},
  kai: {skin: '#E2B98F', hair: '#2A2A2A', shirt: '#5E6E8E', style: 'short'},
};

// ---------- Pin, DrawSight's host: a gold map pin with a paper face ----------
const PinFace: React.FC<{mood: string; mouth: number; blink: number; shape?: number}> = ({mood, mouth, blink, shape = 1}) => {
  const eyes = mood === 'wow'
    ? <><circle cx={-28} cy={50} r={17 * Math.max(blink, 0.15)} fill={INK} /><circle cx={28} cy={50} r={17 * Math.max(blink, 0.15)} fill={INK} /></>
    : mood === 'proud'
      ? <><path d="M -42 58 Q -28 42 -14 58" stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" /><path d="M 14 58 Q 28 42 42 58" stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" /></>
      : <><ellipse cx={-28} cy={55} rx={12} ry={17 * blink} fill={INK} /><ellipse cx={28} cy={55} rx={12} ry={17 * blink} fill={INK} /></>;
  const m = Math.max(0, Math.min(1, mouth));
  return (<g>{eyes}
    {m > 0.08
      ? shape === 2 ? <ellipse cx={0} cy={104} rx={12 + 5 * m} ry={10 + 14 * m} fill={INK} />   // oh, oo: round
        : shape === 3 ? <rect x={-26 - 6 * m} y={98 - 4 * m} width={52 + 12 * m} height={8 + 10 * m} rx={6} fill={INK} />   // ee: wide
          : <path d={`M ${-24 - 8 * m} 98 Q 0 ${96 - 4 * m} ${24 + 8 * m} 98 Q ${18 + 6 * m} ${110 + 22 * m} 0 ${112 + 22 * m} Q ${-18 - 6 * m} ${110 + 22 * m} ${-24 - 8 * m} 98 Z`} fill={INK} />   // ah: open
      : <path d={mood === 'wow' ? 'M -14 104 Q 0 116 14 104' : 'M -30 98 Q 0 124 30 98'} stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" />}
  </g>);
};

let SHAPES: number[] = [];   // the episode's mouth shapes; each composition sets them once per frame
export const setShapes = (s: number[] | undefined) => { SHAPES = s ?? []; };
export const Pin: React.FC<{x: number; y: number; size: number; mouth?: number; mood?: string; pose?: string; spin?: number; lean?: number; frame: number; pop?: number}> =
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
      {Math.abs(Math.cos(spin * Math.PI * 2)) > 0.25 && <PinFace mood={mood} mouth={mouth} blink={blink} shape={SHAPES[frame] ?? 1} />}
    </g>
  );
};

// ---------- an example person (content/cast.json), full body; always shown with an ExampleTag ----------
export type Look = {skin: string; hair: string; shirt: string; style: string};
export const Person: React.FC<{look: Look; x: number; y: number; scale?: number; pose: 'up' | 'rest' | 'type' | 'hold' | 'point' | 'wave' | 'chin'; face: 'jaw' | 'joy' | 'smile' | 'determined' | 'calm' | 'worried' | 'tired'; frame: number; sitting?: boolean; flip?: boolean}> =
  ({look, x, y, scale = 1, pose, face, frame, sitting = true, flip = false}) => {
  const {skin: SKIN, hair: HAIR, shirt: SHIRT, style} = look;
  const bob = Math.sin(frame / 18) * 3;
  const shoulder = 0;
  // arms: [upper angle, forearm angle] in degrees from straight down, per side
  const wig = Math.sin(frame / 2.5) * 6;
  const A: Record<string, [[number, number], [number, number]]> = {
    up: [[-150 + wig, -170 + wig], [150 - wig, 170 - wig]], rest: [[-12, -6], [12, 6]], type: [[-25, -95 + wig * 0.6], [25, 95 - wig * 0.6]], hold: [[-20, -120], [18, 8]], point: [[-12, -6], [100, 95]], wave: [[-12, -6], [150 - wig, 165 - wig * 2]], chin: [[-30, -150], [12, 6]]};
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
  const brows = face === 'jaw' ? [-14, -14] : face === 'determined' ? [8, -8] : face === 'worried' ? [-10, 10] : [0, 0];
  return (
    <g transform={`translate(${x} ${y + bob}) scale(${flip ? -scale : scale} ${scale})`}>
      {!sitting && <rect x={-70} y={260} width={140} height={260} rx={40} fill="#2B3A63" />}
      {/* torso */}
      <path d="M -105 40 Q -110 -10 -60 -20 L 60 -20 Q 110 -10 105 40 L 95 300 L -95 300 Z" fill={SHIRT} />
      <path d="M -40 -20 Q 0 30 40 -20" fill={mix(SHIRT, '#000000', 0.25)} />
      {limb(-1, L)}{limb(1, R)}
      {/* neck and head */}
      <rect x={-24} y={-70} width={48} height={60} fill={SKIN} />
      <circle cx={0} cy={-150} r={92} fill={SKIN} />
      {style === 'long' && <path d="M -100 -170 Q -118 -40 -92 20 L 92 20 Q 118 -40 100 -170 Z" fill={HAIR} />}
      {style === 'long' && <circle cx={0} cy={-150} r={92} fill={SKIN} />}
      <path d="M -94 -165 Q -90 -258 0 -258 Q 90 -258 94 -165 Q 60 -215 0 -212 Q -60 -215 -94 -165 Z" fill={HAIR} />
      {style === 'bun' && <circle cx={0} cy={-275} r={52} fill={HAIR} />}
      {style === 'short' && <path d="M -96 -160 Q -100 -250 -20 -262 Q 70 -270 98 -190 Q 96 -170 92 -160 Q 70 -205 10 -215 Q -50 -212 -96 -160 Z" fill={HAIR} />}
      <ellipse cx={-92} cy={-148} rx={14} ry={22} fill={SKIN} /><ellipse cx={92} cy={-148} rx={14} ry={22} fill={SKIN} />
      {/* face */}
      {face === 'jaw' || face === 'joy'   // surprise reads as raised, arched brows, both ends up (a slant down to the middle reads as anger)
        ? <><path d="M -54 -196 Q -35 -214 -16 -198" stroke={HAIR} strokeWidth={8} fill="none" strokeLinecap="round" /><path d="M 16 -198 Q 35 -214 54 -196" stroke={HAIR} strokeWidth={8} fill="none" strokeLinecap="round" /></>
        : <><line x1={-52} y1={-190 + brows[0]} x2={-18} y2={-188 + brows[1] * -0.2} stroke={HAIR} strokeWidth={8} strokeLinecap="round" />
          <line x1={18} y1={-188 + brows[1] * -0.2} x2={52} y2={-190 + brows[0]} stroke={HAIR} strokeWidth={8} strokeLinecap="round" /></>}
      {face === 'smile'
        ? <><path d="M -50 -158 Q -35 -170 -20 -158" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" /><path d="M 20 -158 Q 35 -170 50 -158" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" /></>
        : <><ellipse cx={-35} cy={-158} rx={9} ry={face === 'jaw' || face === 'joy' ? 15 : face === 'tired' ? 6 : (frame % 113) < 4 ? 1 : 12} fill={INK} /><ellipse cx={35} cy={-158} rx={9} ry={face === 'jaw' || face === 'joy' ? 15 : face === 'tired' ? 6 : (frame % 113) < 4 ? 1 : 12} fill={INK} /></>}
      {face === 'tired' && <><path d="M -50 -150 Q -35 -142 -20 -150" stroke={mix(SKIN, '#000000', 0.35)} strokeWidth={5} fill="none" /><path d="M 20 -150 Q 35 -142 50 -150" stroke={mix(SKIN, '#000000', 0.35)} strokeWidth={5} fill="none" /></>}
      {face === 'joy' ? <><path d="M -40 -114 Q 0 -54 40 -114 Z" fill="#3A1A12" /><path d="M -30 -112 L 30 -112 L 26 -103 L -26 -103 Z" fill="#FFFFFF" /><ellipse cx={0} cy={-80} rx={14} ry={7} fill="#D9686A" /></>
        : face === 'jaw' ? <ellipse cx={0} cy={-100} rx={20} ry={30} fill="#3A1A12" />
        : face === 'worried' || face === 'tired' ? <path d="M -24 -98 Q 0 -110 24 -98" stroke="#3A1A12" strokeWidth={7} fill="none" strokeLinecap="round" />
        : face === 'smile' ? <path d="M -38 -112 Q 0 -70 38 -112 Z" fill="#3A1A12" />
          : face === 'determined' ? <path d="M -26 -104 Q 0 -96 26 -104" stroke="#3A1A12" strokeWidth={7} fill="none" strokeLinecap="round" />
            : <path d="M -26 -106 Q 0 -92 26 -106" stroke="#3A1A12" strokeWidth={7} fill="none" strokeLinecap="round" />}
      <ellipse cx={-62} cy={-118} rx={16} ry={9} fill="#C46A55" opacity={0.35} /><ellipse cx={62} cy={-118} rx={16} ry={9} fill="#C46A55" opacity={0.35} />
    </g>
  );
};

export const ExampleTag: React.FC<{x: number; y: number; o?: number; name: string}> = ({x, y, o = 1, name}) => (
  <g transform={`translate(${x} ${y})`} opacity={o}>
    <rect x={0} y={0} width={Math.max(300, 60 + name.length * 22)} height={54} rx={27} fill={INK} opacity={0.85} stroke={GOLD} strokeWidth={3} />
    <text x={Math.max(300, 60 + name.length * 22) / 2} y={36} textAnchor="middle" fontSize={26} fontWeight={700} fill={PAPER} letterSpacing={2}>{`EXAMPLE · ${name.toUpperCase()}`}</text>
  </g>
);

export const Confetti: React.FC<{t: number; cx: number; cy: number}> = ({t, cx, cy}) => (
  <g>{[...Array(90)].map((_, i) => {
    const a = random(`a${i}`) * Math.PI * 2, v = 500 + random(`v${i}`) * 900;
    const x = cx + Math.cos(a) * v * t * 0.8, y = cy - Math.abs(Math.sin(a)) * v * t + 900 * t * t;
    const c = [GOLD, '#E0533D', '#3FB47A', '#5B8DEF', PAPER][i % 5];
    return <rect key={i} x={x} y={y} width={14} height={24} fill={c} opacity={Math.max(0, 1 - t / 2.2)} transform={`rotate(${t * 720 * (random(`r${i}`) - 0.5)} ${x} ${y})`} />;
  })}</g>
);


// ---------- the frame every episode shares: brand bug, captions, the ask, the outro ----------
import {AbsoluteFill as AF, spring as springK} from 'remotion';
import {FONT, SOFT} from './parts';
export type Cap = {start: number; end: number; text: string};
export type Span = {start: number; end: number};
export const within = (t: number, s?: Span) => !!s && t >= s.start && t < s.end;

// owner, Jan 2: plain on every video that this is a forecast, not advice, and not the government (his neutral wording)
export const BrandBug: React.FC = () => (
  <div style={{position: 'absolute', left: 70, top: 276, fontFamily: FONT, background: 'rgba(10,16,40,0.55)', borderRadius: 24, padding: '8px 18px'}}>
    <div style={{display: 'flex', alignItems: 'center', gap: 12}}>
      <div style={{width: 16, height: 16, borderRadius: 8, background: GOLD}} />
      <div style={{color: PAPER, fontSize: 32, fontWeight: 700, textShadow: '0 2px 12px rgba(0,0,0,0.6)'}}>DrawSight</div>
    </div>
    <div style={{color: PAPER, fontSize: 22, fontWeight: 700, marginTop: 4, textShadow: '0 2px 8px rgba(0,0,0,0.7)'}}>Educational forecast · Not advice · Not IRCC or the Government of Canada</div>
  </div>
);

// bold captions, 2-5 words, inside the safe zone; `top` moves them clear of a scene's key art
export const Captions: React.FC<{caps: Cap[]; t: number; fps: number; top?: number}> = ({caps, t, fps, top = 1340}) => {
  const cap = caps.find((c) => t >= c.start && t < c.end);
  if (!cap) return null;
  const pop = springK({frame: (t - cap.start) * fps, fps, config: {damping: 14, stiffness: 220}});
  return (
    <div style={{position: 'absolute', left: 80, width: 880, top, display: 'flex', justifyContent: 'center'}}>
      <div style={{fontFamily: FONT, fontWeight: 700, fontSize: 60, color: PAPER, background: 'rgba(10,16,40,0.8)', borderRadius: 22, padding: '14px 30px',
        transform: `scale(${0.9 + 0.1 * pop})`, opacity: pop, textAlign: 'center', boxShadow: '0 10px 40px rgba(0,0,0,0.4)'}}>{cap.text}</div>
    </div>
  );
};

// kinetic words that pop in one by one; `gold` picks the words to colour
export const Pop: React.FC<{words: string[]; k: number; fps: number; top: number; size?: number; gold?: number[]; delay?: number}> = ({words, k, fps, top, size = 104, gold = [], delay = 0.2}) => (
  <div style={{position: 'absolute', left: 70, width: 940, top, display: 'flex', flexWrap: 'wrap', justifyContent: 'center', columnGap: size * 0.28, rowGap: size * 0.05,
    fontFamily: FONT, fontWeight: 700, fontSize: size, lineHeight: 1.08, color: PAPER, textShadow: '0 6px 30px rgba(0,0,0,0.75)'}}>
    {words.map((w, i) => {   // each word keeps its own space while it pops (a flex gap, not a margin that scales with it)
      const pop = springK({frame: (k - delay - i * 0.12) * fps, fps, config: {damping: 11, stiffness: 200}});
      return <span key={i} style={{display: 'inline-block', transform: `scale(${pop}) translateY(${(1 - pop) * 30}px)`, opacity: Math.min(1, pop * 1.4), color: gold.includes(i) ? GOLD : PAPER}}>{w}</span>;
    })}
  </div>
);

// the ask: Pin with a speech bubble that invites comments, comment icons floating up
export const AskScene: React.FC<{k: number; frame: number; fps: number; text: string; mouth: number; bg?: string; sub?: string}> = ({k, frame, fps, text, mouth, bg = '#1B2A5E', sub = 'Tell us in the comments'}) => {
  const inn = springK({frame: k * fps, fps, config: {damping: 12, stiffness: 140}});
  return (
    <AF>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs><radialGradient id="ask" cx="0.5" cy="0.5" r="0.7"><stop offset="0" stopColor={bg} /><stop offset="1" stopColor={INK} /></radialGradient></defs>
        <rect width={W} height={H} fill="url(#ask)" />
        {[...Array(14)].map((_, i) => {
          const y = 1700 - ((k * (160 + random(`cy${i}`) * 120) + random(`c0${i}`) * 1400) % 1400), x = 100 + random(`cx${i}`) * 880;
          return (<g key={i} transform={`translate(${x} ${y}) scale(${0.6 + random(`cs${i}`) * 0.6})`} opacity={0.35}>
            <path d="M -40 -30 h 80 a 14 14 0 0 1 14 14 v 40 a 14 14 0 0 1 -14 14 h -44 l -22 20 v -20 h -14 a 14 14 0 0 1 -14 -14 v -40 a 14 14 0 0 1 14 -14 z" fill={i % 3 ? GOLD : PAPER} />
          </g>);
        })}
        <g transform={`translate(0 ${(1 - inn) * 200})`}><Pin x={300} y={1050} size={300} mood="happy" pose="point" lean={8} mouth={mouth} frame={frame} /></g>
        <g transform={`translate(560 760) scale(${inn})`}>
          <path d="M -420 -230 h 840 a 40 40 0 0 1 40 40 v 300 a 40 40 0 0 1 -40 40 h -560 l -110 110 v -110 h -170 a 40 40 0 0 1 -40 -40 v -300 a 40 40 0 0 1 40 -40 z" fill={PAPER} />
        </g>
      </svg>
      <div style={{position: 'absolute', left: 160, width: 800, top: 560, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 66, lineHeight: 1.15, color: INK, opacity: inn}}>{text}</div>
      <div style={{position: 'absolute', left: 160, width: 800, top: 1500, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 44, color: GOLD, opacity: inn}}>{sub}</div>
    </AF>
  );
};

// the outro: Pin bounces and waves through rising particles; the follow line; the domain only in the last 1.5 s
export const Outro: React.FC<{k: number; end: number; frame: number; fps: number; mouth: number; follow: string; legal: string[]}> = ({k, end, frame, fps, mouth, follow, legal}) => {
  const inn = springK({frame: k * fps, fps, config: {damping: 12}});
  const domain = Math.max(0, Math.min(1, (1.5 - end) / 0.3));
  return (
    <AF style={{transform: `scale(${1 + k * 0.012})`}}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <defs><radialGradient id="outro" cx="0.5" cy="0.45" r="0.7"><stop offset="0" stopColor="#24387A" /><stop offset="1" stopColor={INK} /></radialGradient></defs>
        <rect width={W} height={H} fill="url(#outro)" />
        {[...Array(46)].map((_, i) => { const y = 1600 - ((k * (80 + random(`py${i}`) * 160) + random(`p0${i}`) * 1400) % 1400);
          return <circle key={i} cx={random(`px${i}`) * W + Math.sin(k * 2 + i) * 20} cy={y} r={3 + random(`pr${i}`) * 7} fill={i % 3 ? GOLD : PAPER} opacity={0.45} />; })}
        <g transform={`translate(540 ${600 + (1 - inn) * 300 - Math.abs(Math.sin(k * 4)) * 40}) rotate(${Math.sin(k * 2) * 6})`}><Pin x={0} y={0} size={340} mood="proud" pose="wave" mouth={mouth} frame={frame} /></g>
        <text x={540} y={1080} textAnchor="middle" fontSize={112} fontWeight={700} fill={PAPER} opacity={inn} style={{fontFamily: FONT}}>DrawSight</text>
        <rect x={460} y={1108} width={160 * inn} height={10} fill={GOLD} />
      </svg>
      <div style={{position: 'absolute', left: 90, width: 900, top: 1150, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 48, lineHeight: 1.2, color: PAPER, opacity: Math.min(1, k * 2) * (1 - domain)}}>{follow}</div>
      <div style={{position: 'absolute', left: 60, width: 960, top: 1150, textAlign: 'center', fontFamily: FONT, opacity: domain}}>
        <div style={{fontSize: 52, fontWeight: 700, color: GOLD}}>expressentrydrawsight.com</div>
        <div style={{fontSize: 34, fontWeight: 700, color: PAPER, marginTop: 14}}>Instagram @drawsight · Telegram t.me/DrawSight</div>
      </div>
      {/* the legal end lines: only those that apply to this video (tools/episodes.py picks them) */}
      <div style={{position: 'absolute', left: 70, width: 940, top: 1272, textAlign: 'center', fontFamily: FONT, color: PAPER, lineHeight: 1.35,
        background: 'rgba(5,10,28,0.6)', borderRadius: 20, padding: '16px 14px'}}>
        {legal.map((l, i) => <div key={i} style={{fontSize: i ? 27 : 31, color: i ? SOFT : PAPER, fontWeight: i ? 400 : 700, marginTop: i ? 8 : 0}}>{l}</div>)}
      </div>
    </AF>
  );
};
