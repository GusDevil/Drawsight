import React from 'react';
import {AbsoluteFill, Easing, Sequence, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import L from './layout.json';
import {Background, Bar, Captions, End, FONT, GOLD, Header, INK, PAPER, SOFT, TRACK, enter, sec, type Caption} from './parts';

// The brand's green and red (tools/facebook_post.py), on a paper panel as on the round card, so they read on any screen.
const GREEN = '#096A5C', RED = '#B42318';

export type Forecast = {value: number; low: number; high: number; miss: number; inside: boolean};
export type Props = {
  duration: number;
  label: string;                          // "Express Entry round #461"
  hook: {big: string; line: string; sub: string};
  name: string;                           // IRCC's full name for the round
  when: string;                           // "December 17, 2026"
  cutoff: number;
  size: number;
  forecast: Forecast | null;              // null: DrawSight made no forecast for this round
  compare: number;                        // seconds: our forecast beside IRCC's cutoff
  verdict: number | null;                 // when the miss is named
  next: number;                           // what's next
  nextLine: string;
  end: number;
  captions: Caption[];
  source: string;
  endLines: string[];
};

const ease = {extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const, easing: Easing.out(Easing.cubic)};

const Hook: React.FC<{hook: Props['hook']}> = ({hook}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const pop = interpolate(frame, [0, 8], [0.92, 1], ease);   // the cutoff is on screen from frame 0
  const rise = enter(frame, fps, 6);
  const line = interpolate(frame, [4, 22], [0, 1], ease);
  return (
    <div style={{position: 'absolute', left: L.left, top: L.hook.top, width: L.right - L.left, height: L.hook.bottom - L.hook.top,
                 display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
      <div style={{color: GOLD, fontSize: 300, fontWeight: 700, lineHeight: 1, transform: `scale(${pop})`, transformOrigin: 'left center'}}>{hook.big}</div>
      <div style={{width: (L.right - L.left) * line, height: 10, background: GOLD, marginTop: 24, borderRadius: 5}} />
      <div style={{color: PAPER, fontSize: 60, fontWeight: 700, lineHeight: 1.15, marginTop: 36, opacity: rise, transform: `translateY(${(1 - rise) * 30}px)`}}>{hook.line}</div>
      <div style={{color: SOFT, fontSize: 36, lineHeight: 1.3, marginTop: 22, opacity: rise}}>{hook.sub}</div>
    </div>
  );
};

// A number line: our likely range as a band, our forecast as a gold tick, IRCC's cutoff as a paper marker sliding in.
const Scale: React.FC<{f: Forecast; cutoff: number; progress: number}> = ({f, cutoff, progress}) => {
  const lo = Math.min(f.low, cutoff), hi = Math.max(f.high, cutoff), pad = Math.max(8, (hi - lo) * 0.25);
  const W = L.right - L.left, x = (v: number) => ((v - (lo - pad)) / (hi - lo + 2 * pad)) * W;
  const at = interpolate(progress, [0, 1], [x(f.value), x(cutoff)]);
  return (
    <div style={{position: 'relative', width: W, height: 136, marginTop: 20}}>
      <div style={{position: 'absolute', top: 60, left: 0, width: W, height: 16, borderRadius: 8, background: TRACK}} />
      <div style={{position: 'absolute', top: 54, left: x(f.low), width: x(f.high) - x(f.low), height: 28, borderRadius: 14, background: 'rgba(220,167,68,0.35)'}} />
      <div style={{position: 'absolute', top: 40, left: x(f.value) - 4, width: 8, height: 56, background: GOLD, borderRadius: 4}} />
      <div style={{position: 'absolute', top: 106, left: x(f.low), color: SOFT, fontSize: 28, transform: 'translateX(-50%)'}}>{f.low}</div>
      <div style={{position: 'absolute', top: 106, left: x(f.high), color: SOFT, fontSize: 28, transform: 'translateX(-50%)'}}>{f.high}</div>
      <div style={{position: 'absolute', top: 44, left: at - 24, width: 48, height: 48, borderRadius: 24, background: PAPER, border: `6px solid ${INK}`,
                   opacity: progress > 0 ? 1 : 0}} />
      <div style={{position: 'absolute', top: 0, left: at, color: PAPER, fontSize: 32, fontWeight: 700, transform: 'translateX(-50%)', opacity: progress}}>{cutoff}</div>
    </div>
  );
};

const Compare: React.FC<{p: Props}> = ({p}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = enter(frame, fps);
  const f = p.forecast;
  const slide = interpolate(frame, [12, 40], [0, 1], ease);
  const v = p.verdict === null ? null : enter(frame, fps, sec(p.verdict - p.compare, fps));
  const big = (label: string, value: string | number, color: string) => (
    <div style={{flex: 1}}>
      <div style={{color: SOFT, fontSize: 34}}>{label}</div>
      <div style={{color, fontSize: 120, fontWeight: 700, lineHeight: 1.05}}>{value}</div>
    </div>
  );
  return (
    <div style={{position: 'absolute', left: L.left, top: L.heading.top, width: L.right - L.left, opacity: t}}>
      <div style={{color: PAPER, fontSize: 40, fontWeight: 700}}>{p.when}</div>
      <div style={{display: 'flex', marginTop: 28, transform: `translateY(${(1 - t) * 30}px)`}}>
        {big('IRCC cutoff', p.cutoff, PAPER)}
        {big('Our forecast', f ? f.value : '—', GOLD)}
      </div>
      {f ? <Scale f={f} cutoff={p.cutoff} progress={slide} />
         : <div style={{color: SOFT, fontSize: 44, lineHeight: 1.3, marginTop: 60}}>DrawSight made no forecast for this round.</div>}
      {f && v !== null && (
        <div style={{marginTop: 20, background: PAPER, borderRadius: 24, padding: '22px 34px', opacity: v, transform: `scale(${0.95 + 0.05 * v})`, transformOrigin: 'left center'}}>
          <div style={{color: f.inside ? GREEN : RED, fontSize: 50, fontWeight: 700}}>
            {f.miss === 0 ? 'Exactly on the cutoff' : `${f.miss} point${f.miss === 1 ? '' : 's'} off`}
          </div>
          <div style={{color: f.inside ? GREEN : RED, fontSize: 40, marginTop: 6}}>{f.inside ? 'Inside' : 'Outside'} our range ({f.low}–{f.high})</div>
        </div>
      )}
    </div>
  );
};

const Next: React.FC<{line: string; size: number; name: string}> = ({line, size, name}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = enter(frame, fps);
  return (
    <div style={{position: 'absolute', left: L.left, top: L.hook.top, width: L.right - L.left, height: L.hook.bottom - L.hook.top,
                 display: 'flex', flexDirection: 'column', justifyContent: 'center', opacity: t}}>
      <div style={{color: SOFT, fontSize: 36}}>{name} · {size.toLocaleString('en-CA')} invitations</div>
      <div style={{color: GOLD, fontSize: 90, fontWeight: 700, marginTop: 30}}>What's next</div>
      <div style={{color: PAPER, fontSize: 56, fontWeight: 700, lineHeight: 1.2, marginTop: 24, transform: `translateY(${(1 - t) * 30}px)`}}>{line}</div>
    </div>
  );
};

export const RoundResult: React.FC<Props> = (p) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const span = (a: number, b: number) => ({from: sec(a, fps), durationInFrames: Math.max(1, sec(b, fps) - sec(a, fps))});
  return (
    <AbsoluteFill style={{fontFamily: FONT}}>
      <Background />
      {frame < sec(p.end, fps) && <Header label={p.label} source={p.source} />}
      <Sequence {...span(0, p.compare)} layout="none"><Hook hook={p.hook} /></Sequence>
      <Sequence {...span(p.compare, p.next)} layout="none"><Compare p={p} /></Sequence>
      <Sequence {...span(p.next, p.end)} layout="none"><Next line={p.nextLine} size={p.size} name={p.name} /></Sequence>
      <Sequence from={sec(p.end, fps)} layout="none"><End lines={p.endLines} /></Sequence>
      <div style={{position: 'absolute', left: L.left, top: L.bar.top, width: L.right - L.left}}>
        <Bar chance={1} progress={frame / Math.max(durationInFrames - 1, 1)} width={L.right - L.left} height={L.bar.height} />
      </div>
      <Captions captions={p.captions} />
    </AbsoluteFill>
  );
};

export const sample: Props = {
  duration: 14, label: 'Express Entry round #460', hook: {big: '424', line: 'lowest score invited', sub: 'French-language proficiency · 3,000 invitations'},
  name: 'French-language proficiency (Version 1)', when: 'December 16, 2026', cutoff: 424, size: 3000,
  forecast: {value: 400, low: 388, high: 412, miss: 24, inside: false}, compare: 3, verdict: 6, next: 9, nextLine: 'Updated chances for every kind of round',
  end: 11, captions: [{start: 0, end: 3, text: 'Sample captions'}], source: 'Source: IRCC rounds of invitations · Not immigration advice',
  endLines: ['Source: IRCC rounds of invitations. DrawSight estimates, not guarantees.', 'Not IRCC, not the Government of Canada, and not immigration advice.', 'Narration in this video is AI-generated.'],
};
