import React from 'react';
import {useCurrentFrame} from 'remotion';
import {GOLD, INK, PAPER, SOFT, enter} from './parts';

// DrawSight's recurring cast (owner, 2026-12-29: characters people relate to and follow, human and funny, facts untouched).
// Pin is DrawSight's host: a map pin, because DrawSight shows where you could land. The example people are flat drawings,
// always tagged "Example", never a photo or a real person. Shapes only: nothing that looks like IRCC or the Government of Canada.
export type Person = {name: string; skin: string; hair: string; shirt: string; style?: 'bun' | 'short' | 'long'};
export type Cast = {person?: Person};

const talk = (frame: number, on: boolean) => (on ? 0.35 + 0.65 * Math.abs(Math.sin(frame / 2.6)) : 0);
const blink = (frame: number, seed: number) => ((frame + seed) % 97 < 4 ? 0.12 : 1);

// Pin: gold teardrop, round face, stick arms. Bounces when it speaks, waves on `wave`.
export type Gag = {mood?: string; sign?: string; pose?: string};   // pose: 'point' (at the screen), 'shrug', or the usual arms   // humour that isn't a joke: Pin's face, and a small sign Pin holds up

const Face: React.FC<{mood: string; frame: number; mouth: number}> = ({mood, frame, mouth}) => {
  const b = blink(frame, 0);
  if (mood === 'wink') return (<g>
    <ellipse cx={-28} cy={55} rx={11} ry={16 * b} fill={INK} />
    <path d="M 16 56 Q 28 46 40 56" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" />
    <path d={`M -32 94 Q 0 ${120 + 14 * mouth} 32 94`} stroke={INK} strokeWidth={8} fill={mouth > 0.4 ? INK : 'none'} strokeLinecap="round" />
  </g>);
  if (mood === 'wow') return (<g>
    <circle cx={-28} cy={52} r={15 * Math.max(b, 0.2)} fill={INK} /><circle cx={28} cy={52} r={15 * Math.max(b, 0.2)} fill={INK} />
    <ellipse cx={0} cy={104} rx={14 + 6 * mouth} ry={16 + 6 * mouth} fill={INK} />
  </g>);
  if (mood === 'proud') return (<g>
    <path d="M -40 58 Q -28 44 -16 58" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" />
    <path d="M 16 58 Q 28 44 40 58" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" />
    <path d={`M -34 92 Q 0 ${128 + 10 * mouth} 34 92 Z`} fill={INK} />
  </g>);
  if (mood === 'worried') return (<g>   // the arc's empathy beat: brows up in the middle, a wobbly mouth
    <line x1={-42} y1={36} x2={-16} y2={28} stroke={INK} strokeWidth={6} strokeLinecap="round" />
    <line x1={16} y1={28} x2={42} y2={36} stroke={INK} strokeWidth={6} strokeLinecap="round" />
    <ellipse cx={-28} cy={58} rx={10} ry={14 * b} fill={INK} /><ellipse cx={28} cy={58} rx={10} ry={14 * b} fill={INK} />
    <path d={`M -24 ${108 - 4 * mouth} Q -12 ${100 + 8 * mouth} 0 106 Q 12 ${112 - 8 * mouth} 24 102`} stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" />
  </g>);
  if (mood === 'thinking') return (<g>   // tension: eyes up and to the side, mouth pushed over
    <ellipse cx={-20} cy={48} rx={10} ry={14 * b} fill={INK} /><ellipse cx={34} cy={48} rx={10} ry={14 * b} fill={INK} />
    <line x1={20} y1={24} x2={46} y2={20} stroke={INK} strokeWidth={6} strokeLinecap="round" />
    <path d={`M 2 102 Q 18 ${96 + 10 * mouth} 30 100`} stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" />
  </g>);
  if (mood === 'relieved') return (<g>   // relief: eyes closed in a smile, a long breath out
    <path d="M -40 56 Q -28 66 -16 56" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" />
    <path d="M 16 56 Q 28 66 40 56" stroke={INK} strokeWidth={7} fill="none" strokeLinecap="round" />
    <path d={`M -28 96 Q 0 ${116 + 16 * mouth} 28 96`} stroke={INK} strokeWidth={8} fill={mouth > 0.4 ? INK : 'none'} strokeLinecap="round" />
  </g>);
  if (mood === 'serious') return (<g>
    <line x1={-42} y1={30} x2={-16} y2={34} stroke={INK} strokeWidth={6} strokeLinecap="round" />
    <line x1={16} y1={34} x2={42} y2={30} stroke={INK} strokeWidth={6} strokeLinecap="round" />
    <ellipse cx={-28} cy={56} rx={10} ry={13 * b} fill={INK} /><ellipse cx={28} cy={56} rx={10} ry={13 * b} fill={INK} />
    <path d={`M -22 104 L 22 ${104 + 6 * mouth}`} stroke={INK} strokeWidth={8} strokeLinecap="round" />
  </g>);
  return (<g>
    <ellipse cx={-28} cy={55} rx={11} ry={16 * b} fill={INK} />
    <ellipse cx={28} cy={55} rx={11} ry={16 * b} fill={INK} />
    <path d={`M -30 98 Q 0 ${112 + 26 * mouth} 30 98`} stroke={INK} strokeWidth={8} fill={mouth > 0.4 ? INK : 'none'} strokeLinecap="round" />
  </g>);
};

// The sign Pin holds up: pops in a beat after Pin arrives, tilts a little, never covers the face.
const Sign: React.FC<{text: string; since: number}> = ({text, since}) => {
  const t = enter(since, 30, 18);
  const w = Math.min(560, 40 + text.length * 19);
  return (
    <g transform={`translate(${150} ${-60 + (1 - t) * 40}) rotate(${-6 + 2 * Math.sin(since / 20)}) scale(${0.6 + 0.4 * t})`} opacity={t}>
      <line x1={0} y1={40} x2={0} y2={150} stroke={PAPER} strokeWidth={8} strokeLinecap="round" />
      <rect x={-20} y={-30} width={w} height={74} rx={14} fill={PAPER} stroke={GOLD} strokeWidth={5} />
      <text x={-20 + w / 2} y={18} textAnchor="middle" fontSize={34} fontWeight={700} fill={INK}>{text}</text>
    </g>
  );
};

export const Pin: React.FC<{x: number; y: number; size: number; speaking: boolean; since: number; wave?: boolean; gag?: Gag}> = ({x, y, size, speaking, since, wave, gag}) => {
  const frame = useCurrentFrame();
  const s = size / 300;
  const hop = speaking ? -10 * Math.abs(Math.sin(frame / 7)) : 3 * Math.sin(frame / 18);
  const mouth = talk(frame, speaking);
  const arm = wave ? -40 + 30 * Math.sin(frame / 4) : speaking ? -12 * Math.sin(frame / 9) : 8;
  const inn = enter(since, 30);
  const breath = 1 + 0.012 * Math.sin(frame / 22);   // idle breathing, always on
  const pose = gag?.pose;
  const left = pose === 'shrug' ? {x2: -168, y2: 70} : {x2: -170, y2: 150};
  const right = pose === 'point' ? {x2: 196, y2: 40} : pose === 'shrug' ? {x2: 168, y2: 70} : {x2: 170, y2: 120 + 50 * Math.sin((arm * Math.PI) / 180) - 20};
  return (
    <g transform={`translate(${x} ${y + hop}) scale(${s * (0.9 + 0.1 * inn)} ${s * (0.9 + 0.1 * inn) * breath})`}>
      <ellipse cx={0} cy={300} rx={70} ry={12} fill={INK} opacity={0.35} />
      <path d="M0 290 C -40 220 -120 160 -120 80 A 120 120 0 1 1 120 80 C 120 160 40 220 0 290 Z" fill={GOLD} />
      <circle cx={0} cy={70} r={78} fill={PAPER} />
      <Face mood={gag?.mood ?? 'happy'} frame={frame} mouth={mouth} />
      {gag?.sign && <Sign text={gag.sign} since={since} />}
      <line x1={-112} y1={120} {...left} stroke={GOLD} strokeWidth={14} strokeLinecap="round" />
      <line x1={112} y1={120} {...right} stroke={GOLD} strokeWidth={14} strokeLinecap="round" />
    </g>
  );
};

// An example person: head, hair, shirt; the "EXAMPLE" tag is part of the drawing so it can never be cropped off.
export const Example: React.FC<{p: Person; x: number; y: number; size: number; speaking: boolean; since: number}> = ({p, x, y, size, speaking, since}) => {
  const frame = useCurrentFrame();
  const s = size / 300;
  const lean = speaking ? 3 * Math.sin(frame / 8) : 0;
  const mouth = talk(frame, speaking);
  const inn = enter(since, 30, 4);
  return (
    <g transform={`translate(${x + (1 - inn) * 120} ${y}) scale(${s})`} opacity={inn}>
      <g transform={`rotate(${lean} 0 200)`}>
      <ellipse cx={0} cy={300} rx={90} ry={12} fill={INK} opacity={0.35} />
      <path d="M -110 300 Q -110 170 0 165 Q 110 170 110 300 Z" fill={p.shirt} />
      <circle cx={0} cy={80} r={78} fill={p.skin} />
      {p.style === 'bun' && <circle cx={0} cy={-8} r={34} fill={p.hair} />}
      <path d={p.style === 'long' ? 'M -84 150 L -84 60 A 84 84 0 0 1 84 60 L 84 150 L 60 150 L 60 50 Q 0 20 -60 50 L -60 150 Z'
                                  : 'M -82 70 A 82 82 0 0 1 82 70 Q 40 30 -82 70 Z'} fill={p.hair} />
      <ellipse cx={-27} cy={82} rx={9} ry={13 * blink(frame, 41)} fill={INK} />
      <ellipse cx={27} cy={82} rx={9} ry={13 * blink(frame, 41)} fill={INK} />
      <path d={`M -24 118 Q 0 ${128 + 20 * mouth} 24 118`} stroke={INK} strokeWidth={7} fill={mouth > 0.4 ? INK : 'none'} strokeLinecap="round" />
      </g>
      <rect x={-150} y={318} width={300} height={50} rx={25} fill={INK} stroke={GOLD} strokeWidth={3} />
      <text x={0} y={352} textAnchor="middle" fontSize={26} fontWeight={700} fill={PAPER} letterSpacing={1}>EXAMPLE · {p.name.toUpperCase()}</text>
    </g>
  );
};

// The stage above the type: Pin on the left; the example person, if any, on the right. `who` says who is speaking.
export const Stage: React.FC<{cast: Cast; who: string; since: number; width: number; wave?: boolean; gag?: Gag}> = ({cast, who, since, width, wave, gag}) => (
  <g>
    <Pin x={cast.person ? 230 : width / 2 - (gag?.sign ? 160 : 0)} y={0} size={260} speaking={who === 'pin'} since={since} wave={wave && !gag?.sign} gag={cast.person ? {mood: gag?.mood, pose: gag?.pose} : gag} />
    {cast.person && <Example p={cast.person} x={width - 230} y={-20} size={250} speaking={who === 'person'} since={since} />}
  </g>
);
