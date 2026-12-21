import React from 'react';
import {Easing, interpolate, Sequence, useCurrentFrame, useVideoConfig} from 'remotion';
import {effects, FONT, palette, TEXT_LEFT, TEXT_RIGHT, scrimBackground} from '../brand';
import {DISPLAY_FAMILY} from '../fonts';
import type {TextScreen} from '../types';
import {msToFrames} from './anim';
import {colorOf, shadowOf} from './Hook';
import {MotionText} from './MotionText';

/** Текст роликов по сценарию (агенты, этап 2). Шрифт — Inter Display (решение владельца 03.12: Apple-стиль
 *  остаётся), меняются раскладка и анимация из визуального пакета сценария:
 *  L1 сверху слева · L2 одно слово крупно по центру · L3 нативная строка в верхней трети с тенью ·
 *  L4 плашка ink 85 % · L5 «субтитры» по 1–3 слова в такт.
 *  Анимации: none · slide_up (фраза поднимается на 8 px) · words (по словам) · reveal (Apple: подъём + расфокус) ·
 *  type_on (по буквам, только L2). Хук (первый экран) всегда целиком с кадра 0. « / » — перенос строки. */

const FAMILY = `'${DISPLAY_FAMILY}', ${FONT}`;
const ease = Easing.bezier(0.16, 1, 0.3, 1);

const lerp = (f: number, a: number, b: number, from = 0, to = 1, e = ease) =>
  interpolate(f, [a, b], [from, to], {easing: e, extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

const Words: React.FC<{lines: string[]; anim: string; frame: number; fps: number; animateIn: boolean;
  total: number; holdEnd?: boolean}> = ({lines, anim, frame, fps, animateIn, total, holdEnd}) => {
  let k = 0;
  const outStart = total - msToFrames(260, fps);
  const q = holdEnd ? 0 : lerp(frame, outStart, total, 0, 1, Easing.bezier(0.7, 0, 0.84, 0));
  return (
    <>
      {lines.map((ln, li) => (
        <div key={li}>
          {/* части фразы между « · » не рвутся («€19 · No / code needed» → «€19 · / No code needed») */}
          {(ln.includes(' · ') ? ln.split(/(?<= ·) /) : [ln]).map((part, gi, parts) => (
          <span key={gi} style={parts.length > 1 ? {display: 'inline-block', whiteSpace: 'nowrap'} : undefined}>
          {part.split(' ').filter(Boolean).map((w, wi) => {
            const i = k++;
            let p = 1;
            if (animateIn && (anim === 'words' || anim === 'reveal')) {
              const t0 = msToFrames((anim === 'reveal' ? 70 : 90) * i, fps);
              p = lerp(frame, t0, t0 + msToFrames(anim === 'reveal' ? 650 : 300, fps));
            }
            const y = anim === 'reveal' ? (1 - p) * 38 - q * 28 : (1 - p) * 18 - q * 10;
            const blur = anim === 'reveal' ? (1 - p) * 14 + q * 10 : q * 6;
            return (
              <span key={wi} style={{display: 'inline-block', verticalAlign: 'top', marginRight: '0.22em'}}>
                <span style={{display: 'inline-block', transform: `translateY(${y}%)`, opacity: p * (1 - q),
                  filter: blur > 0.2 ? `blur(${blur.toFixed(1)}px)` : undefined}}>{w}</span>
              </span>
            );
          })}
          </span>
          ))}
        </div>
      ))}
    </>
  );
};

const ScreenView: React.FC<{s: TextScreen}> = ({s}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const layout = s.layout ?? 'L1';
  const anim = s.animateIn ? (s.anim ?? 'reveal') : 'none';
  const color = s.color ?? 'white';
  const lines = s.text.split(' / ');
  const total = s.durationInFrames;
  // фраза целиком: появление (slide_up / none) и мягкий уход в последние 0.25 с (у лупа — без ухода)
  // slide_up — фраза целиком поднимается на 8 px; у плашки L4 сама плашка проявляется за 200 мс вместе со словами
  const inP = s.animateIn && anim === 'slide_up' ? lerp(frame, 0, msToFrames(300, fps))
    : s.animateIn && layout === 'L4' ? lerp(frame, 0, msToFrames(200, fps)) : 1;
  const outP = s.holdEnd || anim === 'reveal' || anim === 'words' ? 1 : lerp(frame, total - msToFrames(250, fps), total, 1, 0);
  const top = s.top ?? (layout === 'L3' ? 330 : 300);

  if (layout === 'L5') {
    // «субтитры»: 1–3 слова на долю, по очереди
    const words = s.text.replace(/ \/ /g, ' ').split(' ').filter(Boolean);
    const chunks: string[] = [];
    for (let i = 0; i < words.length;) {
      const n = words.length - i === 4 ? 2 : Math.min(3, words.length - i);
      chunks.push(words.slice(i, i + n).join(' '));
      i += n;
    }
    const per = Math.max(1, Math.floor(total / chunks.length));
    const ci = Math.min(chunks.length - 1, Math.floor(frame / per));
    const local = frame - ci * per;
    const p = s.animateIn || ci > 0 ? lerp(local, 0, msToFrames(160, fps)) : 1;
    return (
      <div style={{position: 'absolute', left: TEXT_LEFT, width: TEXT_RIGHT - TEXT_LEFT, top, textAlign: 'center',
        fontFamily: FAMILY, fontWeight: 700, fontSize: 84, lineHeight: '96px', letterSpacing: '-0.02em',
        color: colorOf(color), textShadow: shadowOf(color), opacity: outP,
        transform: `scale(${0.92 + 0.08 * p})`, transformOrigin: '50% 50%'}}>
        <span style={{opacity: p}}>{chunks[ci]}</span>
      </div>
    );
  }

  if (layout === 'L2') {
    // одно слово (или короткая фраза) крупно по центру; type_on — по буквам
    const txt = lines.join(' ');
    const n = anim === 'type_on' ? Math.floor(lerp(frame, 0, msToFrames(55 * txt.length, fps), 0, txt.length, Easing.linear)) : txt.length;
    const p = anim === 'type_on' || anim === 'none' ? 1 : lerp(frame, 0, msToFrames(450, fps));
    return (
      <div style={{position: 'absolute', left: 60, right: 60, top, textAlign: 'center', fontFamily: FAMILY,
        fontWeight: 700, fontSize: txt.length > 9 ? 140 : 190, lineHeight: '190px', letterSpacing: '-0.045em',
        color: colorOf(color), textShadow: shadowOf(color), opacity: outP * p,
        transform: `translateY(${(1 - p) * 24}px) scale(${1 + (1 - p) * 0.05})`,
        filter: p < 0.98 ? `blur(${((1 - p) * 10).toFixed(1)}px)` : undefined}}>
        {txt.slice(0, n)}
        {anim === 'type_on' && n < txt.length ? <span style={{opacity: 0}}>{txt.slice(n)}</span> : null}
      </div>
    );
  }

  const isPlate = layout === 'L4';
  const native = layout === 'L3';
  const style: React.CSSProperties = native ? {
    left: TEXT_LEFT, width: TEXT_RIGHT - TEXT_LEFT, textAlign: 'center', fontWeight: 600, fontSize: 70,
    lineHeight: '80px', letterSpacing: '-0.015em', color: palette.on_photo, textShadow: effects.text_on_photo_shadow,
  } : isPlate ? {
    left: TEXT_LEFT, maxWidth: TEXT_RIGHT - TEXT_LEFT, fontWeight: 600, fontSize: 76, lineHeight: '96px',
    letterSpacing: '-0.025em', color: palette.on_photo, background: 'rgba(29,29,27,0.85)', padding: '24px 34px',
    borderRadius: 18,
  } : s.box ? {
    // владелец 21.12, IMG_1951 «показывает размеры чехла»: над чехлами растение и предметы масштаба, ниже — интерфейс
    // платформы; надпись того же размера, на тёмной подложке по ширине текста (как нативный текст TikTok)
    left: TEXT_LEFT - 28, width: 'fit-content', maxWidth: TEXT_RIGHT - TEXT_LEFT + 56, fontWeight: 600, fontSize: 92,
    lineHeight: '100px', letterSpacing: '-0.03em', color: palette.on_photo, background: 'rgba(29,29,27,0.82)',
    padding: '18px 28px 22px', borderRadius: 20,
  } : {
    left: TEXT_LEFT, width: TEXT_RIGHT - TEXT_LEFT, fontWeight: 600, fontSize: 92, lineHeight: '100px',
    letterSpacing: '-0.03em', color: colorOf(color), textShadow: shadowOf(color),
  };
  const scrim = s.scrim && !isPlate && !native && !s.box;
  return (
    <>
      {scrim ? (
        <div style={{position: 'absolute', left: 0, right: 0, top: Math.max(0, top - 160), height: 560, opacity: outP * 0.9,
          background: scrimBackground(s.scrimAlpha)}} />
      ) : null}
      <div style={{position: 'absolute', top, fontFamily: FAMILY, textWrap: 'balance', ...style,
        opacity: outP * inP, transform: `translateY(${(1 - inP) * 8}px)`}}>
        <Words lines={lines} anim={anim} frame={frame} fps={fps} animateIn={s.animateIn} total={total}
          holdEnd={s.holdEnd || !(anim === 'reveal' || anim === 'words')} />
      </div>
    </>
  );
};

export const ScriptText: React.FC<{screens: TextScreen[]}> = ({screens}) => (
  <>
    {screens.map((s, i) => s.stage ? null : (
      <Sequence key={i} from={s.from} durationInFrames={s.durationInFrames} layout="none">
        {s.motion ? <MotionText s={s} /> : <ScreenView s={s} />}
      </Sequence>
    ))}
  </>
);
