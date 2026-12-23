import React from 'react';
import {Easing, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {effects, FONT, motion, palette, TEXT_LEFT, TEXT_RIGHT, type, scrimBackground} from '../brand';
import {DISPLAY_FAMILY} from '../fonts';
import type {TextColor, TextScreen} from '../types';
import {appear, disappear, msToFrames} from './anim';

export const colorOf = (c: TextColor) => (c === 'ink' ? palette.ink : palette.on_photo);
export const shadowOf = (c: TextColor) => (c === 'white' ? effects.text_on_photo_shadow : 'none');
/** Ореол цвета стены вокруг тёмной надписи: на стене не виден, от предметов под буквами отделяет. */
export const glowOf = ([r, g, b, a]: number[]) =>
  [[8, 1], [20, 1], [38, 0.8]].map(([px, k]) => `0 0 ${px}px rgba(${r},${g},${b},${(a * k).toFixed(2)})`).join(', ');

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
type Fly = {from: number; dur: number};

const HookScreen: React.FC<{s: TextScreen; color: TextColor; anim?: 'words' | 'fade' | 'reveal'; flies?: Fly[]}> = (
  {s, color, anim, flies}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  // луп: текст держится до последнего кадра (последний кадр = кадр 0 с хуком)
  const fade = anim === 'fade';
  // анимация текста (просьба владельца 01.12): слова выезжают снизу из-под невидимой линии по очереди,
  // уходят вверх за ту же линию; хук на кадре 0 стоит целиком (обложка и бесшовный луп)
  const reveal = anim === 'reveal';
  const STAGGER_MS = 70, IN_MS = 650, OUT_MS = 260;   // Apple-motion; уход ≤ 0.3 с до склейки — кадр не пустеет
  // «больше motion» (владелец 01.12): фраза, пока стоит, медленно «дышит» — поднимается на 14 px и растёт
  // до 103 %; у лупа (последний кадр = кадр 0) — без дыхания, чтобы шов был незаметен
  // глубина (владелец 01.12): пока 3D-чехол плывёт, текст становится крупнее и опускается — чехол проходит
  // перед ним (текст сзади, но читается: перекрыта только нижняя часть); после склейки — обратно
  const gf = s.from + frame;
  const depth = Math.max(0, ...(flies ?? []).map((f) => interpolate((gf - f.from) / Math.max(1, f.dur),
    [0, 0.22, 0.8, 1], [0, 1, 1, 0], {easing: Easing.inOut(Easing.cubic), extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})));
  const breathe = reveal && !s.holdEnd
    ? interpolate(frame, [0, s.durationInFrames], [0, 1], {easing: Easing.inOut(Easing.sin),
      extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 0;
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
        background: scrimBackground(s.scrimAlpha)}} />
    ) : null}
    <div style={{position: 'absolute', left: TEXT_LEFT, top, width: TEXT_RIGHT - TEXT_LEFT, opacity: out,
      // рост от точки 30 % ширины: строка до 840 px остаётся в кадре и при 115 % (края 82…1048 px)
      transform: `translateY(${-22 * breathe + 70 * depth}px) scale(${settle * (1 + 0.04 * breathe) * (1 + 0.15 * depth)})`,
      transformOrigin: '30% top'}}>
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
          // Apple-типографика (владелец 01.12): Inter Display SemiBold, плотный трекинг; ≈ 16 знаков в строке,
          // как раньше (разметка текста в планировщике считает строки по 100 px)
          fontFamily: reveal ? `'${DISPLAY_FAMILY}', ${FONT}` : FONT,
          fontWeight: reveal ? 600 : 500,          // fix-03/fix-01: тонкий текст на телефоне после сжатия не читается
          fontSize: reveal ? 92 : type.display[1],
          lineHeight: '100px',
          letterSpacing: reveal ? '-0.03em' : '-0.02em',
          color: colorOf(color),
          textShadow: s.plate ? 'none' : shadowOf(color),
          textWrap: 'balance',
        }}
      >
        {reveal ? words.map((w, i) => {
          // как в роликах Apple: слово плавно проявляется — подъём, расфокус → резкость, трекинг «собирается»;
          // без пружины и наклона (ease-out expo, 650 мс, шаг 70 мс); уход — вся фраза вверх с расфокусом
          const t0 = wordsStart + msToFrames(STAGGER_MS * i, fps);
          const p = s.animateIn ? interpolate(frame, [t0, t0 + msToFrames(IN_MS, fps)], [0, 1],
            {easing: Easing.bezier(0.16, 1, 0.3, 1), extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 1;
          const outStart = s.durationInFrames - msToFrames(OUT_MS, fps);
          const q = s.holdEnd ? 0 : interpolate(frame, [outStart, s.durationInFrames], [0, 1],
            {easing: Easing.bezier(0.7, 0, 0.84, 0), extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          const y = (1 - p) * 38 - q * 28;                               // % высоты строки
          const blur = (1 - p) * 14 + q * 10;
          const zoom = 1 + (1 - p) * 0.06;
          const track = (1 - p) * 0.06;                                  // em: буквы «собираются» к −0.03em
          return (
            <span key={i} style={{display: 'inline-block', verticalAlign: 'top', marginRight: '0.22em'}}>
              <span style={{display: 'inline-block', transform: `translateY(${y}%) scale(${zoom})`,
                transformOrigin: 'left bottom', letterSpacing: `${(-0.03 + track).toFixed(3)}em`,
                filter: blur > 0.2 ? `blur(${blur.toFixed(1)}px)` : undefined,
                opacity: p * (1 - q)}}>{w}</span>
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

export const Hook: React.FC<{screens: TextScreen[]; color: TextColor; anim?: 'words' | 'fade' | 'reveal'; flies?: Fly[]}> = (
  {screens, color, anim, flies}) => (
  <>
    {screens.map((s, i) => (
      <Sequence key={i} from={s.from} durationInFrames={s.durationInFrames} layout="none">
        <HookScreen s={s} color={s.color ?? color} anim={anim} flies={flies} />
        {s.callout ? <Callout x={s.callout.x} y={s.callout.y} color={s.color ?? color} until={s.callout.until} /> : null}
      </Sequence>
    ))}
  </>
);
