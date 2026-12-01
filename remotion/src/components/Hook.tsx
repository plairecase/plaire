import React from 'react';
import {Sequence, useCurrentFrame, useVideoConfig} from 'remotion';
import {effects, FONT, motion, palette, TEXT_LEFT, TEXT_RIGHT, type} from '../brand';
import type {TextColor, TextScreen} from '../types';
import {appear, disappear, msToFrames} from './anim';

export const colorOf = (c: TextColor) => (c === 'ink' ? palette.ink : palette.on_photo);
export const shadowOf = (c: TextColor) => (c === 'white' ? effects.text_on_photo_shadow : 'none');

export const eyebrowStyle = (c: TextColor): React.CSSProperties => ({
  fontFamily: FONT,
  fontWeight: type.eyebrow[0],
  fontSize: type.eyebrow[1],
  lineHeight: '32px',
  letterSpacing: `${type.eyebrow_tracking_em}em`,
  fontStretch: `${type.eyebrow_stretch_pct}%`,
  textTransform: 'uppercase',
  color: colorOf(c),
  textShadow: shadowOf(c),
});

/** Премиум-хук: eyebrow + display Light 96, x 120, y ≈ 300. */
const HookScreen: React.FC<{s: TextScreen; color: TextColor; anim?: 'words' | 'fade' | 'reveal'}> = ({s, color, anim}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  // луп: текст держится до последнего кадра (последний кадр = кадр 0 с хуком)
  const fade = anim === 'fade';
  // анимация текста (просьба владельца 01.12): слова выезжают снизу из-под невидимой линии по очереди,
  // уходят вверх за ту же линию; хук на кадре 0 стоит целиком (обложка и бесшовный луп)
  const reveal = anim === 'reveal';
  const IN_MS = 520, STAGGER_MS = 75, OUT_MS = 260;
  const outP = reveal && !s.holdEnd ? disappear(frame, s.durationInFrames, OUT_MS, fps) : 1;
  // спокойный монтаж: фраза проявляется целиком за 300 мс, без подъёма и пословного каскада
  const whole = fade && s.animateIn ? appear(frame, 0, 300, fps) : 1;
  const out = reveal ? 1 : (s.holdEnd ? 1 : disappear(frame, s.durationInFrames, fade ? 250 : motion.text_out_ms, fps)) * whole;
  const words = s.text.split(' ');
  const eyeIn = s.animateIn && !fade ? appear(frame, 0, motion.text_in_ms, fps) : 1;
  // хук виден целиком с кадра 0 (обложка), но живой: мягко «оседает» 103 % → 100 %
  const settle = s.animateIn || s.holdEnd || fade ? 1 : 1.02 - 0.02 * appear(frame, 0, 600, fps);   // fix-01: 1.02 → 1.00
  const wordsStart = s.animateIn && s.eyebrow ? msToFrames(200, fps) : 0;
  const top = s.top ?? 300;
  return (
    <>
    {s.scrim ? (
      // разбор монтажа: белый текст на пёстром фоне читается только с мягким затемнением за ним
      <div style={{position: 'absolute', left: 0, right: 0, top: Math.max(0, top - 160), height: 560, opacity: out * 0.9,
        background: 'linear-gradient(to bottom, rgba(0,0,0,0) 0%, rgba(0,0,0,0.38) 35%, rgba(0,0,0,0.3) 65%, rgba(0,0,0,0) 100%)'}} />
    ) : null}
    <div style={{position: 'absolute', left: TEXT_LEFT, top, width: TEXT_RIGHT - TEXT_LEFT, opacity: out,
      transform: `scale(${settle})`, transformOrigin: 'left top'}}>
      {s.eyebrow ? (
        <div
          style={{
            ...eyebrowStyle(color),
            marginBottom: 24,
            opacity: eyeIn,
            transform: `translateY(${(1 - eyeIn) * motion.text_rise_px}px)`,
          }}
        >
          {s.eyebrow}
        </div>
      ) : null}
      <div
        style={{
          display: 'inline-block',
          background: s.plate ? 'rgba(18,18,18,0.85)' : undefined,
          padding: s.plate ? '16px 24px' : undefined,
          fontFamily: FONT,
          fontWeight: 500,          // fix-03/fix-01: тонкий текст на телефоне после сжатия не читается
          fontSize: type.display[1],
          lineHeight: '100px',
          letterSpacing: '-0.02em',
          color: colorOf(color),
          textShadow: s.plate ? 'none' : shadowOf(color),
          textWrap: 'balance',
        }}
      >
        {reveal ? words.map((w, i) => {
          // ease-out выезд слова снизу (100 % высоты строки → 0), лёгкое проявление; уход — вверх
          const p = s.animateIn ? appear(frame, wordsStart + msToFrames(STAGGER_MS * i, fps), IN_MS, fps) : 1;
          const yIn = (1 - p) * 105;
          const yOut = (1 - outP) * -105;
          return (
            <span key={i} style={{display: 'inline-block', overflow: 'hidden', verticalAlign: 'top',
              paddingBottom: '0.12em', marginBottom: '-0.12em', marginRight: '0.24em'}}>
              <span style={{display: 'inline-block', transform: `translateY(${yIn + yOut}%)`,
                opacity: Math.min(1, 0.25 + p * 0.75) * outP}}>{w}</span>
            </span>
          );
        }) : words.map((w, i) => {
          const p = s.animateIn && !fade
            ? appear(frame, wordsStart + msToFrames(motion.stagger_word_ms * i, fps), motion.text_in_ms, fps)
            : 1;
          return (
            <span
              key={i}
              style={{
                display: 'inline-block',
                opacity: p,
                transform: `translateY(${(1 - p) * motion.text_rise_px}px)`,
                marginRight: '0.24em',
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
    </div>
    </>
  );
};

/** Выноска к слоту на открытом чехле (fix-01 §4): тонкая линия 300 px и точка, появляется после обложки. */
const Callout: React.FC<{x: number; y: number; color: TextColor; until?: number}> = ({x, y, color, until}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  if (until != null && frame >= until) return null;
  const p = appear(frame, msToFrames(350, fps), 500, fps);
  if (p <= 0) return null;
  const c = colorOf(color);
  const len = 300 * p, dx = -Math.SQRT1_2, dy = -Math.SQRT1_2;
  return (
    <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%', filter: shadowOf(color) !== 'none'
      ? 'drop-shadow(0 1px 3px rgba(0,0,0,0.45))' : undefined}}>
      <circle cx={x} cy={y} r={8 * Math.min(1, p * 2)} fill={c} />
      <line x1={x} y1={y} x2={x + dx * len} y2={y + dy * len} stroke={c} strokeWidth={3} />
    </svg>
  );
};

export const Hook: React.FC<{screens: TextScreen[]; color: TextColor; anim?: 'words' | 'fade' | 'reveal'}> = ({screens, color, anim}) => (
  <>
    {screens.map((s, i) => (
      <Sequence key={i} from={s.from} durationInFrames={s.durationInFrames} layout="none">
        <HookScreen s={s} color={s.color ?? color} anim={anim} />
        {s.callout ? <Callout x={s.callout.x} y={s.callout.y} color={s.color ?? color} until={s.callout.until} /> : null}
      </Sequence>
    ))}
  </>
);
