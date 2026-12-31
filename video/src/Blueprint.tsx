import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BrandBug, CAST, Cap, Captions, Confetti, ExampleTag, GREEN, H, Outro, Person, Pin, Pop, RED, Span, W, clamp, ease, lerp, mix, setShapes, within} from './kit';
import {Bed, Bedroom, Clock, Phone} from './HeroSixty';
import {Card, Office} from './ClockSixty';
import {Envelope, Gauge, Kitchen} from './LetterNine';
import {Classroom, Write} from './ElenaOne';
import {Door, Hall} from './DoorsSix';
import {Firework, Skyline} from './CountdownNine';

// The blueprint renderer (tools/blueprint.py): the machine's episodes, written by Claude to the standard of "The 60-day clock" v3 and
// checked before they render, are built here from a library of full-frame scene kinds. Every shot moves (an entrance and a slow push),
// Pin hosts, example people are always tagged, the ask and the outro close every episode with the legal lines that apply.
type Item = {label?: string; line?: string; icon?: string; value?: string | number; sub?: string; sign?: string; badge?: string; n?: string; why?: string; title?: string};
export type BpScene = {id: string; kind: string; setting?: string; words?: string[]; gold?: number[]; big?: string; prop?: string; phone_title?: string;
  cast?: string; name?: string; pose?: string; face?: string; pin_mood?: string; pin_pose?: string; title?: string; sub?: string; items?: Item[];
  pct?: number; center?: number; low?: number; high?: number; from?: number; to?: number; breakdown?: string; note?: string; rows?: Item[]; total?: string;
  left?: {title: string; lines: string[]}; right?: {title: string; lines: string[]}; tone?: string; num?: string; label?: string; quote?: string; source?: string};
export type BlueprintProps = {duration: number; scenes: Record<string, Span>; mouth: number[]; shapes?: number[]; captions: Cap[]; speaking: [number, number][];
  lines: {scene: string; text: string; start: number; end: number}[]; legal: string[]; bp: {scenes: BpScene[]; ask: {text: string; sub?: string}; follow: string}};

const SETTINGS = ['bedroom', 'kitchen', 'office', 'classroom', 'hall', 'rooftop', 'night', 'paper', 'spot'];

const Setting: React.FC<{name?: string; frame: number; dim?: number; warm?: number}> = ({name = 'night', frame, dim = 0, warm = 0.3}) => {
  switch (name) {
    case 'bedroom': return <g><Bedroom warm={warm} lamp={1} frame={frame} /><Bed warm={warm} frame={frame} /></g>;
    case 'kitchen': return <Kitchen frame={frame} dim={dim} />;
    case 'office': return <Office tint={warm * 0.5} />;
    case 'classroom': return <Classroom frame={frame} />;
    case 'hall': return <Hall />;
    case 'rooftop': return <Skyline frame={frame} />;
    case 'paper': return <g><rect width={W} height={H} fill="#F1E8D6" />{[...Array(18)].map((_, i) => { const a = random(`pp${i}`) * 6.28, r = 420 + random(`pr${i}`) * 380, x = 540 + Math.cos(a + frame / 90) * r, y = 960 + Math.sin(a + frame / 90) * r * 1.2;
      return <rect key={i} x={x - 50} y={y - 64} width={100} height={128} rx={6} fill="#FFFDF7" stroke="#D8CDB6" strokeWidth={3} opacity={0.7} transform={`rotate(${(a * 57 + frame) % 360} ${x} ${y})`} />; })}</g>;
    case 'spot': return <g><defs><radialGradient id="bspot" cx="0.5" cy="0.55" r="0.6"><stop offset="0" stopColor="#3D5BA8" /><stop offset="1" stopColor="#0A1230" /></radialGradient></defs><rect width={W} height={H} fill="url(#bspot)" />
      {[...Array(16)].map((_, i) => <rect key={i} x={540} y={-40} width={8} height={1400} fill={GOLD} opacity={0.07} transform={`rotate(${i * 22.5 + frame * 0.8} 540 1050)`} />)}</g>;
    default: return <g><defs><radialGradient id="bnight" cx="0.5" cy="0.45" r="0.75"><stop offset="0" stopColor="#24387A" /><stop offset="1" stopColor={INK} /></radialGradient></defs><rect width={W} height={H} fill="url(#bnight)" /></g>;
  }
};

const look = (c?: string) => (CAST as Record<string, {skin: string; hair: string; shirt: string; style: string}>)[c ?? ''] ?? CAST.amara;
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export const Blueprint: React.FC<BlueprintProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const mouth = p.speaking.some(([a, b]) => t >= a && t < b) ? p.mouth[frame] ?? 0 : 0;
  const list = p.bp.scenes, idx = list.findIndex((s) => within(t, S[s.id]));
  const ask = within(t, S.ask), outro = within(t, S.outro), end = p.duration - t;

  // when the voice reaches item i of a scene: its i-th line after the first if the counts fit, else evenly through the scene
  const itemAt = (s: BpScene, n: number) => {
    const ls = p.lines.filter((l) => l.scene === s.id), sp = S[s.id];
    if (ls.length === n) return ls.map((l) => l.start - 0.2);
    if (ls.length === n + 1) return ls.slice(1).map((l) => l.start - 0.2);
    return [...Array(n)].map((_, i) => sp.start + 0.25 + (sp.end - sp.start) * 0.8 * (i / Math.max(1, n)));   // first item at once, so the scene never opens empty
  };

  const body = (s: BpScene, i: number) => {
    const sp = S[s.id], lk = t - sp.start, len = sp.end - sp.start;
    const dir = i % 2 ? 1 : -1;
    const enter = i === 0 ? 0 : interpolate(lk, [0, 0.28], [1, 0], {...clamp, easing: ease});
    const push = interpolate(lk, [0, len], [1.0, 1.06], clamp);
    const items = s.items ?? [], at = itemAt(s, items.length);
    const cur = at.reduce((n, a, j) => (t >= a ? j : n), -1);
    const pop = (a: number) => spring({frame: (t - a) * fps, fps, config: {damping: 13, stiffness: 150}});
    const wrap = (inner: React.ReactNode, overlay?: React.ReactNode) => (
      <AbsoluteFill style={{transform: `translateX(${enter * dir * W}px) scale(${push})`, filter: enter > 0.02 ? `blur(${enter * 36}px)` : undefined}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>{inner}</svg>{overlay}
      </AbsoluteFill>
    );
    const pin = (x: number, y: number, size = 120) => <Pin x={x} y={y} size={size} mood={s.pin_mood ?? 'happy'} pose={s.pin_pose ?? 'point'} mouth={mouth} frame={frame} />;

    switch (s.kind) {
      case 'hook': {
        const slam = spring({frame: (lk - 0.4) * fps, fps, config: {damping: 8, stiffness: 150}});
        const buzz = s.prop === 'phone' && lk < 0.5 ? Math.sin(lk * 120) * 10 * (0.5 - lk) : 0;
        return wrap(<>
          <Setting name={s.setting} frame={frame} dim={0.3} />
          <rect width={W} height={H} fill="#000" opacity={0.35} />
          {s.big && <g transform={`translate(540 1000) scale(${lerp(slam, 3, 1)})`} opacity={Math.min(1, slam * 1.6) * 0.75}>
            <text x={0} y={150} textAnchor="middle" fontSize={s.big.length > 3 ? 300 : 520} fontWeight={700} fill={s.tone === 'calm' ? GOLD : RED} style={{fontFamily: FONT}}>{s.big}</text></g>}
          {s.prop === 'phone' && <g transform={`translate(${buzz} 0)`}><Phone x={540} y={1080} w={380} glow={1} rot={-4}>
            <g transform="translate(0 -120)"><rect x={-170} y={-55} width={340} height={120} rx={24} fill={PAPER} opacity={0.97} />
              <text x={-145} y={-10} fontSize={22} fontWeight={700} fill={INK}>now</text>
              <text x={-145} y={28} fontSize={28} fontWeight={700} fill={INK}>{(s.phone_title ?? 'New round').slice(0, 22)}</text></g></Phone></g>}
          {s.prop === 'letter' && <Envelope x={540} y={1150} s={1.3} rot={-4 + interpolate(lk, [0, 0.45], [10, 0], clamp)} />}
          {s.cast && <><Person look={look(s.cast)} x={540} y={1330} scale={0.75} pose={(s.pose as never) ?? 'up'} face={(s.face as never) ?? 'jaw'} frame={frame} />
            <ExampleTag name={s.name ?? cap(s.cast)} x={90} y={1520} /></>}
        </>, <Pop words={s.words ?? []} k={lk} fps={fps} top={360} size={(s.words ?? []).join(' ').length > 22 ? 92 : 108} gold={s.gold ?? []} delay={0.35} />);
      }
      case 'character': {
        const seated = s.setting === 'office';
        const react = lk > len * 0.55;
        return wrap(<>
          <Setting name={s.setting} frame={frame} warm={interpolate(lk, [0, len], [0.25, 0.6], clamp)} />
          {seated
            ? <g><Person look={look(s.cast)} x={540} y={1260} pose="type" face={(s.face as never) ?? 'determined'} frame={frame} sitting />
                <rect x={60} y={1420} width={960} height={40} rx={10} fill="#6B4A33" /><path d="M 380 1420 L 700 1420 L 680 1250 L 400 1250 Z" fill="#AEB7CC" /><circle cx={540} cy={1335} r={18} fill="#E9EDF5" /></g>
            : <Person look={look(s.cast)} x={420} y={1040} pose={(react ? (s.pose ?? 'up') : 'rest') as never} face={(react ? (s.face ?? 'smile') : 'calm') as never} frame={frame} />}
          {s.prop === 'phone' && !seated && <Phone x={560} y={1010} w={90} glow={1} rot={-14} />}
          {s.prop === 'letter' && !seated && <Envelope x={600} y={1090} s={0.5} rot={-8} open={interpolate(lk, [0.6, 1.4], [0, 1], clamp)} />}
          {pin(seated ? 200 : 780, seated ? 1250 : 820, 130)}
          {s.setting === 'bedroom' && react && <Confetti t={lk - len * 0.55} cx={420} cy={760} />}
          <ExampleTag name={s.name ?? cap(s.cast ?? 'example')} x={90} y={1500} />
        </>);
      }
      case 'cards':
        return wrap(<>
          <Setting name={s.setting ?? 'paper'} frame={frame} />
          <text x={540} y={430} textAnchor="middle" fontSize={62} fontWeight={700} fill={s.setting && s.setting !== 'paper' ? PAPER : INK} style={{fontFamily: FONT}}>{s.title}</text>
          {items.map((it, j) => { const g = pop(at[j]);
            return <Card key={j} x={70 + (j % 2 ? 1 : -1) * (1 - g) * 900} y={480 + j * 176} w={870} label={it.label ?? ''} line={it.line ?? ''} icon={it.icon ?? String(j + 1)} o={g} hi={j === cur ? 1 : 0} />; })}
        </>);
      case 'bars': {
        const vals = items.map((it) => Number(it.value) || 0), lo = Math.min(...vals) * 0.8, hi = Math.max(...vals);
        return wrap(<>
          <Setting name={s.setting ?? 'night'} frame={frame} dim={0.85} />
          <text x={540} y={450} textAnchor="middle" fontSize={56} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{s.title}</text>
          {items.map((it, j) => { const g = interpolate(t, [at[j], at[j] + 0.7], [0, 1], {...clamp, easing: ease}), w = 900 / items.length;
            const h = (((Number(it.value) || 0) - lo) / Math.max(1, hi - lo)) * 520 * g + 60 * g, x = 90 + j * w + w * 0.15;
            return (<g key={j}><rect x={x} y={1230 - h} width={w * 0.7} height={h} rx={16} fill={j === items.length - 1 ? GOLD : '#E7E9F0'} opacity={0.92} />
              <text x={x + w * 0.35} y={1205 - h} textAnchor="middle" fontSize={64} fontWeight={700} fill={PAPER} opacity={g} style={{fontFamily: FONT}}>{Number(it.value) >= 10000 ? Number(it.value).toLocaleString('en-US') : String(it.value)}</text>
              <text x={x + w * 0.35} y={1300} textAnchor="middle" fontSize={36} fontWeight={700} fill={PAPER} opacity={g} style={{fontFamily: FONT}}>{it.label}</text>
              <text x={x + w * 0.35} y={1345} textAnchor="middle" fontSize={30} fill={SOFT} opacity={g} style={{fontFamily: FONT}}>{it.sub}</text></g>); })}
        </>);
      }
      case 'dial': {
        const sweep = interpolate(lk, [0.2, 1.4], [0, (s.pct ?? 0) / 100], {...clamp, easing: ease}), r = 250, a = -90 + sweep * 360;
        const e = [540 + Math.cos((a * Math.PI) / 180) * r, 820 + Math.sin((a * Math.PI) / 180) * r];
        return wrap(<>
          <Setting name="night" frame={frame} />
          <rect x={290} y={370} width={500} height={64} rx={32} fill={GOLD} />
          <text x={540} y={414} textAnchor="middle" fontSize={36} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>DrawSight estimate</text>
          <text x={540} y={500} textAnchor="middle" fontSize={40} fill={SOFT} style={{fontFamily: FONT}}>{s.title}</text>
          <circle cx={540} cy={820} r={r} stroke="#2A3560" strokeWidth={50} fill="none" />
          <path d={`M 540 ${820 - r} A ${r} ${r} 0 ${sweep > 0.5 ? 1 : 0} 1 ${e[0]} ${e[1]}`} stroke={GOLD} strokeWidth={50} fill="none" strokeLinecap="round" />
          <text x={540} y={860} textAnchor="middle" fontSize={140} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{Math.round(sweep * 100)}%</text>
          {s.center != null && <text x={540} y={1180} textAnchor="middle" fontSize={64} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>Cutoff around {s.center}</text>}
          {s.low != null && <text x={540} y={1260} textAnchor="middle" fontSize={64} fontWeight={700} fill={GOLD} style={{fontFamily: FONT}}>Range {s.low} to {s.high}</text>}
          {pin(900, 1100, 110)}
        </>);
      }
      case 'gauge': {
        const jump = interpolate(lk, [len * 0.45, len * 0.6], [0, 1], {...clamp, easing: Easing.out(Easing.back(1.4))});
        const v = interpolate(lk, [0, 0.8], [0, s.from ?? 0], {...clamp, easing: ease}) + ((s.to ?? 0) - (s.from ?? 0)) * jump;
        return wrap(<>
          <Setting name="night" frame={frame} />
          <Gauge v={v} frame={frame} mouth={mouth} />
          {s.breakdown && <g opacity={1 - jump * 0.6}><rect x={140} y={1080} width={800} height={110} rx={24} fill="#16224A" />
            <text x={540} y={1150} textAnchor="middle" fontSize={44} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{s.breakdown}</text></g>}
          {s.note && <g opacity={jump}><rect x={90} y={1210} width={900} height={110} rx={24} fill={PAPER} />
            <text x={540} y={1280} textAnchor="middle" fontSize={38} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{s.note}</text></g>}
        </>);
      }
      case 'chalk': {
        const rows = s.rows ?? [], ra = itemAt(s, rows.length + 1);
        const prog = (a: number, d = 0.6) => interpolate(t, [a, a + d], [0, 1], clamp);
        return wrap(<>
          <Classroom frame={frame} />
          {s.title && <Write x={110} y={510} size={50} text={s.title} p={prog(sp.start + 0.1)} color={GOLD} />}
          {rows.map((r, j) => <g key={j}><Write x={110} y={620 + j * 120} size={80} text={r.n ?? ''} p={prog(ra[j], 0.5)} />
            <Write x={330} y={605 + j * 120} size={32} text={r.why ?? ''} p={prog(ra[j] + 0.3, 0.8)} bold={false} /></g>)}
          {s.total && <><line x1={110} y1={600 + rows.length * 120} x2={110 + 850 * prog(ra[rows.length] - 0.4, 0.4)} y2={600 + rows.length * 120} stroke="#F4F1E8" strokeWidth={8} />
            <Write x={110} y={740 + rows.length * 120 - 20} size={130} text={s.total} p={prog(ra[rows.length], 0.6)} color={GOLD} /></>}
          {s.note && <Write x={640} y={740 + rows.length * 120 - 20} size={30} text={s.note} p={prog(ra[rows.length] + 0.6, 0.6)} bold={false} />}
          {s.cast && <><Person look={look(s.cast)} x={900} y={1380} scale={0.62} pose="point" face="calm" frame={frame} flip /><ExampleTag name={s.name ?? cap(s.cast)} x={90} y={1220} /></>}
          {!s.cast && pin(180, 1170, 100)}
        </>);
      }
      case 'doors': {
        const n = items.length, w = n >= 5 ? 170 : n === 4 ? 210 : n === 3 ? 260 : 340, gap = (940 - n * w) / Math.max(1, n - 1);
        const glow = (a: number) => interpolate(t, [a - 0.15, a + 0.25], [0, 1], clamp);
        return wrap(<>
          <Hall />
          <text x={540} y={460} textAnchor="middle" fontSize={62} fontWeight={700} fill={GOLD} style={{fontFamily: FONT}}>{s.title}</text>
          {s.sub && <text x={540} y={520} textAnchor="middle" fontSize={36} fill={PAPER} style={{fontFamily: FONT}}>{s.sub}</text>}
          {items.map((d, j) => <Door key={j} x={70 + j * (w + gap)} y={700} w={w} h={n >= 5 ? 420 : 480} sign={d.sign ?? d.label ?? ''} sub={d.sub} badge={d.badge} lit={glow(at[j])} open={glow(at[j]) * 0.5} />)}
          {pin(lerp(lk / len, 120, 960), 1330, 110)}
        </>);
      }
      case 'fork': {
        const second = itemAt(s, 2)[1], r = pop(second), l = pop(sp.start);
        const sign = (x: number, side: {title: string; lines: string[]} | undefined, c: string, o: number, g: number) => side && (
          <g transform={`translate(${x} ${560 + (1 - g) * 300})`} opacity={o}>
            <rect x={-200} y={-200} width={400} height={400} rx={24} fill={PAPER} stroke={c} strokeWidth={8} />
            <text x={0} y={-120} textAnchor="middle" fontSize={44} fontWeight={700} fill={c} style={{fontFamily: FONT}}>{side.title}</text>
            {side.lines.slice(0, 4).map((x2, j) => <text key={j} x={0} y={-50 + j * 54} textAnchor="middle" fontSize={38} fill={INK} style={{fontFamily: FONT}}>{x2}</text>)}
            <rect x={-12} y={200} width={24} height={320} fill="#5A4636" />
          </g>);
        return wrap(<>
          <defs><linearGradient id="bdusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#24387A" /><stop offset="1" stopColor="#E9A86B" /></linearGradient></defs>
          <rect width={W} height={1100} fill="url(#bdusk)" /><rect y={1100} width={W} height={820} fill="#2F4B33" />
          <path d="M 470 1920 L 520 1100 L 560 1100 L 610 1920 Z" fill="#6E6A60" />
          <path d="M 520 1300 Q 300 1180 60 1120 L 120 1100 Q 320 1150 540 1260 Z" fill="#6E6A60" /><path d="M 560 1300 Q 780 1180 1020 1120 L 960 1100 Q 760 1150 540 1260 Z" fill="#6E6A60" />
          {sign(260, s.left, RED, l * (t >= second ? 0.55 : 1), l)}
          {sign(820, s.right, GREEN, t >= second ? r : 0, t >= second ? r : 0)}
          {pin(540, 1330, 170)}
        </>);
      }
      case 'reset': {
        const shake = lk < 0.3 ? Math.sin(lk * 120) * 20 : 0, crisis = s.tone === 'crisis';
        return (
          <AbsoluteFill style={{transform: `translate(${shake}px, ${-shake * 0.5}px)`}}>
            <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
              {crisis ? <><defs><radialGradient id="bcr" cx="0.5" cy="0.55" r="0.6"><stop offset="0" stopColor="#4A1E24" /><stop offset="1" stopColor="#0A0710" /></radialGradient></defs><rect width={W} height={H} fill="url(#bcr)" /></>
                : <Setting name="spot" frame={frame} />}
              <g transform={`translate(540 1050) scale(${interpolate(lk, [0, len], [0.92, 1.08], clamp)}) translate(-540 -1050)`}>
                <Pin x={540} y={760} size={crisis ? 420 : 600} mood="wow" pose="up" lean={-7 + Math.sin(lk * 3) * 2} mouth={mouth} frame={frame} />
              </g>
              <rect width={W} height={H} fill="#fff" opacity={interpolate(lk, [0, 0.12], [0.85, 0], clamp)} />
            </svg>
            <Pop words={s.words ?? []} k={lk} fps={fps} top={330} size={100} gold={s.gold ?? []} />
          </AbsoluteFill>
        );
      }
      case 'clock': {
        const slam = spring({frame: lk * fps, fps, config: {damping: 7, stiffness: 140}});
        return wrap(<>
          <Setting name={s.setting ?? 'night'} frame={frame} />
          <rect width={W} height={H} fill="#000" opacity={0.35 * slam} />
          <g transform={`translate(540 800) scale(${lerp(slam, 2.4, 0.9)})`} opacity={Math.min(1, slam * 2)}>
            <Clock x={0} y={0} r={330} t={lk} color={s.tone === 'calm' ? GREEN : RED} left={interpolate(lk, [0.4, len], [1, 0.9], clamp)} num={s.num ?? ''} label={s.label ?? ''} />
          </g>
          {s.note && <g opacity={interpolate(lk, [len * 0.4, len * 0.5], [0, 1], clamp)}><rect x={90} y={1180} width={900} height={110} rx={24} fill={PAPER} />
            <text x={540} y={1250} textAnchor="middle" fontSize={40} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{s.note}</text></g>}
        </>);
      }
      case 'quote': {
        const g = pop(sp.start + 0.3);
        return wrap(<>
          <Setting name={s.setting ?? 'office'} frame={frame} />
          <g transform={`translate(0 ${(1 - g) * 80})`} opacity={g}>
            <rect x={80} y={560} width={920} height={560} rx={30} fill={PAPER} />
            <text x={140} y={690} fontSize={150} fontWeight={700} fill={GOLD} style={{fontFamily: FONT}}>“</text>
            <foreignObject x={140} y={680} width={800} height={360}><div style={{fontFamily: FONT, fontSize: 50, fontWeight: 700, color: INK, lineHeight: 1.25}}>{s.quote}</div></foreignObject>
            <text x={940} y={1080} textAnchor="end" fontSize={34} fill="#45506E" style={{fontFamily: FONT}}>{s.source ?? 'IRCC, canada.ca'}</text>
          </g>
          {pin(880, 1300, 120)}
        </>);
      }
      case 'burst': {
        const colors = [GOLD, RED, GREEN, '#5B8DEF', '#C77DFF', PAPER];
        const it = cur >= 0 ? items[cur] : null, g = cur >= 0 ? pop(at[cur] + 0.35) : 0;
        return wrap(<>
          <Skyline frame={frame} />
          {items.map((_, j) => <Firework key={j} x={[300, 780, 220, 860, 400, 680][j % 6]} y={[620, 560, 700, 640, 560, 600][j % 6]} at={at[j] - 0.45} t={t} color={colors[j % 6]} size={1.2} />)}
          {pin(960, 1300, 100)}
        </>, it && (
          <div style={{position: 'absolute', left: 80, width: 920, top: 640, transform: `scale(${0.85 + 0.15 * g})`, opacity: g, fontFamily: FONT, background: 'rgba(255,253,247,0.96)',
            borderRadius: 30, padding: '28px 34px', boxShadow: '0 20px 60px rgba(0,0,0,0.45)', borderTop: `12px solid ${colors[cur % 6]}`}}>
            <div style={{fontSize: 64, fontWeight: 700, color: INK}}>{it.title ?? it.label}</div>
            <div style={{fontSize: 44, color: '#2B3550', marginTop: 18, lineHeight: 1.25}}>{it.line}</div>
          </div>));
      }
      default:
        return wrap(<Setting name="night" frame={frame} />, <Pop words={s.words ?? [s.title ?? '']} k={lk} fps={fps} top={700} size={96} gold={s.gold ?? []} />);
    }
  };

  const capTop = idx >= 0 ? ({cards: 1400, bars: 1420, dial: 1430, fork: 1560, burst: 1100, doors: 1420} as Record<string, number>)[list[idx].kind] ?? 1340 : 1340;
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {idx >= 0 && body(list[idx], idx)}
      {ask && <AskScene k={t - S.ask.start} frame={frame} fps={fps} text={p.bp.ask.text} sub={p.bp.ask.sub ?? 'Tell us in the comments'} mouth={mouth} />}
      {outro && <Outro k={t - S.outro.start} end={end} frame={frame} fps={fps} mouth={mouth} follow={p.bp.follow} legal={p.legal} />}
      {!outro && <BrandBug />}
      {!outro && <div style={{position: 'absolute', left: 0, top: 0, height: 8, width: `${Math.min(1, t / Math.max(1, S.outro.start)) * 100}%`, background: GOLD, opacity: 0.85}} />}   {/* retention: a progress bar shows how much is left, so viewers stay to the end */}
      {!outro && !ask && t > 0.4 && !(idx >= 0 && list[idx].kind === 'reset') && <Captions caps={p.captions} t={t} fps={fps} top={capTop} />}
    </AbsoluteFill>
  );
};

export const SCENE_KINDS = ['hook', 'character', 'cards', 'bars', 'dial', 'gauge', 'chalk', 'doors', 'fork', 'reset', 'clock', 'quote', 'burst'];
export {SETTINGS};
const sp = (a: number, b: number) => ({start: a, end: b});
export const blueprintSample: BlueprintProps = {duration: 3, scenes: {h: sp(0, 1), ask: sp(1, 2), outro: sp(2, 3)}, mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice'],
  bp: {scenes: [{id: 'h', kind: 'hook', words: ['Sample']}], ask: {text: 'Sample?'}, follow: 'Follow'}};
