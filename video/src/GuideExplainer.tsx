import React from 'react';
import {AbsoluteFill, Easing, Sequence, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import L from './layout.json';
import {Background, Bar, Captions, End, FONT, GOLD, Header, INK, PAPER, SOFT, enter, fit, lines, sec, type Caption} from './parts';
import {Stage, type Cast, type Gag} from './cast';

export type Point = {text: string; at: number};                 // `at`: when the voice reaches it (it slides in then)
export type Slide = {start: number; title: string; points: Point[]};
export type Quiz = {options: string[]; answer: number; explanation: string; pause: number; reveal: number};
export type Props = {
  duration: number;
  label: string;                          // the guide's series, e.g. "Checklist"
  title: string;
  cover: string;                          // the opening line under the title ('' for none)
  slides: Slide[];                        // a guide: one per carousel slide (a single-card guide: one)
  quiz: Quiz | null;                      // a quiz: question and options, a countdown, then the answer
  end: number;
  captions: Caption[];
  source: string;
  endLines: string[];
  cast?: Cast;                            // Pin hosts the cover; an example story's person stands beside Pin
  gag?: Gag;                              // Pin's face and sign on the cover
};

const W = L.right - L.left, TOP = L.heading.top, BOTTOM = L.bar.top - 18;
const ease = {extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const, easing: Easing.out(Easing.cubic)};

const STAGE = 330;   // with a cast, the characters take the top of the hook area and the title the rest

const Cover: React.FC<{title: string; cover: string; cast?: Cast; gag?: Gag}> = ({title, cover, cast, gag}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const pop = interpolate(frame, [0, 8], [0.94, 1], ease);   // the title is on screen from frame 0
  const rise = enter(frame, fps, 8);
  const top = cast ? L.hook.top + STAGE + 20 : L.hook.top;
  const room = L.hook.bottom - top - (cover ? (cast ? 130 : 190) : 0);
  const size = fit(cast ? [72, 64, 58, 52, 46] : [88, 80, 72, 64, 56], (s) => lines(title, s) * s * 1.1, Math.min(420, room));
  return (
    <>
    {cast && (
      <svg width={W} height={STAGE} viewBox={`0 0 920 ${STAGE}`} style={{position: 'absolute', left: L.left, top: L.hook.top, overflow: 'visible'}}>
        <Stage cast={cast} who="pin" since={frame} width={920} wave={frame < 40} gag={gag} />
      </svg>
    )}
    <div style={{position: 'absolute', left: L.left, top, width: W, height: L.hook.bottom - top,
                 display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
      <div style={{color: PAPER, fontSize: size, fontWeight: 700, lineHeight: 1.1, transform: `scale(${pop})`, transformOrigin: 'left center'}}>{title}</div>
      {cover && (
        <div style={{display: 'flex', marginTop: 40, opacity: rise, transform: `translateY(${(1 - rise) * 30}px)`}}>
          <div style={{width: 10, background: GOLD, borderRadius: 5, marginRight: 26}} />
          <div style={{color: GOLD, fontSize: cast ? 40 : 46, fontWeight: 700, lineHeight: 1.25}}>{cover}</div>
        </div>
      )}
    </div>
    </>
  );
};

const SlideView: React.FC<{slide: Slide; heading: string; n: number; of: number}> = ({slide, heading, n, of}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = enter(frame, fps);
  const titleSize = fit([60, 54, 48, 44], (s) => lines(heading, s) * s * 1.15, 150);
  const top = 50 + lines(heading, titleSize) * titleSize * 1.15 + 30;
  const room = BOTTOM - TOP - top;
  const size = fit([52, 48, 46, 44, 42, 40, 38, 36, 34, 32, 30], (s) => slide.points.reduce((h, pt) => h + lines(pt.text, s, W - 44) * s * 1.25 + 22, 0), room);
  return (
    <div style={{position: 'absolute', left: L.left, top: TOP, width: W}}>
      <div style={{color: SOFT, fontSize: 32, height: 50, opacity: t}}>{of > 1 ? `${n} of ${of}` : ''}</div>
      <div style={{color: PAPER, fontSize: titleSize, fontWeight: 700, lineHeight: 1.15, opacity: t, transform: `translateY(${(1 - t) * 24}px)`}}>{heading}</div>
      <div style={{marginTop: 30}}>
        {slide.points.map((pt) => {
          const s = enter(frame, fps, sec(pt.at - slide.start, fps));
          return (
            <div key={pt.text} style={{display: 'flex', marginBottom: 22, opacity: s, transform: `translateX(${(1 - s) * 90}px)`}}>
              <div style={{width: 18, height: 18, borderRadius: 9, background: GOLD, marginTop: size * 0.4, marginRight: 26, flexShrink: 0}} />
              <div style={{color: PAPER, fontSize: size, lineHeight: 1.25}}>{pt.text}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

const QuizView: React.FC<{title: string; quiz: Quiz}> = ({title, quiz}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const now = frame / fps;
  const shown = now >= quiz.reveal;
  const r = enter(frame, fps, sec(quiz.reveal, fps));
  const waiting = now >= quiz.pause && !shown;
  const left = Math.max(1, Math.ceil(quiz.reveal - now));
  const titleSize = fit([60, 54, 48, 44], (s) => lines(title, s) * s * 1.15, 210);
  return (
    <div style={{position: 'absolute', left: L.left, top: TOP, width: W}}>
      <div style={{color: PAPER, fontSize: titleSize, fontWeight: 700, lineHeight: 1.15}}>{title}</div>
      <div style={{marginTop: 28}}>
        {quiz.options.map((o, i) => {
          const s = enter(frame, fps, 6 + i * 5);
          const right = i === quiz.answer;
          return (
            <div key={o} style={{display: 'flex', alignItems: 'center', height: 64, marginBottom: 12, padding: '0 24px', borderRadius: 16,
                                 opacity: s * (shown && !right ? 1 - 0.55 * r : 1), transform: `translateX(${(1 - s) * 80}px)`,
                                 background: shown && right ? GOLD : 'rgba(247,245,240,0.10)'}}>
              <div style={{color: shown && right ? INK : GOLD, fontSize: 36, fontWeight: 700, width: 54}}>{'ABCD'[i]}</div>
              <div style={{color: shown && right ? INK : PAPER, fontSize: 36, fontWeight: shown && right ? 700 : 400}}>{o}</div>
            </div>
          );
        })}
      </div>
      {waiting && (
        <div style={{display: 'flex', alignItems: 'center', marginTop: 24}}>
          <div style={{color: GOLD, fontSize: 96, fontWeight: 700, width: 90}}>{left}</div>
          <div style={{color: SOFT, fontSize: 40}}>Your answer?</div>
        </div>
      )}
      {shown && (
        <div style={{color: PAPER, fontSize: fit([38, 36, 34, 32], (s) => lines(quiz.explanation, s) * s * 1.25, 190), lineHeight: 1.25, marginTop: 24,
                     opacity: r, transform: `translateY(${(1 - r) * 30}px)`}}>{quiz.explanation}</div>
      )}
    </div>
  );
};

export const GuideExplainer: React.FC<Props> = (p) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const span = (a: number, b: number) => ({from: sec(a, fps), durationInFrames: Math.max(1, sec(b, fps) - sec(a, fps))});
  const starts = p.slides.map((s) => s.start);
  return (
    <AbsoluteFill style={{fontFamily: FONT}}>
      <Background />
      {frame < sec(p.end, fps) && <Header label={p.label} source={p.source} />}
      {p.quiz ? <Sequence {...span(0, p.end)} layout="none"><QuizView title={p.title} quiz={p.quiz} /></Sequence> : (
        <>
          <Sequence {...span(0, starts[0] ?? p.end)} layout="none"><Cover title={p.title} cover={p.cover} cast={p.cast} gag={p.gag} /></Sequence>
          {p.slides.map((s, i) => (
            <Sequence key={s.start} {...span(s.start, starts[i + 1] ?? p.end)} layout="none">
              <SlideView slide={s} heading={s.title || p.title} n={i + 1} of={p.slides.length} />
            </Sequence>
          ))}
        </>
      )}
      <Sequence from={sec(p.end, fps)} layout="none"><End lines={p.endLines} /></Sequence>
      <div style={{position: 'absolute', left: L.left, top: L.bar.top, width: W}}>
        <Bar chance={1} progress={frame / Math.max(durationInFrames - 1, 1)} width={W} height={L.bar.height} />
      </div>
      <Captions captions={p.captions} />
    </AbsoluteFill>
  );
};

export const sample: Props = {
  duration: 14, label: 'Guide', title: 'Language tests for Express Entry: which ones count', cover: 'Five accepted tests and a 2-year limit',
  slides: [{start: 4, title: 'English tests', points: [{text: 'CELPIP-General', at: 5}, {text: 'IELTS General Training', at: 6}]}], quiz: null,
  end: 10, captions: [{start: 0, end: 3, text: 'Sample captions'}], source: 'Source: IRCC, checked Dec 27, 2026 · Not immigration advice',
  endLines: ['Source: IRCC rounds of invitations. DrawSight estimates, not guarantees.', 'Not IRCC, not the Government of Canada, and not immigration advice.', 'Narration in this video is AI-generated.'],
};
