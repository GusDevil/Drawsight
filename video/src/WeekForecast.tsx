import React from 'react';
import {AbsoluteFill, Easing, Sequence, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import L from './layout.json';
import {Background, Bar, Captions, End, FONT, GOLD, Header, PAPER, SOFT, enter, sec, type Caption} from './parts';


export type Item = {name: string; chance: number; pct: number; cutoff: number; low: number; high: number; size: number};
export type Props = {
  duration: number;                       // seconds; the voice sets it
  label: string;                          // e.g. "Next week in Express Entry"
  week: string;                           // e.g. "Week of January 4, 2027"
  hook: {big: string; line: string; sub: string; chance: number | null};
  pages: {start: number; items: Item[]}[];
  end: number;                            // when the end card starts
  captions: Caption[];
  source: string;                         // on screen throughout
  endLines: string[];                     // the end card's small print
};

const Hook: React.FC<{hook: Props['hook']; week: string}> = ({hook, week}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const pop = interpolate(frame, [0, 8], [0.92, 1], {extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)});   // on screen from frame 0
  const fill = interpolate(frame, [4, 22], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)});
  const rise = enter(frame, fps, 6);
  const big = hook.big.length > 6 ? 150 : 300;   // a word hook ("Next round?") on one line, a number as large as it goes
  return (
    <div style={{position: 'absolute', left: L.left, top: L.hook.top, width: L.right - L.left, height: L.hook.bottom - L.hook.top,
                 display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
      <div style={{color: GOLD, fontSize: big, fontWeight: 700, lineHeight: 1, transform: `scale(${pop})`, transformOrigin: 'left center'}}>{hook.big}</div>
      {hook.chance !== null && <div style={{marginTop: 28}}><Bar chance={hook.chance} progress={fill} width={L.right - L.left} height={22} /></div>}
      <div style={{color: PAPER, fontSize: 60, fontWeight: 700, lineHeight: 1.15, marginTop: 36, opacity: rise, transform: `translateY(${(1 - rise) * 30}px)`}}>{hook.line}</div>
      <div style={{color: SOFT, fontSize: 38, marginTop: 22, opacity: rise}}>{hook.sub || week}</div>
    </div>
  );
};

const Row: React.FC<{item: Item; delay: number}> = ({item, delay}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = enter(frame, fps, delay);
  const count = interpolate(frame, [delay + 4, delay + 22], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)});
  const size = Math.min(40, Math.floor(1300 / Math.max(item.name.length, 1)));   // long names get smaller, never cut
  return (
    <div style={{height: L.rows.height, opacity: t, transform: `translateX(${(1 - t) * 80}px)`}}>
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', height: 58}}>
        <div style={{color: PAPER, fontSize: size, fontWeight: 700, maxWidth: 760}}>{item.name}</div>
        <div style={{color: GOLD, fontSize: 46, fontWeight: 700}}>{Math.round(item.pct * count)}%</div>
      </div>
      <div style={{marginTop: 6}}><Bar chance={item.chance} progress={count} width={L.right - L.left} /></div>
      <div style={{color: SOFT, fontSize: 29, marginTop: 14}}>
        Cutoff about {item.cutoff} (likely {item.low}–{item.high}) · {item.size.toLocaleString('en-CA')} invitations
      </div>
    </div>
  );
};

const Page: React.FC<{items: Item[]; week: string; n: number; of: number}> = ({items, week, n, of}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = enter(frame, fps);
  return (
    <>
      <div style={{position: 'absolute', left: L.left, top: L.heading.top, width: L.right - L.left, color: PAPER, fontSize: 40, fontWeight: 700, opacity: t}}>
        {week}{of > 1 ? `  ·  ${n} of ${of}` : ''}
      </div>
      <div style={{position: 'absolute', left: L.left, top: L.rows.top, width: L.right - L.left}}>
        {items.map((it, i) => <Row key={it.name} item={it} delay={4 + i * 5} />)}
      </div>
    </>
  );
};

export const WeekForecast: React.FC<Props> = (p) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const starts = [0, ...p.pages.map((g) => g.start), p.end];
  const scene = (i: number) => ({from: sec(starts[i], fps), durationInFrames: Math.max(1, sec(starts[i + 1] ?? p.duration, fps) - sec(starts[i], fps))});
  return (
    <AbsoluteFill style={{fontFamily: FONT}}>
      <Background />
      {frame < sec(p.end, fps) && <Header label={p.label} source={p.source} />}
      <Sequence {...scene(0)} layout="none"><Hook hook={p.hook} week={p.week} /></Sequence>
      {p.pages.map((g, i) => (
        <Sequence key={g.start} {...scene(i + 1)} layout="none"><Page items={g.items} week={p.week} n={i + 1} of={p.pages.length} /></Sequence>
      ))}
      <Sequence from={sec(p.end, fps)} layout="none"><End lines={p.endLines} /></Sequence>
      <div style={{position: 'absolute', left: L.left, top: L.bar.top, width: L.right - L.left}}>
        <Bar chance={1} progress={frame / Math.max(durationInFrames - 1, 1)} width={L.right - L.left} height={L.bar.height} />
      </div>
      <Captions captions={p.captions} />
    </AbsoluteFill>
  );
};

export const sample: Props = {
  duration: 12, label: 'Next week in Express Entry', week: 'Week of January 4, 2027',
  hook: {big: '90%', line: 'chance of a Provincial Nominee Program round', sub: 'Week of January 4, 2027', chance: 0.897},
  pages: [{start: 3, items: [{name: 'Provincial Nominee Program', chance: 0.897, pct: 90, cutoff: 707, low: 604, high: 811, size: 772},
                             {name: 'Canadian Experience Class', chance: 0.612, pct: 61, cutoff: 547, low: 542, high: 552, size: 6000}]}],
  end: 8, captions: [{start: 0, end: 3, text: 'Sample captions'}],
  source: 'Source: IRCC rounds of invitations · Not immigration advice',
  endLines: ['Source: IRCC rounds of invitations. DrawSight estimates, not guarantees.', 'Not IRCC, not the Government of Canada, and not immigration advice.', 'Narration in this video is AI-generated.'],
};
