import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {effects, palette, TEXT_LEFT, TEXT_RIGHT, scrimBackground} from '../brand';
import {VAR_FAMILY} from '../fonts';
import {appleSpring, ease} from '../motion';
import type {MotionSpec, TextScreen} from '../types';
import {colorOf, glowOf, shadowOf} from './Hook';
import {inFlight, isFlight, Letters, useHomes} from './Letters';

/** Apple-style motion текста сценария (docs/apple-motion.md §3). Слова не меняются — только анимируются.
 *  Времена (вход, посадка на долю, акцент, выход) считает planner/motion.py; здесь только рисуем.
 *  Хук (вход settle) виден целиком на кадре 0: без прозрачности и размытия. */

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const prog = (f: number, a: number, b: number, curve: 'enter' | 'exit' | 'move' | 'settle') =>
  b <= a ? (f >= b ? 1 : 0) : interpolate(f, [a, b], [0, 1], {...clamp, easing: ease(curve)});

type Look = {style: React.CSSProperties; weight: number; plate: boolean};

const look = (s: TextScreen): Look => {
  const layout = s.layout ?? 'L1';
  if (layout === 'L3') return {weight: 600, plate: false, style: {left: TEXT_LEFT, width: TEXT_RIGHT - TEXT_LEFT,
    textAlign: 'center', fontSize: 70, lineHeight: '84px', letterSpacing: '-0.015em'}};
  if (layout === 'L4') return {weight: 600, plate: true, style: {left: TEXT_LEFT, maxWidth: TEXT_RIGHT - TEXT_LEFT,
    fontSize: 76, lineHeight: '96px', letterSpacing: '-0.02em', background: 'rgba(29,29,27,0.85)',
    padding: '24px 34px', borderRadius: 18}};
  if (layout === 'L2') return {weight: 700, plate: false, style: {left: 60, right: 60, textAlign: 'center',
    fontSize: s.text.length > 9 ? 140 : 190, lineHeight: '190px', letterSpacing: '-0.04em'}};
  return {weight: 600, plate: false, style: {left: TEXT_LEFT, width: TEXT_RIGHT - TEXT_LEFT, fontSize: 92,
    lineHeight: '104px', letterSpacing: '-0.03em'}};
};

const Accent: React.FC<{m: MotionSpec; frame: number; fps: number; children: React.ReactNode; base: number;
  dark: boolean; color: string; len?: number}> = ({m, frame, fps, children, base, dark, color, len = 6}) => {
  const a = m.accent!;
  const p = a.preset;
  const accentColor = dark ? palette.cognac : palette.tan;   // cognac на светлом, tan на тёмном
  if (p === 'scale_punch') {
    const sp = frame < a.start ? 0 : appleSpring({frame, fps, preset: 'snappy', delay: a.start});
    // 1.06, не 1.12: длинное слово при 1.12 съедало пробелы с обеих сторон («Hiddenmagneticclosure», 03.12)
    const sc = frame < a.start ? 1 : 1.06 - 0.06 * sp;
    // слово раздвигает соседей на свой прирост (≈ 0.55em на букву) — пробелы не съедаются
    const pad = ((sc - 1) / 2) * 0.55 * len;
    return <span style={{display: 'inline-block', transform: `scale(${sc})`, transformOrigin: '50% 70%',
      margin: `0 ${pad.toFixed(3)}em`}}>{children}</span>;
  }
  if (p === 'highlight_box') {
    // TikTok-маркер (владелец 04.12: «на текст больше анимации»): плашка цвета коньяк прорисовывается под словом
    // слева направо, слово на ней — белое. На кадре 0 хука плашки ещё нет (появляется через 0.2–0.3 с)
    const q = prog(frame, a.start, a.land, 'enter');
    return (
      <span style={{position: 'relative', display: 'inline-block', isolation: 'isolate'}}>
        {q > 0 ? <span aria-hidden style={{position: 'absolute', left: '-0.12em', right: '-0.12em', top: '0.06em',
          bottom: '-0.02em', borderRadius: '0.14em', background: palette.cognac, zIndex: -1,
          transform: `scaleX(${q.toFixed(4)})`, transformOrigin: '0 50%'}} /> : null}
        <span style={{color: q > 0.35 ? '#ffffff' : undefined, textShadow: q > 0.35 ? 'none' : undefined}}>{children}</span>
      </span>
    );
  }
  if (p === 'underline_draw') {
    const q = prog(frame, a.start, a.land, 'enter');
    return (
      <span style={{position: 'relative', display: 'inline-block'}}>
        {children}
        <span style={{position: 'absolute', left: 0, right: 0, bottom: '0.06em', height: effects.hairline_px, borderRadius: 1,
          background: color, transform: `scaleX(${q})`, transformOrigin: '0 50%'}} />
      </span>
    );
  }
  if (p === 'color_sweep') {
    // слово перекрашивается слева направо: копия цветом акцента поверх, открывается маской.
    // (не background-clip: text — он не красит буквы с собственным transform, напр. в letter_rise)
    const q = prog(frame, a.start, a.land, 'move') * 100;
    return (
      <span style={{position: 'relative', display: 'inline-block'}}>
        {children}
        {q > 0 ? (
          <span aria-hidden style={{position: 'absolute', left: 0, top: 0, color: accentColor, textShadow: 'none',
            whiteSpace: 'nowrap', clipPath: `inset(-0.3em ${(100 - q).toFixed(2)}% -0.3em 0)`,
            filter: dark ? undefined : 'drop-shadow(0 2px 8px rgba(0,0,0,0.45))'}}>{children}</span>
        ) : null}
      </span>
    );
  }
  if (p === 'weight_pulse') {
    // вес base → base+200 → base+100 (амплитуда из §3.1, от веса фразы — акцентное слово остаётся плотнее)
    const sp = frame < a.start ? 0 : appleSpring({frame, fps, preset: 'smooth', delay: a.start});
    const up = Math.sin(Math.PI * Math.min(1, sp) * 0.5);
    const w = base + 200 * up - 100 * Math.max(0, sp - 0.5) * 2;
    return <span style={{fontVariationSettings: `'wght' ${Math.round(w)}`}}>{children}</span>;
  }
  if (p === 'width_morph') {
    // «узкое сжимается»: ширина 125 → 75 на пружине smooth
    const sp = frame < a.start ? 0 : appleSpring({frame, fps, preset: 'smooth', delay: a.start});
    return <span style={{fontVariationSettings: `'wght' ${base}, 'wdth' ${(125 - 50 * sp).toFixed(1)}`}}>{children}</span>;
  }
  return <>{children}</>;
};

export const MotionText: React.FC<{s: TextScreen}> = ({s}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const m = s.motion!;
  const L = look(s);
  const color = colorOf(s.color ?? 'white');
  const dark = (s.color ?? 'white') === 'ink' && !L.plate;
  const total = s.durationInFrames;
  const lines = s.text.split(' / ');
  const nWords = lines.reduce((k, l) => k + l.split(' ').filter(Boolean).length, 0);
  const e = m.enter;
  const ef = e.frames;
  // буквы вылетают из чехла, уходят в него, точка ложится на щелчок (Letters): места букв — из этой же вёрстки
  const flight = isFlight(m);
  const {ref: homesRef, homes} = useHomes(flight, `${s.text}|${s.layout ?? 'L1'}`);
  const flying = flight && inFlight(m, frame);

  // владелец 17.12 (вечер): «убери тряску текста» — после посадки надпись стоит неподвижно. Толчок в такт (pulse),
  // дрейф и микро-масштаб за показ убраны: сдвиг и масштаб на доли пикселя за кадр перерисовывали буквы каждый кадр
  // и читались как дрожание. Движение текста — только вход, акцент и выход
  const driftPx = 0;
  let blockScale = 1;
  let blockOpacity = 1;
  let blockBlur = 0;
  let blockY = 0;

  if (e.preset === 'settle') {
    // хук: уже на месте с кадра 0, посадка 1.02 → 1.00 (без прозрачности и размытия)
    blockScale *= 1.02 - 0.02 * appleSpring({frame, fps, preset: 'smooth'});
  }
  // разрядка «сходится»: строка растянута по ширине (scaleX, пробелы растут вместе со словами), без letter-spacing —
  // иначе строка на входе шире блока и переносится в 3 строки поверх чехла (ролик 03.12). До входа текста нет.
  let trackX = 1;
  if (e.preset === 'tracking_settle') {
    const q = prog(frame, e.start, e.land, 'enter');
    trackX = 1 + 0.12 * (1 - q);
    blockOpacity *= frame < e.start ? 0 : 0.6 + 0.4 * q;
  }

  // выход
  const x = m.exit;
  let split = 0;
  if (x?.preset) {
    const r = prog(frame, x.start, x.end, x.preset === 'split_reveal' ? 'move' : 'exit');
    if (x.preset === 'blur_out_up') {
      blockOpacity *= 1 - r;
      blockY -= 16 * r;
      blockBlur = Math.max(blockBlur, 8 * r);
    } else if (x.preset === 'depth_push') {
      blockOpacity *= 1 - r;
      blockScale *= 1 - 0.15 * r;
      blockBlur = Math.max(blockBlur, 8 * r);
    } else if (x.preset === 'split_reveal') {
      split = r;
    }
  }

  // вход по словам: последнее слово садится ровно на долю (e.land), остальные раньше на stagger
  let k = 0;
  const wordStart = (i: number) => Math.max(0, e.land - ef - (nWords - 1 - i) * m.stagger);
  const renderWord = (w: string, i: number) => {
    let node: React.ReactNode = w;
    let st: React.CSSProperties = {display: 'inline-block'};
    let wrapMask = false;
    const t0 = wordStart(i);
    if (e.preset === 'blur_rise') {
      const p = prog(frame, t0, t0 + ef, 'enter');
      st = {...st, opacity: p, transform: `translateY(${(1 - p) * 24}px)`,
        filter: p < 0.99 ? `blur(${((1 - p) * 12).toFixed(1)}px)` : undefined};
    } else if (e.preset === 'mask_up') {
      const p = prog(frame, t0, t0 + ef, 'enter');
      st = {...st, transform: `translateY(${(1 - p) * 110}%)`};
      wrapMask = true;
    } else if (e.preset === 'pop_in') {
      // слова выпрыгивают по очереди: 0.5 → 1 на пружине magnet (лёгкий перелёт ≤ 3 %) и подъём на 30 px
      const p = frame < t0 ? 0 : appleSpring({frame, fps, preset: e.spring ?? 'magnet', delay: t0});
      st = {...st, opacity: Math.min(1, p * 3), transform: `translateY(${((1 - p) * 30).toFixed(1)}px) scale(${(0.5 + 0.5 * p).toFixed(4)})`,
        transformOrigin: '50% 80%'};
    } else if (e.preset === 'slam_in') {
      // рекламный «удар»: слово влетает с 1.4× и размытием (1.7× выходил за безопасную зону), садится на долю на пружине snappy
      const p = frame < t0 ? 0 : appleSpring({frame, fps, preset: e.spring ?? 'snappy', delay: t0});
      st = {...st, opacity: Math.min(1, p * 2.5), transform: `scale(${(1.4 - 0.4 * p).toFixed(4)})`,
        transformOrigin: '50% 60%', filter: p < 0.97 ? `blur(${((1 - p) * 10).toFixed(1)}px)` : undefined};
    } else if (e.preset === 'word_cascade') {
      const p = frame < t0 ? 0 : appleSpring({frame, fps, preset: e.spring ?? 'snappy', delay: t0});
      st = {...st, opacity: Math.min(1, p * 2), transform: `translateY(${-(1 - p) * 20}px)`};
    } else if (e.preset === 'letter_rise') {
      const step = Math.max(0.5, (18 / 1000) * fps);
      const base0 = Math.max(0, e.land - ef - (s.text.length - 1) * step);
      node = w.split('').map((ch, j) => {
        const c0 = base0 + (i * 4 + j) * step;
        const p = prog(frame, c0, c0 + ef, 'enter');
        return <span key={j} style={{display: 'inline-block', transform: `translateY(${(1 - p) * 110}%)`}}>{ch}</span>;
      });
      wrapMask = true;
    }
    const isAccent = m.accent && m.accent.word === i;
    const inner = isAccent
      ? <Accent m={m} frame={frame} fps={fps} base={L.weight} dark={dark} color={color} len={w.length}>{node}</Accent>
      : node;
    const el = <span style={st}>{inner}</span>;
    return wrapMask
      ? <span style={{display: 'inline-block', overflow: 'hidden', verticalAlign: 'top', paddingBottom: '0.12em',
          marginBottom: '-0.12em'}}>{el}</span>
      : el;
  };

  const body = lines.map((ln, li) => {
    let lineClip: React.CSSProperties = {};
    let wipeLine: React.ReactNode = null;
    if (e.preset === 'line_wipe') {
      const t0 = Math.max(0, e.land - ef - (lines.length - 1 - li) * m.stagger * 2);
      const p = prog(frame, t0, t0 + ef, 'move');
      lineClip = {clipPath: `inset(-0.2em ${((1 - p) * 100).toFixed(2)}% -0.2em 0)`};
      wipeLine = p > 0 && p < 1
        ? <span style={{position: 'absolute', top: '10%', bottom: '10%', width: effects.hairline_px, left: `${p * 100}%`, background: color,
            opacity: 0.9}} />
        : null;
    }
    return (
      <div key={li}>
        <div style={{position: 'relative', display: 'inline-block',
          ...(trackX > 1.0005 ? {transform: `scaleX(${trackX.toFixed(4)})`,
            transformOrigin: L.style.textAlign === 'center' ? '50% 50%' : '0% 50%'} : {})}}>
        <div style={lineClip}>
          {/* части фразы между « · » не рвутся («€19 · No / code needed» → «€19 · / No code needed») */}
          {(ln.includes(' · ') ? ln.split(/(?<= ·) /) : [ln]).map((part, gi, parts) => (
            <span key={gi} style={parts.length > 1 ? {display: 'inline-block', whiteSpace: 'nowrap'} : undefined}>
              {part.split(' ').filter(Boolean).map((w, wi) => {
                const i = k++;
                return <span key={wi} style={{marginRight: '0.22em', display: 'inline-block'}}>{renderWord(w, i)}</span>;
              })}
            </span>
          ))}
        </div>
        {wipeLine}
        </div>
      </div>
    );
  });

  // те же строки без анимации: у контурного эха и для замера мест букв
  let kw = 0;
  const plain = lines.map((ln, li) => (
    <div key={li}>
      <div style={{position: 'relative', display: 'inline-block'}}>
        {(ln.includes(' · ') ? ln.split(/(?<= ·) /) : [ln]).map((part, gi, parts) => (
          <span key={gi} style={parts.length > 1 ? {display: 'inline-block', whiteSpace: 'nowrap'} : undefined}>
            {part.split(' ').filter(Boolean).map((w, wi) => (
              <span key={wi} data-w={kw++} style={{marginRight: '0.22em', display: 'inline-block'}}>{w}</span>
            ))}
          </span>
        ))}
      </div>
    </div>
  ));

  const block = (clip?: string, dy = 0, over: React.CSSProperties = {}, sc = 1, content: React.ReactNode = body) => (
    <div style={{position: 'absolute', top: s.top ?? 300, fontFamily: `'${VAR_FAMILY}', sans-serif`, fontWeight: L.weight,
      color: L.plate ? palette.on_photo : color, textShadow: L.plate ? undefined : s.glow ? glowOf(s.glow) : shadowOf(s.color ?? 'white'),
      textWrap: 'balance', ...L.style, letterSpacing: L.style.letterSpacing,
      opacity: blockOpacity * (split ? 1 - split : 1),
      transform: `translate(${driftPx.toFixed(2)}px, ${(blockY + dy).toFixed(2)}px) scale(${(blockScale * sc).toFixed(4)})`,
      transformOrigin: L.style.textAlign === 'center' ? '50% 50%' : '0% 50%',
      filter: blockBlur > 0.2 ? `blur(${blockBlur.toFixed(1)}px)` : undefined,
      clipPath: clip, ...over}}>
      {content}
    </div>
  );

  // контурное эхо (кинетическая типографика референсов): два контура той же надписи расходятся от неё и гаснут.
  // Только контур (без заливки) — чехол под ним виден; слова те же
  const ec = m.echo;
  const echoes = ec && frame >= ec.at && frame < ec.at + ec.frames && !L.plate ? [-1, 1].map((dir, j) => {
    // контуры расходятся вверх и вниз от надписи (стопка контурного текста из референса) и гаснут
    const q = prog(frame, ec.at + 0.15 * j * ec.frames, ec.at + ec.frames, 'enter');
    if (q <= 0 || q >= 1) return null;
    return <React.Fragment key={`echo${j}`}>{block(undefined, dir * (18 + 110 * q), {color: 'transparent', textShadow: 'none',
      WebkitTextStroke: `3px ${L.plate ? palette.on_photo : color}`, opacity: 0.8 * (1 - q) * blockOpacity}, 1, plain)}</React.Fragment>;
  }) : null;

  // мягкая тень сверху на пёстром/светлом фоне под белым текстом (как в ScriptText; только apple)
  const gone = x?.preset === 'into_case' ? prog(frame, x.start, x.end, 'move') : 0;
  const inP = (e.preset === 'settle' ? 1 : prog(frame, e.start, e.land, 'enter')) * (1 - gone);
  const top = s.top ?? 300;
  const scrim = s.scrim && !L.plate && m.style === 'apple' ? (
    <div style={{position: 'absolute', left: 0, right: 0, top: Math.max(0, top - 160), height: 560,
      opacity: 0.9 * inP * blockOpacity * (1 - split),
      background: scrimBackground(s.scrimAlpha)}} />
  ) : null;

  if (split > 0) {
    // split_reveal: строка «разрезается» по горизонтали, половины уходят вверх и вниз
    return <>{scrim}{block('inset(0 0 50% 0)', -60 * split)}{block('inset(50% 0 0 0)', 60 * split)}</>;
  }
  if (flight) {
    const left = Number(L.style.left ?? TEXT_LEFT);
    const swept = m.accent?.preset === 'color_sweep' && frame >= m.accent.land ? m.accent.word : -1;
    const tint = dark ? palette.cognac : palette.tan;
    return (
      <>
        {scrim}
        <div ref={homesRef} aria-hidden style={{position: 'absolute', visibility: 'hidden', top: s.top ?? 300,
          fontFamily: `'${VAR_FAMILY}', sans-serif`, fontWeight: L.weight, textWrap: 'balance', ...L.style}}>{plain}</div>
        {flying
          ? homes && block(undefined, 0, {height: 0}, 1, <Letters homes={homes} m={m} frame={frame} fps={fps} left={left}
            top={s.top ?? 300} colorOf={(h) => (h.word === swept ? tint : undefined)} />)
          : block()}
      </>
    );
  }
  return <>{scrim}{echoes}{block()}</>;
};
