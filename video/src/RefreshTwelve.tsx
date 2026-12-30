import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, GOLD, INK, PAPER, SOFT} from './parts';
import {AskScene, BrandBug, CAST, Captions, ExampleTag, GREEN, H, Outro, Person, Pin, Pop, RED, W, clamp, ease, lerp, mix, setShapes, within} from './kit';
import {Bed, Bedroom, Phone} from './HeroSixty';
import type {EpProps} from './LetterNine';

// "Refresh. Refresh. Refresh." (tools/episodes.py: refresh): Luc refreshes IRCC's rounds page at 1 AM until a round lands as a
// wall of numbers; Pin's magnifying glass picks out what each field means, using IRCC's own round 457 as the example.
type Field = {label: string; value: string; means: string};

export const RefreshTwelve: React.FC<EpProps> = (p) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps, S = p.scenes;
  setShapes(p.shapes);
  const mouth = p.speaking.some(([a, b]) => t >= a && t < b) ? p.mouth[frame] ?? 0 : 0;
  const k = (s: string) => t - S[s].start, len = (s: string) => S[s].end - S[s].start, at = (s: string) => within(t, S[s]);
  const fields: Field[] = p.data?.fields ?? [];
  const round: string = p.data?.round ?? '';

  // HOOK: Luc's thumb pulls the rounds page down on a phone that fills the frame; the screen flickers white on every refresh
  const hook = () => {
    const lk = k('hook');
    const cyc = (lk % 0.55) / 0.55, n = 15 + Math.floor(lk / 0.55);
    const pull = Math.sin(Math.min(1, cyc / 0.6) * Math.PI) * 140;   // the thumb drags down, then lets go
    const flick = cyc > 0.6 && cyc < 0.72 ? 1 - (cyc - 0.6) / 0.12 : 0;
    const shake = Math.sin(lk * 60) * 3;
    return (
      <AbsoluteFill style={{transform: `translate(${shake}px, 0) scale(${interpolate(lk, [0, len('hook')], [1.04, 1.12], clamp)})`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#03060F" />
          <ellipse cx={540} cy={1000} rx={620} ry={760} fill="#5B8DEF" opacity={0.12 + 0.1 * flick} />
          {/* the phone, close up */}
          <rect x={150} y={330} width={780} height={1500} rx={90} fill="#0B0F1C" stroke="#2B3350" strokeWidth={10} />
          <rect x={185} y={365} width={710} height={1430} rx={64} fill={mix('#101A3A', '#FFFFFF', flick * 0.85)} />
          <g transform={`translate(0 ${pull})`}>
            <text x={540} y={520} textAnchor="middle" fontSize={40} fontWeight={700} fill={SOFT} style={{fontFamily: FONT}}>Rounds of invitations</text>
            {[...Array(7)].map((_, i) => <g key={i}><rect x={230} y={580 + i * 150} width={620} height={110} rx={18} fill="#1C2850" />
              <rect x={260} y={610 + i * 150} width={220 + (i * 53) % 200} height={22} rx={11} fill="#33427A" /><rect x={260} y={650 + i * 150} width={160 + (i * 37) % 150} height={18} rx={9} fill="#2A3768" /></g>)}
          </g>
          {/* the pull-to-refresh spinner, then the counter */}
          <g transform={`translate(540 ${430 + pull * 0.6}) rotate(${lk * 720})`} opacity={Math.min(1, pull / 60)}>
            <path d="M 0 -34 A 34 34 0 1 1 -29 17" stroke={GOLD} strokeWidth={9} fill="none" strokeLinecap="round" />
          </g>
          {/* Luc's thumb */}
          <g transform={`translate(${830 + Math.sin(lk * 9) * 6} ${980 + pull * 1.6})`}>   {/* to the right: the counter and caption stay clear */}
            <path d="M -70 0 Q -80 -140 0 -150 Q 80 -140 70 0 L 90 420 L -110 420 Z" fill={CAST.luc.skin} />
            <ellipse cx={0} cy={-100} rx={48} ry={40} fill="#F6DCC8" opacity={0.7} />
          </g>
        </svg>
        <div style={{position: 'absolute', left: 0, width: W, top: 660, textAlign: 'center', fontFamily: FONT, fontWeight: 700, fontSize: 76, color: GOLD, textShadow: '0 4px 20px rgba(0,0,0,0.8)'}}>Refresh #{n}</div>
        <Pop words={['Refresh.', 'Refresh.', 'Refresh.']} k={lk} fps={fps} top={150} size={92} gold={[2]} delay={0.05} />
      </AbsoluteFill>
    );
  };

  // LUC: 1:12 AM under the blanket, lit only by the phone; Pin asleep on the pillow, then awake
  const luc = () => {
    const lk = k('luc');
    const awake = lk > len('luc') * 0.5;
    return (
      <AbsoluteFill style={{transform: `scale(${interpolate(lk, [0, len('luc')], [1.12, 1.02], {...clamp, easing: ease})})`, transformOrigin: '430px 1000px'}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Bedroom warm={0} lamp={0} frame={frame} />
          <Bed warm={0} frame={frame} />
          <Person look={CAST.luc} x={430} y={1040} pose="hold" face="tired" frame={frame} />
          <path d="M 180 1130 Q 430 1080 700 1130 L 760 1330 L 140 1330 Z" fill="#3C4F8A" />{/* the blanket */}
          <ellipse cx={430} cy={880} rx={210} ry={170} fill="#9DB8FF" opacity={0.16 + 0.05 * Math.sin(lk * 9)} />
          <Phone x={560} y={1010} w={90} glow={1} rot={-14} />
          <Pin x={760} y={890} size={120} mood={awake ? 'wow' : 'proud'} pose="rest" lean={awake ? 0 : 50} mouth={awake ? mouth : 0} frame={frame} />
          {!awake && [0, 1, 2].map((i) => <text key={i} x={840 + i * 26} y={850 - ((lk * 40 + i * 30) % 90)} fontSize={34 + i * 8} fontWeight={700} fill={SOFT} opacity={0.7} style={{fontFamily: FONT}}>z</text>)}
          <g transform="translate(860 1180)"><rect x={-90} y={-46} width={180} height={92} rx={14} fill="#0A0F20" /><text x={0} y={20} textAnchor="middle" fontSize={48} fontWeight={700} fill={RED} style={{fontFamily: FONT}}>1:12</text></g>
          <ExampleTag name="Luc" x={90} y={1500} o={interpolate(lk, [0.2, 0.5], [0, 1], clamp)} />
        </svg>
      </AbsoluteFill>
    );
  };

  // WALL: a round lands; numbers burst across the whole screen
  const wall = () => {
    const lk = k('wall');
    const burst = interpolate(lk, [0.3, 1.2], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
    const shake = lk > 0.3 && lk < 0.6 ? Math.sin(lk * 110) * 16 : 0;
    return (
      <AbsoluteFill style={{transform: `translate(${shake}px, ${-shake * 0.4}px)`}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#0B1430" />
          {[...Array(90)].map((_, i) => {
            const a = random(`wa${i}`) * Math.PI * 2, d = 80 + random(`wd${i}`) * 900;
            const x = 540 + Math.cos(a) * d * burst, y = 960 + Math.sin(a) * d * burst * 1.4;
            const txt = [String(400 + Math.floor(random(`wn${i}`) * 300)), `${Math.floor(random(`wm${i}`) * 9000).toLocaleString('en-CA')}`, '6:14 AM ET', 'Dec 7', 'CRS'][i % 5];
            return <text key={i} x={x} y={y} textAnchor="middle" fontSize={28 + random(`wf${i}`) * 50} fontWeight={700} fill={i % 7 ? PAPER : GOLD} opacity={0.25 + 0.6 * burst * random(`wo${i}`)} style={{fontFamily: FONT}}>{txt}</text>;
          })}
          <rect width={W} height={H} fill="#fff" opacity={interpolate(lk, [0.3, 0.45], [0.7, 0], clamp)} />
        </svg>
        <Pop words={['A', 'wall', 'of', 'numbers.']} k={lk} fps={fps} top={380} size={104} gold={[1]} delay={0.6} />
      </AbsoluteFill>
    );
  };

  // FIELDS: the round as IRCC lists it; Pin's magnifying glass lights each field with its plain meaning
  const fieldScene = () => {
    const lk = k('fields'), ls = p.lines.filter((l) => l.scene === 'fields');
    const cur = ls.reduce((n, l, i) => (t >= l.start - 0.2 ? i : n), 0);
    const y = (i: number) => 590 + i * 176;
    const glassY = lerp(interpolate(t, [ls[cur]?.start - 0.4, ls[cur]?.start - 0.05], [0, 1], {...clamp, easing: ease}), y(Math.max(0, cur - 1)), y(cur));
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <rect width={W} height={H} fill="#EEF1F7" />
          <rect x={60} y={390} width={960} height={110} rx={20} fill={INK} />
          <text x={540} y={462} textAnchor="middle" fontSize={44} fontWeight={700} fill={PAPER} style={{fontFamily: FONT}}>{round}</text>
          {fields.map((f, i) => {
            const on = i === cur, seen = i <= cur;
            return (<g key={i} opacity={seen ? 1 : 0.35}>
              <rect x={60} y={y(i) - 66} width={880} height={160} rx={20} fill={on ? PAPER : '#E1E6F0'} stroke={on ? GOLD : 'none'} strokeWidth={6} />
              <text x={100} y={y(i) - 10} fontSize={38} fontWeight={700} fill="#45506E" style={{fontFamily: FONT}}>{f.label}</text>
              <text x={100} y={y(i) + 48} fontSize={46} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{f.value}</text>
              {on && <text x={100} y={y(i) + 84} fontSize={30} fill={mix(GOLD, '#000000', 0.25)} style={{fontFamily: FONT}}>{f.means}</text>}
            </g>);
          })}
          <g transform={`translate(890 ${glassY - 10})`}>
            <circle r={66} fill="#FFFFFF" opacity={0.35} stroke={INK} strokeWidth={12} />
            <line x1={48} y1={48} x2={110} y2={110} stroke={INK} strokeWidth={18} strokeLinecap="round" />
          </g>
          <Pin x={920} y={240} size={90} mood="happy" pose="point" lean={-14} mouth={mouth} frame={frame} />
        </svg>
      </AbsoluteFill>
    );
  };

  // COMPARE: the turn; morning light, Luc on a balance: his score on one side, the lowest score invited on the other; then the
  // category door that opens only for people in that category
  const compare = () => {
    const lk = k('compare'), ls = p.lines.filter((l) => l.scene === 'compare');
    const whip = interpolate(lk, [0, 0.3], [1, 0], {...clamp, easing: ease});
    const tilt = interpolate(lk, [0.9, 2.2], [0, 1], {...clamp, easing: Easing.out(Easing.back(1.6))}) * Math.sin(lk * 1.3) * 7;
    const cat = ls.find((l) => l.text.includes('category')), nom = ls.find((l) => l.text.includes('Nominee'));
    const door = cat ? interpolate(t, [cat.start - 0.3, cat.start + 0.6], [0, 1], {...clamp, easing: ease}) : 0;
    const open = cat ? interpolate(t, [cat.end - 1.4, cat.end - 0.6], [0, 1], {...clamp, easing: ease}) : 0;
    const nomOn = nom ? t >= nom.start - 0.2 && t < nom.end : false;
    return (
      <AbsoluteFill style={{transform: `translateX(${whip * -W}px)`, filter: whip > 0.02 ? `blur(${whip * 40}px)` : undefined}}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Bedroom warm={0.75} lamp={0.2} frame={frame} />
          <g opacity={1 - door}>
            {/* the balance */}
            <path d="M 540 1300 L 480 1420 L 600 1420 Z" fill="#5A4636" />
            <g transform={`rotate(${tilt} 540 1290)`}>
              <rect x={110} y={1278} width={860} height={24} rx={12} fill="#7A5C44" />
              <g transform="translate(260 1278)"><rect x={-150} y={-190} width={300} height={190} rx={20} fill={PAPER} />
                <text x={0} y={-120} textAnchor="middle" fontSize={40} fontWeight={700} fill="#45506E" style={{fontFamily: FONT}}>Your</text>
                <text x={0} y={-60} textAnchor="middle" fontSize={56} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>score</text></g>
              <g transform="translate(820 1278)"><rect x={-170} y={-230} width={340} height={230} rx={20} fill={GOLD} />
                <text x={0} y={-160} textAnchor="middle" fontSize={38} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Lowest score</text>
                <text x={0} y={-112} textAnchor="middle" fontSize={38} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>invited</text>
                <text x={0} y={-58} textAnchor="middle" fontSize={30} fill={INK} style={{fontFamily: FONT}}>in rounds you can</text>
                <text x={0} y={-22} textAnchor="middle" fontSize={30} fill={INK} style={{fontFamily: FONT}}>be invited in</text></g>
            </g>
            <Person look={CAST.luc} x={300} y={900} scale={0.62} pose="chin" face="calm" frame={frame} />
            {nomOn && <g><rect x={90} y={400} width={900} height={330} rx={28} fill={PAPER} stroke={GOLD} strokeWidth={6} />
              <text x={540} y={480} textAnchor="middle" fontSize={40} fontWeight={700} fill="#45506E" style={{fontFamily: FONT}}>Round 457 · Provincial Nominee</text>
              <text x={540} y={570} textAnchor="middle" fontSize={64} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Lowest: 688</text>
              <text x={540} y={650} textAnchor="middle" fontSize={36} fill={INK} style={{fontFamily: FONT}}>includes the 600 nomination points</text>
              <text x={540} y={700} textAnchor="middle" fontSize={32} fontWeight={700} fill={mix(GOLD, '#000000', 0.25)} style={{fontFamily: FONT}}>Only your bar with a nomination</text></g>}
          </g>
          <g opacity={door} transform={`translate(0 ${(1 - door) * 80})`}>
            <text x={540} y={500} textAnchor="middle" fontSize={60} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>A category round?</text>
            <rect x={330} y={600} width={420} height={680} rx={14} fill="#4A3A2C" />
            <rect x={350} y={620} width={380} height={660} fill="#FFE3A0" />
            <g transform={`translate(${350 + 380 * open * 0.04} 620) scale(${1 - open * 0.85} 1)`}><rect width={380} height={660} fill="#5B6FA8" stroke="#2B3A63" strokeWidth={5} />
              <circle cx={320} cy={330} r={20} fill={GOLD} /></g>
            <rect x={340} y={540} width={400} height={64} rx={12} fill={PAPER} />
            <text x={540} y={584} textAnchor="middle" fontSize={34} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>Only if you're in it</text>
            <Person look={CAST.luc} x={860} y={1150} scale={0.55} pose={open > 0.5 ? 'up' : 'rest'} face={open > 0.5 ? 'smile' : 'calm'} frame={frame} flip />
          </g>
          <Pin x={130} y={1360} size={110} mood="happy" pose="point" lean={8} mouth={mouth} frame={frame} />
          <ExampleTag name="Luc" x={90} y={1500} />
        </svg>
      </AbsoluteFill>
    );
  };

  // TODO: chapter 3, what to do with a round; one checklist row per line; RECAP: three rows to remember
  const steps = (scene: string, title: string, rows: string[]) => {
    const lk = k(scene), ls = p.lines.filter((l) => l.scene === scene);
    return (
      <AbsoluteFill>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
          <Bedroom warm={0.9} lamp={0.1} frame={frame} />
          <rect x={70} y={400} width={940} height={800} rx={40} fill={PAPER} />
          <text x={540} y={490} textAnchor="middle" fontSize={52} fontWeight={700} fill={INK} style={{fontFamily: FONT}}>{title}</text>
          {rows.map((r, i) => { const at0 = scene === 'recap' ? (ls[0]?.start ?? 0) + i * 1.3 : (ls[i]?.start ?? 1e9);
            const o = interpolate(t, [at0 - 0.2, at0 + 0.3], [0, 1], clamp);
            return <g key={i} opacity={o}><circle cx={150} cy={610 + i * 190} r={40} fill={GOLD} />
              <path d={`M 130 ${610 + i * 190} L 146 ${626 + i * 190} L 172 ${594 + i * 190}`} stroke={INK} strokeWidth={8} fill="none" strokeLinecap="round" />
              <foreignObject x={210} y={565 + i * 190} width={760} height={150}><div style={{fontFamily: FONT, fontSize: 40, fontWeight: 700, color: INK, lineHeight: 1.2}}>{r}</div></foreignObject></g>; })}
          <Person look={CAST.luc} x={860} y={1640} scale={0.5} pose={lk > 1 ? 'up' : 'rest'} face="smile" frame={frame} />
          <Pin x={160} y={1500} size={100} mood="happy" pose="point" lean={8} mouth={mouth} frame={frame} />
          <ExampleTag name="Luc" x={90} y={1640} />
        </svg>
      </AbsoluteFill>
    );
  };

  const end = p.duration - t;
  return (
    <AbsoluteFill style={{background: INK, fontFamily: FONT, overflow: 'hidden'}}>
      {at('hook') && hook()}
      {at('luc') && luc()}
      {at('wall') && wall()}
      {at('fields') && fieldScene()}
      {at('compare') && compare()}
      {at('todo') && steps('todo', 'What to do with it', ['Find the programs and categories you qualify for', 'At or above the lowest score? Check your account', 'Below it? The gap is the points you need'])}
      {at('recap') && steps('recap', 'Remember this', ['Read the lowest score invited', 'Check it is a round you qualify for', 'Compare, instead of refreshing'])}
      {at('ask') && <AskScene k={k('ask')} frame={frame} fps={fps} text="How many times did you refresh last round?" sub="Be honest, in the comments" mouth={mouth} />}
      {at('outro') && <Outro k={k('outro')} end={end} frame={frame} fps={fps} mouth={mouth} follow="Put the phone down. Follow, and we post every round for you." legal={p.legal} />}
      {(() => { const ch = at('fields') ? '1. Read a round' : at('compare') ? '2. Is it your bar?' : at('todo') ? '3. What to do with it' : null;
        return ch && <div style={{position: 'absolute', left: 0, width: W, top: 230, display: 'flex', justifyContent: 'center'}}>
          <div style={{background: 'rgba(10,16,48,0.88)', border: `4px solid ${GOLD}`, borderRadius: 40, padding: '10px 32px', fontFamily: FONT, fontWeight: 700, fontSize: 42, color: PAPER}}>{ch}</div></div>; })()}
      {!at('outro') && !at('hook') && !at('fields') && !at('compare') && !at('todo') && <BrandBug />}
      {!at('outro') && !at('ask') && t > 0.4 && <Captions caps={p.captions} t={t} fps={fps} top={at('fields') ? 1420 : at('compare') ? 1560 : at('todo') || at('recap') ? 1290 : at('hook') ? 1400 : 1340} />}
    </AbsoluteFill>
  );
};

const sp = (a: number, b: number) => ({start: a, end: b});
export const refreshSample: EpProps = {duration: 7, scenes: {hook: sp(0, 1), luc: sp(1, 2), wall: sp(2, 3), fields: sp(3, 4), compare: sp(4, 5), ask: sp(5, 6), outro: sp(6, 7)},
  mouth: [], captions: [], speaking: [], lines: [], legal: ['Not immigration advice']};
