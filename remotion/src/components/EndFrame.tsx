import React from 'react';
import {AbsoluteFill, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, palette, TEXT_LEFT, type, W} from '../brand';
import type {EndFrameSpec} from '../types';
import {appear} from './anim';
import {colorOf, eyebrowStyle, shadowOf} from './Hook';
import {PriceTag} from './PriceTag';
import {Wordmark} from './Wordmark';

/** Карточка конца ролика по сценарию (владелец 21.12 «Добавь конец»): логотип, кнопка с призывом (владелец 24.12: «под
 * конец CTA в последние секунды по типу "link in bio"») в стиле кнопок сайта и адрес поверх живого последнего плана. Всё
 * только проявляется — без наезда, сдвига и размытия (владелец 19.12: «без наезда на логотип»). Под белым логотипом мягкое
 * затемнение; чехол в кадре ниже остаётся виден. Высота — CARD_H в planner/script_video.py. */
const EndCard: React.FC<{spec: EndFrameSpec}> = ({spec}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  // затемнение — ровно, без рывка в первых кадрах (репетиция 22.12: проверка приняла его за вспышку на склейке)
  const scrim = interpolate(frame, [0, Math.round(0.6 * fps)], [0, 1],
    {easing: Easing.inOut(Easing.ease), extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const mark = appear(frame, Math.round(0.08 * fps), 500, fps);
  const press = appear(frame, Math.round(0.2 * fps), 450, fps);          // CTA_AT в planner/script_video.py
  const site = appear(frame, Math.round((spec.cta ? 0.35 : 0.3) * fps), 450, fps);
  const c = colorOf(spec.color);
  const top = spec.top ?? 300;
  const low = top > 760;                          // логотип под чехлом — затемнение снизу
  const k = spec.deep ? 1.4 : 1;
  const size = spec.size ?? 1;
  const px = (x: number) => Math.round(x * size);
  const logoW = px(spec.logo ? (spec.cta ? 500 : 520) : 440);
  const logoH = spec.logo ? Math.round(logoW * (spec.logoAspect ?? 0.2513)) : Math.round((logoW * 100) / 488.55);
  // с кнопкой адрес — подпись под ней, без кнопки — крупнее, сразу под логотипом
  const [siteTop, sitePx, siteLine] = spec.cta ? [36 + 96 + 12, 44, 56] : [30, 58, 68];
  return (
    <>
      {spec.scrim ? (
        <AbsoluteFill style={{opacity: scrim, background:
          low ? 'linear-gradient(0deg, rgba(0,0,0,0.46) 0%, rgba(0,0,0,0.36) 50%, rgba(0,0,0,0) 78%)'
            : `linear-gradient(180deg, rgba(0,0,0,${0.46 * k}) 0%, rgba(0,0,0,${0.3 * k}) 34%, rgba(0,0,0,0) 62%)`}} />
      ) : null}
      <div style={{position: 'absolute', top, left: (W - logoW) / 2, width: logoW, height: logoH, opacity: mark,
        filter: spec.color === 'white' ? 'drop-shadow(0 2px 10px rgba(0,0,0,0.45))' : undefined}}>
        {spec.logo ? (
          <div style={{width: logoW, height: logoH, backgroundColor: c,
            maskImage: `url(${staticFile(spec.logo)})`, WebkitMaskImage: `url(${staticFile(spec.logo)})`,
            maskSize: 'contain', WebkitMaskSize: 'contain', maskRepeat: 'no-repeat', WebkitMaskRepeat: 'no-repeat',
            maskPosition: 'center', WebkitMaskPosition: 'center'}} />
        ) : (
          <Wordmark width={logoW} color={c} />
        )}
      </div>
      {spec.cta ? (
        <div style={{position: 'absolute', top: top + logoH + px(36), left: 0, width: W, display: 'flex',
          justifyContent: 'center', opacity: press}}>
          <div style={{height: px(96), lineHeight: `${px(96)}px`, borderRadius: px(48), padding: `0 ${px(54)}px`,
            backgroundColor: c, color: spec.color === 'ink' ? '#ffffff' : palette.ink, fontFamily: FONT, fontWeight: 600,
            fontSize: px(50), whiteSpace: 'nowrap'}}>
            {spec.cta}
          </div>
        </div>
      ) : null}
      {spec.site ? (
        <div style={{position: 'absolute', top: top + logoH + px(siteTop), left: 0, width: W, textAlign: 'center',
          opacity: site, fontFamily: FONT, fontWeight: 600, fontSize: px(sitePx), lineHeight: `${px(siteLine)}px`,
          letterSpacing: '0.03em', color: c, textShadow: shadowOf(spec.color)}}>
          {spec.site}
        </div>
      ) : null}
    </>
  );
};

/** Финал поверх живого кадра: вордмарк сверху, ценник, строка доставки. Без чёрной карточки. */
export const EndFrame: React.FC<{spec: EndFrameSpec}> = ({spec}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  if (spec.card) {
    return <EndCard spec={spec} />;
  }
  const mark = appear(frame, 0, 900, fps);
  const tag = appear(frame, Math.round(0.3 * fps), 700, fps);
  const c = colorOf(spec.color);
  const wmW = 440;
  return (
    <>
      <div style={{position: 'absolute', top: 300, left: (W - wmW) / 2, opacity: mark}}>
        <Wordmark width={wmW} color={c} />
      </div>
      <div style={{position: 'absolute', top: 300 + 90 + 28, left: 0, width: W, textAlign: 'center', opacity: mark}}>
        <span style={eyebrowStyle(spec.color)}>{spec.eyebrow ?? ''}</span>
      </div>
      <div style={{position: 'absolute', left: TEXT_LEFT, top: spec.tagTop ?? 1090, opacity: tag}}>
        <PriceTag price={spec.price ?? ''} site={spec.site} color={spec.color} />
        <div
          style={{
            marginTop: 20,
            fontFamily: FONT,
            fontWeight: type.fine[0],
            fontSize: type.fine[1],
            lineHeight: '42px',
            color: c,
            textShadow: shadowOf(spec.color),
          }}
        >
          {spec.shipping ?? ''}
        </div>
      </div>
    </>
  );
};
