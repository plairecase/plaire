import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {effects, palette, TEXT_LEFT, TEXT_RIGHT} from '../brand';
import {VAR_FAMILY} from '../fonts';
import {appleSpring, ease} from '../motion';
import type {MotionSpec, TextScreen} from '../types';
import {colorOf, glowOf, shadowOf} from './Hook';
import {parts, Shade} from './Shade';

/** Apple-style motion текста сценария (docs/apple-motion.md §3). Слова не меняются — только анимируются.
 *  Времена (вход, посадка на долю, акцент, выход) считает planner/motion.py; здесь только рисуем.
 *  Хук (вход settle) виден целиком на кадре 0 и стоит.
 *  Надпись не ездит: появляется на своём месте и там же гаснет (владелец 23.12: «Я не хочу чтобы он поднимался»,
 *  «Мне не нравится как текст уходит вниз, пусть он будет на одной высоте»). */

const DOT_F = 4;                  // точка развязки встаёт за столько кадров до щелчка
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
  const px = s.size ?? 92;
  return {weight: 600, plate: false, style: {left: TEXT_LEFT, width: TEXT_RIGHT - TEXT_LEFT, fontSize: px,
    lineHeight: `${Math.round((px * 104) / 92)}px`, letterSpacing: '-0.03em'}};
};

const GAP = 0.22;                 // просвет между словами, em
/** Доля пути акцента, которая приходится на это слово, и стоит ли пара рядом в одной строке. */
type Share = {from: number; to: number; joined: boolean};
/** «condom case» — одно название: черта, цвет и маркер проходят оба слова одним движением, а не двумя рядом (26.12). */
const shareOf = (m: MotionSpec, i: number, row: string[], wi: number): Share | null => {
  const a = m.accent;
  if (!a || a.pair === undefined || (i !== a.word && i !== a.pair)) return null;
  const first = i === a.word, mate = row[first ? wi + 1 : wi - 1];
  if (mate === undefined) return null;                      // пара разошлась по строкам — у каждого слова свой акцент
  const [w1, w2] = first ? [row[wi], mate] : [mate, row[wi]];
  const cut = (w1.length + 0.4) / (w1.length + 0.4 + w2.length);
  return first ? {from: 0, to: cut, joined: true} : {from: cut, to: 1, joined: true};
};

const Accent: React.FC<{m: MotionSpec; frame: number; fps: number; children: React.ReactNode; base: number;
  dark: boolean; color: string; word: string; share?: Share | null}> = ({m, frame, fps, children, base, dark, color, word, share}) => {
  const a = m.accent!;
  const p = a.preset;
  const part = (q: number) => (share ? Math.max(0, Math.min(1, (q - share.from) / (share.to - share.from))) : q);
  const head = share?.joined && share.from === 0, tail = share?.joined && share.from > 0;   // начало и конец общей черты
  const accentColor = dark ? palette.cognac : palette.tan;   // cognac на светлом, tan на тёмном
  if (p === 'scale_punch') {
    const sp = frame < a.start ? 0 : appleSpring({frame, fps, preset: 'snappy', delay: a.start});
    // 1.06, не 1.12: длинное слово при 1.12 съедало пробелы с обеих сторон («Hiddenmagneticclosure», 03.12)
    const sc = frame < a.start ? 1 : 1.06 - 0.06 * sp;
    // слово раздвигает соседей на свой прирост (≈ 0.55em на букву) — пробелы не съедаются
    const pad = ((sc - 1) / 2) * 0.55 * word.length;
    return <span style={{display: 'inline-block', transform: `scale(${sc})`, transformOrigin: '50% 70%',
      margin: `0 ${pad.toFixed(3)}em`}}>{children}</span>;
  }
  if (p === 'highlight_box') {
    // TikTok-маркер (владелец 04.12: «на текст больше анимации»): плашка цвета коньяк прорисовывается под словом
    // слева направо, слово на ней — белое. На кадре 0 хука плашки ещё нет (появляется через 0.2–0.3 с)
    const q = part(prog(frame, a.start, a.land, 'enter'));
    return (
      <span style={{position: 'relative', display: 'inline-block', isolation: 'isolate'}}>
        {q > 0 ? <span aria-hidden style={{position: 'absolute', left: tail ? '-0.01em' : '-0.12em', right: head ? `-${GAP}em` : '-0.12em',
          top: '0.06em', bottom: '-0.02em', background: palette.cognac, zIndex: -1,
          borderRadius: head ? '0.14em 0 0 0.14em' : tail ? '0 0.14em 0.14em 0' : '0.14em',
          transform: `scaleX(${q.toFixed(4)})`, transformOrigin: '0 50%'}} /> : null}
        <span style={{color: q > 0.35 ? '#ffffff' : undefined, textShadow: q > 0.35 ? 'none' : undefined}}>{children}</span>
      </span>
    );
  }
  if (p === 'underline_draw') {
    // черта — под самим словом, без запятой и точки; у слова с хвостами («y», «g», «p») — ниже хвостов: в ролике на
    // 1 января она шла сквозь хвост и запятую в «year,». Ширину даёт прозрачная копия слова без знака
    const q = part(prog(frame, a.start, a.land, 'enter'));
    const bare = word.replace(/[.,!?;:…]+$/, '');
    return (
      <span style={{position: 'relative', display: 'inline-block'}}>
        {children}
        <span aria-hidden style={{position: 'absolute', left: 0, top: 0, whiteSpace: 'nowrap', color: 'transparent', textShadow: 'none'}}>
          {bare}
          <span style={{position: 'absolute', left: 0, right: head ? `-${GAP + 0.01}em` : 0, bottom: /[gjpqy]/.test(bare) ? '-0.09em' : '0.06em',
            height: `max(${effects.hairline_px}px, 0.045em)`, borderRadius: 1, background: color, transform: `scaleX(${q})`, transformOrigin: '0 50%'}} />
        </span>
      </span>
    );
  }
  if (p === 'color_sweep') {
    // слово перекрашивается слева направо: копия цветом акцента поверх, открывается маской.
    // (не background-clip: text — он не красит буквы с собственным transform)
    const q = part(prog(frame, a.start, a.land, 'move')) * 100;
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
  const lines = s.text.split(' / ');
  const nWords = lines.reduce((k, l) => k + l.split(' ').filter(Boolean).length, 0);
  const e = m.enter;
  const ef = e.frames;
  // владелец 17.12 (вечер): «убери тряску текста» — после посадки надпись стоит неподвижно. Толчок в такт (pulse),
  // дрейф и микро-масштаб за показ убраны: сдвиг и масштаб на доли пикселя за кадр перерисовывали буквы каждый кадр
  // и читались как дрожание. Меняются только прозрачность, резкость и цвет — место и размер надписи никогда
  let blockOpacity = 1;
  // разрядка «сходится»: строка растянута по ширине (scaleX, пробелы растут вместе со словами), без letter-spacing —
  // иначе строка на входе шире блока и переносится в 3 строки поверх чехла (ролик 03.12). До входа текста нет.
  let trackX = 1;
  if (e.preset === 'tracking_settle') {
    const q = prog(frame, e.start, e.land, 'enter');
    trackX = 1 + 0.12 * (1 - q);
    blockOpacity *= frame < e.start ? 0 : 0.6 + 0.4 * q;
  }

  // уход — там же, где стояла: гаснет в расфокус
  const x = m.exit;
  const out = x?.preset ? prog(frame, x.start, x.end, 'exit') : 0;
  blockOpacity *= 1 - out;
  const blockBlur = 8 * out;

  // вход по словам: последнее слово садится ровно на долю (e.land), остальные раньше на stagger
  let k = 0;
  const ready = e.ready ?? e.land;                           // слова стоят; точка развязки ждёт щелчка (e.land)
  const wordStart = (i: number) => Math.max(0, ready - ef - (nWords - 1 - i) * m.stagger);
  const renderWord = (w: string, i: number, row: string[] = [w], wi = 0) => {
    let node: React.ReactNode = w;
    let st: React.CSSProperties = {display: 'inline-block'};
    const t0 = wordStart(i);
    if (e.preset === 'blur_in' || e.preset === 'click_in') {
      // слово проявляется из расфокуса там, где будет стоять
      const p = prog(frame, t0, t0 + ef, 'enter');
      st = {...st, opacity: p, filter: p < 0.99 ? `blur(${((1 - p) * 12).toFixed(1)}px)` : undefined};
      if (e.dot && i === nWords - 1) {
        // последний знак развязки — ровно на щелчок, на своём месте. Точка садится из крупной в обычную; крупный «?» выше
        // всей строки и выглядел ошибкой (превью на 28.12) — он, как и слова, проявляется из расфокуса
        const q = prog(frame, e.land - DOT_F, e.land, 'exit');
        const last = w.slice(-1);
        const come: React.CSSProperties = last === '.'
          ? {opacity: Math.min(1, q * 3), transform: `scale(${(2.4 - 1.4 * q).toFixed(3)})`, transformOrigin: '50% 80%'}
          : {opacity: q, filter: q < 0.99 ? `blur(${((1 - q) * 12).toFixed(1)}px)` : undefined};
        node = <>{w.slice(0, -1)}<span style={{display: 'inline-block', ...come}}>{last}</span></>;
      }
    } else if (e.preset === 'pop_in') {
      // слова выпрыгивают по очереди: 0.5 → 1 на пружине magnet (лёгкий перелёт ≤ 3 %)
      const p = frame < t0 ? 0 : appleSpring({frame, fps, preset: e.spring ?? 'magnet', delay: t0});
      st = {...st, opacity: Math.min(1, p * 3), transform: `scale(${(0.5 + 0.5 * p).toFixed(4)})`, transformOrigin: '50% 60%'};
    } else if (e.preset === 'slam_in') {
      // рекламный «удар»: слово влетает с 1.4× и размытием (1.7× выходил за безопасную зону), садится на долю на пружине snappy
      const p = frame < t0 ? 0 : appleSpring({frame, fps, preset: e.spring ?? 'snappy', delay: t0});
      st = {...st, opacity: Math.min(1, p * 2.5), transform: `scale(${(1.4 - 0.4 * p).toFixed(4)})`,
        transformOrigin: '50% 60%', filter: p < 0.97 ? `blur(${((1 - p) * 10).toFixed(1)}px)` : undefined};
    } else if (e.preset === 'word_cascade') {
      const p = frame < t0 ? 0 : appleSpring({frame, fps, preset: e.spring ?? 'snappy', delay: t0});
      st = {...st, opacity: Math.min(1, p)};
    }
    const isAccent = m.accent && (m.accent.word === i || m.accent.pair === i);
    const inner = isAccent
      ? <Accent m={m} frame={frame} fps={fps} base={L.weight} dark={dark} color={color} word={w} share={shareOf(m, i, row, wi)}>{node}</Accent>
      : node;
    return <span style={st}>{inner}</span>;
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
          {parts(ln).map((part, gi, all) => (
            <span key={gi} style={all.length > 1 ? {display: 'inline-block', whiteSpace: 'nowrap'} : undefined}>
              {part.split(' ').filter(Boolean).map((w, wi, row) => {
                const i = k++;
                return <span key={wi} style={{marginRight: `${GAP}em`, display: 'inline-block'}}>{renderWord(w, i, row, wi)}</span>;
              })}
            </span>
          ))}
        </div>
        {wipeLine}
        </div>
      </div>
    );
  });

  const inP = e.preset === 'settle' ? 1 : prog(frame, e.start, ready, 'enter');
  const shown = (i: number) => (e.preset === 'blur_in' || e.preset === 'click_in'
    ? prog(frame, wordStart(i), wordStart(i) + ef, 'enter') : inP);
  const top = s.top ?? 300;
  const fontFamily = `'${VAR_FAMILY}', sans-serif`;
  return (
    <>
      {s.scrim && !L.plate ? (
        <Shade lines={lines} style={{top, fontFamily, fontWeight: L.weight, ...L.style}} alpha={s.scrimAlpha}
          opacity={blockOpacity} shown={shown} />
      ) : null}
      <div style={{position: 'absolute', top, fontFamily, fontWeight: L.weight,
        color: L.plate ? palette.on_photo : color, textShadow: L.plate ? undefined : s.glow ? glowOf(s.glow) : shadowOf(s.color ?? 'white'),
        textWrap: 'balance', ...L.style, opacity: blockOpacity, filter: blockBlur > 0.2 ? `blur(${blockBlur.toFixed(1)}px)` : undefined}}>
        {body}
      </div>
    </>
  );
};
