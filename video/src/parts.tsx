import React from 'react';
import {AbsoluteFill, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import L from './layout.json';
import {Pin} from './cast';   // DrawSight's host waves on every closing card

// Shared by every DrawSight Reel template: brand, fonts, background, header, bar, end card, captions.
// Brand (tools/facebook_post.py): ink, paper, gold; Atkinson Hyperlegible from site/assets/fonts (the render's public dir).
export const INK = '#0F2347', PAPER = '#F7F5F0', GOLD = '#DCA744', SOFT = '#B9C3D3', TRACK = '#22365E';
export const FONT = 'Atkinson Hyperlegible';

if (typeof document !== 'undefined') {
  const wait = delayRender('Loading Atkinson Hyperlegible');
  Promise.all(([['400', 'atkinson-hyperlegible-latin-400-normal.woff2'], ['700', 'atkinson-hyperlegible-latin-700-normal.woff2']] as const)
    .map(([weight, file]) => new FontFace(FONT, `url(${staticFile(file)})`, {weight}).load().then((f) => document.fonts.add(f))))
    .then(() => continueRender(wait), (e) => { throw e; });   // a missing font fails the render (the machine then posts the card Reel)
}

export type Caption = {start: number; end: number; text: string; fr?: string};   // fr: the French subtitle under the English (owner, 2026-12-29)
export const sec = (s: number, fps: number) => Math.round(s * fps);
export const enter = (frame: number, fps: number, delay = 0) => spring({frame: frame - delay, fps, config: {damping: 200}, durationInFrames: 14});

export const Background: React.FC = () => {
  const frame = useCurrentFrame();
  const x = interpolate(frame, [0, 900], [260, 820], {extrapolateRight: 'clamp'});   // a slow gold glow, so even still moments move
  return (
    <AbsoluteFill style={{backgroundColor: INK}}>
      <AbsoluteFill style={{background: `radial-gradient(circle at ${x}px 700px, rgba(220,167,68,0.16), rgba(15,35,71,0) 560px)`}} />
      <div style={{position: 'absolute', left: 0, top: 0, width: 1080, height: 14, background: GOLD}} />
    </AbsoluteFill>
  );
};

export const Header: React.FC<{label: string; source: string}> = ({label, source}) => (
  <div style={{position: 'absolute', left: L.left, top: L.header.top, width: L.right - L.left}}>
    <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
      <div style={{color: GOLD, fontSize: 34, fontWeight: 700, letterSpacing: 1}}>{label.toUpperCase()}</div>
      <div style={{color: INK, background: SOFT, fontSize: 24, fontWeight: 700, padding: '4px 14px', borderRadius: 20}}>AI VOICE</div>
    </div>
    <div style={{color: SOFT, fontSize: 28, marginTop: 10}}>{source}</div>
  </div>
);

export const Bar: React.FC<{chance: number; progress: number; width: number; height?: number}> = ({chance, progress, width, height = 16}) => (
  <div style={{width, height, borderRadius: height / 2, background: TRACK, overflow: 'hidden'}}>
    <div style={{width: Math.max(chance > 0 ? height : 0, width * chance * progress), height, borderRadius: height / 2, background: GOLD}} />
  </div>
);

export const End: React.FC<{lines: string[]}> = ({lines}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = enter(frame, fps);
  return (
    <div style={{position: 'absolute', left: L.left, top: L.end.top, width: L.right - L.left, height: L.end.bottom - L.end.top,
                 display: 'flex', flexDirection: 'column', justifyContent: 'center', opacity: t, transform: `scale(${0.96 + 0.04 * t})`}}>
      <div style={{color: PAPER, fontSize: 110, fontWeight: 700}}>DrawSight</div>
      <svg width={190} height={225} viewBox="-150 -40 300 380" style={{position: 'absolute', right: 0, top: 0, overflow: 'visible'}}><Pin x={0} y={0} size={300} speaking={false} since={30} wave /></svg>
      <div style={{width: 180 * t, height: 10, background: GOLD, margin: '18px 0 30px'}} />
      <div style={{color: PAPER, fontSize: 46, fontWeight: 700}}>Free Express Entry forecasts and guides</div>
      <div style={{color: GOLD, fontSize: 48, fontWeight: 700, marginTop: 18}}>expressentrydrawsight.com</div>
      <div style={{color: PAPER, fontSize: 34, fontWeight: 700, marginTop: 14}}>Instagram @drawsight · Telegram t.me/DrawSight · Facebook: DrawSight</div>
      {lines.map((l) => <div key={l} style={{color: SOFT, fontSize: 31, marginTop: 18, lineHeight: 1.3}}>{l}</div>)}
    </div>
  );
};

export const Captions: React.FC<{captions: Caption[]}> = ({captions}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const now = frame / fps;
  const c = captions.find((x) => x.start <= now && now < x.end);
  if (!c) return null;
  const t = enter(frame, fps, sec(c.start, fps));
  return (
    <div style={{position: 'absolute', left: L.left, top: L.captions.top, width: L.captions.right - L.left, height: L.captions.bottom - L.captions.top,
                 display: 'flex', alignItems: 'center'}}>
      <div style={{background: 'rgba(247,245,240,0.10)', borderRadius: 18, padding: '12px 22px', transform: `scale(${0.97 + 0.03 * t})`, transformOrigin: 'left center'}}>
        <div style={{color: PAPER, fontSize: c.fr ? 40 : 46, fontWeight: 700, lineHeight: 1.2}}>{c.text}</div>
        {c.fr && <div lang="fr" style={{color: SOFT, fontSize: 32, fontWeight: 400, fontStyle: 'italic', lineHeight: 1.2, marginTop: 4}}>{c.fr}</div>}
      </div>
    </div>
  );
};


// Machine text varies in length: pick the largest size whose estimated lines fit. Atkinson Hyperlegible's average
// letter is under 0.56 em, so the estimate errs on the side of more lines (text never runs into the captions).
export const lines = (text: string, size: number, width = L.right - L.left) => {
  const per = Math.max(1, Math.floor(width / (size * 0.56)));
  let n = 1, used = 0;
  for (const w of text.split(/\s+/)) {
    if (used && used + 1 + w.length > per) { n += 1; used = w.length; } else used += (used ? 1 : 0) + w.length;
  }
  return n;
};
export const fit = (sizes: number[], height: (s: number) => number, room: number) => sizes.find((s) => height(s) <= room) ?? sizes[sizes.length - 1];
