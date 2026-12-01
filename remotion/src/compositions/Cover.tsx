import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {FONT, palette} from '../brand';

/** Обложка TikTok (инструкция владельца «plaire-tiktok-covers v2», 01.12.2026). Холст 1080×1920.
 *  Безопасные зоны: текст x 120–960, y 270–1248; ниже y 840 — до x 780; нижние 672 px без текста.
 *  Чехол — настоящее вырезанное фото (PNG с прозрачностью), мягкая тень снизу. Линии 2 px, прямые углы. */
export type CoverTemplate = 'statement' | 'loop' | 'objection';
export type Part = {t: string; accent?: boolean};
export type CoverProps = {
  template: CoverTemplate;
  eyebrow: string;
  headline: Part[][];         // строки из частей; акцентная часть — одна на обложку
  cutout: string;             // covers/<name>.png — вырезанный чехол
  cutoutAspect: number;       // ширина / высота выреза
  callout?: {num: string; label: string};       // statement: «01 / Holds 2»
  list?: string[];            // objection: 3 строки-ответа
  price?: string;             // objection: «€29»
  site?: string;              // objection: «PLAIRE.EU»
  fine?: string;              // objection: «Free EU shipping»
  word?: Part[];              // loop: одно слово («Click.»)
};

const EYEBROW: React.CSSProperties = {fontFamily: FONT, fontWeight: 500, fontSize: 26, letterSpacing: '0.3em',
  textTransform: 'uppercase', color: palette.ink_muted, lineHeight: '32px', whiteSpace: 'nowrap'};

const Headline: React.FC<{lines: Part[][]; size: number; weight?: number}> = ({lines, size, weight = 300}) => (
  <div style={{fontFamily: FONT, fontWeight: weight, fontSize: size, lineHeight: 1.02, letterSpacing: '-0.035em',
    color: palette.ink}}>
    {lines.map((ln, i) => (
      <div key={i} style={{whiteSpace: 'nowrap'}}>
        {ln.map((p, j) => (
          <span key={j} style={p.accent ? {color: palette.cognac, fontWeight: 500} : undefined}>{p.t}</span>
        ))}
      </div>
    ))}
  </div>
);

/** Вырезанный чехол: центр (cx, cy), ширина w, поворот rot; мягкая тень снизу. */
const Product: React.FC<{src: string; aspect: number; cx: number; cy: number; w: number; rot?: number}> = (
  {src, aspect, cx, cy, w, rot = 0}) => {
  const h = w / Math.max(0.2, aspect);
  return (
    <>
      <div style={{position: 'absolute', left: cx - w * 0.42, top: cy + h * 0.44, width: w * 0.84, height: h * 0.12,
        borderRadius: '50%', background: 'rgba(18,18,18,0.28)', filter: 'blur(22px)'}} />
      <Img src={staticFile(src)} style={{position: 'absolute', left: cx - w / 2, top: cy - h / 2, width: w, height: h,
        transform: `rotate(${rot}deg)`, filter: 'drop-shadow(0 18px 22px rgba(18,18,18,0.18))'}} />
    </>
  );
};

export const Cover: React.FC<CoverProps> = (p) => {
  if (p.template === 'loop') {
    // 5. LOOP: полная симметрия по x 540; чехол по центру без поворота; одно слово; круг-индикатор
    return (
      <AbsoluteFill style={{background: palette.paper}}>
        <div style={{...EYEBROW, position: 'absolute', top: 300, width: '100%', textAlign: 'center'}}>{p.eyebrow}</div>
        <Product src={p.cutout} aspect={p.cutoutAspect} cx={540} cy={820} w={460} />
        <div style={{position: 'absolute', top: 1124, width: '100%', textAlign: 'center', fontFamily: FONT,
          fontWeight: 300, fontSize: 110, lineHeight: 1.02, letterSpacing: '-0.035em', color: palette.ink}}>
          {(p.word ?? [{t: 'Click.', accent: true}]).map((w, i) => (
            <span key={i} style={w.accent ? {color: palette.cognac, fontWeight: 500} : undefined}>{w.t}</span>
          ))}
        </div>
        <div style={{position: 'absolute', left: 540 - 28, top: 1272, width: 56, height: 56, borderRadius: '50%',
          border: `2px solid ${palette.ink}`, boxSizing: 'border-box'}} />
      </AbsoluteFill>
    );
  }
  if (p.template === 'objection') {
    // 4. OBJECTION: вопрос + 3 строки-ответа + цена; чехол маленький справа внизу
    return (
      <AbsoluteFill style={{background: palette.paper}}>
        <div style={{...EYEBROW, position: 'absolute', left: 120, top: 300}}>{p.eyebrow}</div>
        <div style={{position: 'absolute', left: 120, top: 356}}><Headline lines={p.headline} size={96} /></div>
        <div style={{position: 'absolute', left: 120, top: 640, width: 660}}>
          {(p.list ?? []).slice(0, 3).map((x, i) => (
            <div key={i} style={{height: 100, display: 'flex', alignItems: 'center', gap: 32,
              borderTop: `2px solid ${palette.ink}`, fontFamily: FONT, fontSize: 40, fontWeight: 400, color: palette.ink}}>
              <span style={{color: palette.ink_muted, fontSize: 26, fontWeight: 500, letterSpacing: '0.1em'}}>
                {String(i + 1).padStart(2, '0')}</span>
              <span>{x}</span>
            </div>
          ))}
          <div style={{borderTop: `2px solid ${palette.ink}`}} />
        </div>
        {p.price ? (
          <div style={{position: 'absolute', left: 120, top: 1040, display: 'inline-flex', alignItems: 'center', gap: 24,
            padding: '14px 32px', border: `2px solid ${palette.ink}`}}>
            <span style={{fontFamily: FONT, fontWeight: 500, fontSize: 44, lineHeight: '52px', color: palette.ink}}>{p.price}</span>
            <span style={{width: 2, height: 44, background: palette.ink}} />
            <span style={{display: 'inline-flex', alignItems: 'center', gap: 12}}>
              <span style={{width: 12, height: 12, borderRadius: '50%', background: palette.signal}} />
              <span style={{...EYEBROW, color: palette.ink}}>{p.site}</span>
            </span>
          </div>
        ) : null}
        {p.fine ? (
          <div style={{position: 'absolute', left: 120, top: 1136, fontFamily: FONT, fontWeight: 400, fontSize: 26,
            color: palette.ink_muted}}>{p.fine}</div>
        ) : null}
        <Product src={p.cutout} aspect={p.cutoutAspect} cx={760} cy={1400} w={320} rot={8} />
      </AbsoluteFill>
    );
  }
  // 1. STATEMENT: заголовок сверху, чехол крупно справа (−7°), одна выноска-линия на продукт
  const cx = 700, cy = 1150, w = 460;
  const dotX = cx - w * 0.28, dotY = 1080;
  return (
    <AbsoluteFill style={{background: palette.paper}}>
      <div style={{...EYEBROW, position: 'absolute', left: 120, top: 300}}>{p.eyebrow}</div>
      <div style={{position: 'absolute', left: 120, top: 356}}><Headline lines={p.headline} size={104} /></div>
      <Product src={p.cutout} aspect={p.cutoutAspect} cx={cx} cy={cy} w={w} rot={-7} />
      {p.callout ? (
        <>
          <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
            <line x1={dotX - 240} y1={dotY} x2={dotX} y2={dotY} stroke={palette.ink} strokeWidth={2} />
            <circle cx={dotX} cy={dotY} r={7} fill={palette.ink} />
          </svg>
          <div style={{position: 'absolute', left: 120, top: dotY - 76, fontFamily: FONT}}>
            <div style={{fontSize: 26, fontWeight: 500, letterSpacing: '0.1em', color: palette.ink_muted}}>{p.callout.num}</div>
            <div style={{fontSize: 36, fontWeight: 400, color: palette.ink}}>{p.callout.label}</div>
          </div>
        </>
      ) : null}
    </AbsoluteFill>
  );
};
