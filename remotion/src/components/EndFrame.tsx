import React from 'react';
import {AbsoluteFill, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, TEXT_LEFT, type, W} from '../brand';
import type {EndFrameSpec} from '../types';
import {appear} from './anim';
import {colorOf, eyebrowStyle, shadowOf} from './Hook';
import {PriceTag} from './PriceTag';
import {Wordmark} from './Wordmark';

/** Карточка конца ролика по сценарию (владелец 21.12 «Добавь конец»): логотип и сайт поверх живого последнего
 * плана. Только появление прозрачностью — без наезда, сдвига и размытия логотипа (владелец 19.12: «без наезда на
 * логотип»). Сверху мягкое затемнение под белым логотипом; чехол в кадре ниже остаётся виден. */
const EndCard: React.FC<{spec: EndFrameSpec}> = ({spec}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  // затемнение — ровно, без рывка в первых кадрах (репетиция 22.12: проверка приняла его за вспышку на склейке)
  const scrim = interpolate(frame, [0, Math.round(0.6 * fps)], [0, 1],
    {easing: Easing.inOut(Easing.ease), extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const mark = appear(frame, Math.round(0.08 * fps), 500, fps);
  const site = appear(frame, Math.round(0.3 * fps), 450, fps);
  const c = colorOf(spec.color);
  const top = spec.top ?? 300;
  const low = top > 760;                          // логотип под чехлом — затемнение снизу
  const k = spec.deep ? 1.4 : 1;
  const size = spec.size ?? 1;
  const logoW = Math.round((spec.logo ? 520 : 440) * size);
  const logoH = spec.logo ? Math.round(logoW * (spec.logoAspect ?? 0.2513)) : Math.round((logoW * 100) / 488.55);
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
      {spec.site ? (
        <div style={{position: 'absolute', top: top + logoH + Math.round(30 * size), left: 0, width: W, textAlign: 'center',
          opacity: site, fontFamily: FONT, fontWeight: 600, fontSize: Math.round(58 * size), lineHeight: `${Math.round(68 * size)}px`,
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
