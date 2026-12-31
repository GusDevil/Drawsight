import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT} from './parts';

// "The Sight Anchor" (owner's shoot plan, Dec 30: shot 3, in 3D): the DrawSight eye with a maple leaf, centred on deep navy; a gold
// ring pulses outward and lights the floating guide symbols and a golden button; on screen FOLLOW FOR DRAWS. Real perspective: the
// emblem is extruded in layers, the camera dollies in and orbits a little, and the symbols sit at different depths (parallax).
const NAVY = '#0B1733', DEEP = '#050C1F', GOLD = '#E2B758', GOLD_HI = '#FFE7A6', GOLD_LO = '#8A6421';
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const ease = Easing.bezier(0.22, 1, 0.36, 1);

// an 11-point maple leaf, centred on 0,0, about 100 units tall
const LEAF = 'M0,-50 L7,-36 L15,-40 L12,-18 L26,-30 L30,-22 L42,-26 L36,-10 L46,-4 L24,12 L28,22 L4,18 L4,40 L-4,40 L-4,18 L-28,22 L-24,12 L-46,-4 L-36,-10 L-42,-26 L-30,-22 L-26,-30 L-12,-18 L-15,-40 L-7,-36 Z';

const Emblem: React.FC<{shade: number; glow: number}> = ({shade, glow}) => {
  const c = shade < 1 ? GOLD_LO : GOLD;
  return (
    <svg width={720} height={720} viewBox="-360 -360 720 720" style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
      <defs>
        <linearGradient id={`g${shade}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={shade < 1 ? GOLD_LO : GOLD_HI} />
          <stop offset="0.5" stopColor={c} />
          <stop offset="1" stopColor={GOLD_LO} />
        </linearGradient>
      </defs>
      <circle r={300} fill="none" stroke={`url(#g${shade})`} strokeWidth={10} />
      <circle r={268} fill="none" stroke={`url(#g${shade})`} strokeWidth={3} opacity={0.7} />
      {/* the eye: two arcs meeting at sharp corners, an iris ring, the leaf as the pupil */}
      <path d="M-230,0 Q0,-170 230,0 Q0,170 -230,0 Z" fill={shade < 1 ? 'none' : NAVY} stroke={`url(#g${shade})`} strokeWidth={22} strokeLinejoin="miter" />
      <circle r={112} fill="none" stroke={`url(#g${shade})`} strokeWidth={14} />
      <g transform="scale(1.55)"><path d={LEAF} fill={`url(#g${shade})`} /></g>
      {shade >= 1 && <circle r={300} fill="none" stroke={GOLD_HI} strokeWidth={4} opacity={glow} style={{filter: 'blur(6px)'}} />}
    </svg>
  );
};

const SYMBOLS: {x: number; y: number; z: number; kind: 'tri' | 'sq' | 'cross' | 'dot'; r: number}[] = [
  {x: -380, y: -330, z: 160, kind: 'tri', r: 18}, {x: 360, y: -360, z: -120, kind: 'sq', r: 0}, {x: 430, y: -60, z: 220, kind: 'cross', r: 0},
  {x: -450, y: 40, z: -60, kind: 'sq', r: 12}, {x: -330, y: 330, z: 120, kind: 'cross', r: 0}, {x: 340, y: 320, z: -180, kind: 'tri', r: -24},
  {x: 0, y: -470, z: 60, kind: 'dot', r: 0}, {x: 120, y: 470, z: 200, kind: 'sq', r: 30}, {x: -150, y: -450, z: -200, kind: 'cross', r: 0},
  {x: 470, y: 160, z: 40, kind: 'dot', r: 0}, {x: -470, y: -170, z: 240, kind: 'dot', r: 0}, {x: 220, y: -430, z: 140, kind: 'tri', r: 60},
];

const Symbol: React.FC<{kind: string; lit: number}> = ({kind, lit}) => {
  const s = {stroke: GOLD, strokeWidth: 4, fill: 'none', opacity: 0.25 + 0.75 * lit};
  return (
    <svg width={60} height={60} viewBox="-30 -30 60 60" style={{overflow: 'visible', filter: lit > 0.3 ? `drop-shadow(0 0 ${12 * lit}px ${GOLD})` : undefined}}>
      {kind === 'tri' && <path d="M0,-20 L18,14 L-18,14 Z" {...s} />}
      {kind === 'sq' && <rect x={-16} y={-16} width={32} height={32} {...s} />}
      {kind === 'cross' && <g {...s}><circle r={12} /><path d="M0,-24 V24 M-24,0 H24" /></g>}
      {kind === 'dot' && <circle r={7} fill={GOLD} opacity={0.3 + 0.7 * lit} />}
    </svg>
  );
};

export const SightAnchor: React.FC = () => {
  const frame = useCurrentFrame(), {fps, durationInFrames, width: W, height: H} = useVideoConfig();
  const t = frame / fps, T = durationInFrames / fps;
  const arrive = interpolate(t, [0, 1.1], [0, 1], {...clamp, easing: ease});
  const dolly = interpolate(t, [0, T], [-520, 40], {...clamp, easing: Easing.out(Easing.cubic)});
  const yaw = Math.sin(t * 1.1) * 20 * (1 - 0.3 * arrive) + (1 - arrive) * -35;
  const pitch = 10 + Math.cos(t * 0.9) * 6;
  // the gold ring: a new pulse every 1.2 s, travelling outward through the symbols
  const pulses = [0, 1, 2, 3].map((i) => (t - 0.6 - i * 1.2) / 1.6).filter((p) => p > 0 && p < 1);
  const ringR = (p: number) => 300 + p * 560;
  const litBy = (x: number, y: number) => Math.max(0, ...pulses.map((p) => 1 - Math.min(1, Math.abs(Math.hypot(x, y) - ringR(p)) / 90)));
  const glow = pulses.length ? Math.max(...pulses.map((p) => 1 - p)) : 0;
  const btn = interpolate(t, [1.4, 2.0], [0, 1], {...clamp, easing: Easing.out(Easing.back(1.5))});
  const words = interpolate(t, [1.0, 1.5], [0, 1], clamp);
  const sheen = ((t * 0.6) % 1.6) - 0.3;
  return (
    <AbsoluteFill style={{background: `radial-gradient(ellipse at 50% 42%, ${NAVY} 0%, ${DEEP} 70%)`, overflow: 'hidden', fontFamily: FONT}}>
      {/* faint star dust for depth */}
      <svg width={W} height={H} style={{position: 'absolute', opacity: 0.5}}>
        {Array.from({length: 70}, (_, i) => {
          const x = (i * 397) % W, y = (i * 613) % H, tw = 0.3 + 0.7 * Math.abs(Math.sin(t * 1.5 + i));
          return <circle key={i} cx={x} cy={y} r={i % 5 === 0 ? 2.2 : 1.2} fill="#BFD0F0" opacity={0.15 + 0.35 * tw} />;
        })}
      </svg>
      <div style={{position: 'absolute', inset: 0, perspective: 1400, perspectiveOrigin: '50% 42%'}}>
        <div style={{position: 'absolute', left: W / 2, top: H * 0.42, transformStyle: 'preserve-3d',
          transform: `translateZ(${dolly}px) rotateX(${pitch}deg) rotateY(${yaw}deg) scale(${(0.7 + 0.3 * arrive) * 1.25})`}}>
          {/* the pulse rings, in the emblem's plane */}
          {pulses.map((p, i) => (
            <div key={i} style={{position: 'absolute', left: -ringR(p), top: -ringR(p), width: ringR(p) * 2, height: ringR(p) * 2, borderRadius: '50%',
              border: `${6 * (1 - p) + 2}px solid ${GOLD_HI}`, opacity: 0.85 * (1 - p), boxShadow: `0 0 ${40 * (1 - p)}px ${GOLD}`, transform: 'translateZ(-10px)'}} />
          ))}
          {/* the emblem, extruded: darker layers behind, the lit face in front */}
          {Array.from({length: 20}, (_, i) => (
            <div key={i} style={{position: 'absolute', left: -360, top: -360, width: 720, height: 720, transform: `translateZ(${-i * 4}px)`, opacity: i === 0 ? 1 : 0.95 - i * 0.02}}>
              <Emblem shade={i === 0 ? 1 : 0.5} glow={glow} />
            </div>
          ))}
          {/* a light sweep across the front face */}
          <div style={{position: 'absolute', left: -360, top: -360, width: 720, height: 720, transform: 'translateZ(2px)', borderRadius: '50%', overflow: 'hidden', mixBlendMode: 'screen'}}>
            <div style={{position: 'absolute', top: -200, left: `${sheen * 100}%`, width: 140, height: 1200, transform: 'rotate(25deg)',
              background: 'linear-gradient(90deg, transparent, rgba(255,240,200,0.35), transparent)'}} />
          </div>
          {/* the floating guide symbols, each at its own depth */}
          {SYMBOLS.map((s, i) => {
            const bob = Math.sin(t * 1.3 + i) * 10, lit = litBy(s.x, s.y);
            return (
              <div key={i} style={{position: 'absolute', left: s.x - 30, top: s.y - 30 + bob, transform: `translateZ(${s.z}px) rotate(${s.r + t * 6 * (i % 2 ? 1 : -1)}deg)`,
                opacity: interpolate(t, [0.3 + i * 0.05, 0.9 + i * 0.05], [0, 1], clamp)}}>
                <Symbol kind={s.kind} lit={lit} />
              </div>
            );
          })}
        </div>
      </div>
      {/* FOLLOW FOR DRAWS, then the golden button rising in 3D */}
      <div style={{position: 'absolute', left: 0, width: W, top: 1370, textAlign: 'center', opacity: words, transform: `translateY(${(1 - words) * 30}px)`,
        color: GOLD_HI, fontSize: 74, fontWeight: 700, letterSpacing: 6, textShadow: `0 0 24px rgba(226,183,88,0.55)`}}>FOLLOW FOR DRAWS</div>
      <div style={{position: 'absolute', left: 0, width: W, top: 1490, display: 'flex', justifyContent: 'center', perspective: 900}}>
        <div style={{transform: `rotateX(${(1 - btn) * 70 + 14}deg) scale(${0.6 + 0.4 * btn})`, opacity: btn, transformStyle: 'preserve-3d'}}>
          <div style={{position: 'absolute', inset: 0, borderRadius: 60, background: GOLD_LO, transform: 'translateZ(-16px) translateY(10px)'}} />
          <div style={{position: 'relative', padding: '26px 84px', borderRadius: 60, background: `linear-gradient(180deg, ${GOLD_HI}, ${GOLD} 55%, ${GOLD_LO})`,
            boxShadow: `0 0 ${30 + 30 * glow}px rgba(226,183,88,${0.4 + 0.4 * glow})`, color: DEEP, fontSize: 52, fontWeight: 800}}>Follow DrawSight</div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
