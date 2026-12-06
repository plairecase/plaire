import React from 'react';
import {CameraMotionBlur} from '@remotion/motion-blur';
import {AbsoluteFill, Easing, Freeze, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ease} from '../motion';
import type {ClipSpec} from '../types';
import {easeIn} from './anim';

/** Энергичные переходы (правка владельца 27.11.2026):
 *  zoom  — входящий план из 125 % и размытия, резко садится на место;
 *  push  — входящий план выталкивает текущий снизу вверх;
 *  whip  — быстрый свайп вбок с размытием движения;
 *  punch — прямая склейка с коротким толчком масштаба 112 % → 100 % (в бит);
 *  zoom_blur — TikTok-наезд сквозь склейку (владелец 04.12: «переходы профессиональнее, под TikTok»):
 *    уходящий план разгоняется в наезд 1 → 1.32 с размытием и вспышкой света, жёсткая склейка ровно на доле,
 *    входящий выходит из того же наезда 1.32 → 1 и тормозит — без перекрытия и двойной экспозиции. */
// кадр, опущенный под текст: только верхний край растворяется в поле (по бокам кадр не уменьшен — без краёв)
const FILL_MASK = 'linear-gradient(to bottom, transparent 0%, black 9%)';

const Clip: React.FC<{clip: ClipSpec}> = ({clip}) => {
  const frame = useCurrentFrame();
  const total = clip.durationInFrames;
  const [s0, s1] = clip.pushIn ?? [1, 1];
  const {fps} = useVideoConfig();
  const cam = clip.camera;
  // виртуальная камера (docs/apple-motion.md §4.1): наезд по кривой move; дрейф — линейный (единственное место)
  let scale = interpolate(frame, [0, total], [s0, s1], {extrapolateRight: 'clamp', easing: cam ? ease('move') : undefined});
  let tx = cam?.drift ? interpolate(frame, [0, total], [0, cam.drift[0] * total / fps], {easing: Easing.linear}) : 0;
  let ty = cam?.drift ? interpolate(frame, [0, total], [0, cam.drift[1] * total / fps], {easing: Easing.linear}) : 0;
  let blur = 0;
  let opacity = 1;

  const tin = clip.transitionIn;
  if (tin && tin.type !== 'cut' && frame < tin.frames) {
    const p = interpolate(frame, [0, tin.frames], [0, 1], {easing: easeIn, extrapolateRight: 'clamp'});
    if (tin.type === 'zoom') {
      scale *= 1.25 - 0.25 * p;
      blur = 18 * (1 - p);
      opacity = Math.min(1, p * 2.5);
    } else if (tin.type === 'push') {
      ty += (1 - p) * 100;
      blur = cam?.motionBlur ? 0 : 10 * (1 - p);
    } else if (tin.type === 'whip') {
      tx += (1 - p) * 100;
      blur = cam?.motionBlur ? 0 : 30 * (1 - p);
    } else if (tin.type === 'punch') {
      scale *= 1.12 - 0.12 * p;
    }
  }
  if (tin && tin.type === 'impact') {
    // удар-наезд на первой доле (fix-02 §3.1): 1.00 → 1.12 за 2–3 кадра, затем мягко к 1.05
    const hit = tin.frames;
    // база — pushIn[0] (кадр может быть увеличен и сдвинут, чтобы чехол не лежал под текстом)
    scale = s0 * (
      frame <= hit
        ? interpolate(frame, [0, hit], [1, 1.12], {extrapolateRight: 'clamp'})
        : interpolate(frame, [hit, total], [1.12, 1.05], {easing: easeIn, extrapolateRight: 'clamp'}));
  }
  // энергичность (владелец 06.12): скачок-наезд ×1.1 на доле в середине плана и толчок +3 % на сильную долю
  // (planner/script_video.energize; тот же расчёт — energy_scale, по нему считается поза чехла для 3D)
  const absF = clip.from + frame;
  if (clip.jump && frame >= clip.jump.at) scale *= clip.jump.scale;
  const bo = clip.bounce;
  if (bo && bo.beat > 0 && !(bo.skip ?? []).some(([s, e]) => frame >= s && frame < e)) {
    const ph = absF % (bo.beat * bo.every);
    scale *= 1 + bo.amp * Math.min(1, ph / 1.5) * Math.exp(-ph / (bo.beat * 0.35));
  }
  let bright = 1;
  if (tin && tin.type === 'zoom_blur' && frame < tin.frames) {
    // выход из наезда: быстро в начале, мягкая посадка (кривая enter)
    const p = interpolate(frame, [0, tin.frames], [0, 1], {easing: ease('enter'), extrapolateRight: 'clamp'});
    scale *= 1 + 0.32 * (1 - p);
    blur = Math.max(blur, 22 * (1 - p));
    bright = 1 + 0.22 * (1 - p);
  }
  const tout = clip.transitionOut;
  if (tout && tout.type === 'zoom_blur' && frame >= total - tout.frames) {
    // разгон в наезд (кривая exit: медленно → быстро), к склейке — пик размытия и света
    const q = interpolate(frame, [total - tout.frames, total - 1], [0, 1], {easing: ease('exit'),
      extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    scale *= 1 + 0.32 * q;
    blur = Math.max(blur, 22 * q);
    bright = Math.max(bright, 1 + 0.22 * q);
  }
  if (tout && (tout.type === 'push' || tout.type === 'whip' || tout.type === 'zoom') && frame >= total - tout.frames) {
    const q = interpolate(frame, [total - tout.frames, total], [0, 1], {easing: easeIn, extrapolateLeft: 'clamp'});
    if (tout.type === 'push') {
      ty = -q * 100;
      blur = cam?.motionBlur ? blur : Math.max(blur, 10 * q);
    } else if (tout.type === 'whip') {
      tx = -q * 100;
      blur = cam?.motionBlur ? blur : Math.max(blur, 30 * q);
    } else {
      scale *= 1 + 0.12 * q;               // уходящий план чуть «влетает» в камеру
    }
  }
  const inner = (
    <AbsoluteFill
      style={{
        opacity: clip.fillColor ? 1 : opacity,
        filter: [blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : '', bright > 1.005 ? `brightness(${bright.toFixed(3)})` : '']
          .filter(Boolean).join(' ') || undefined,
        transform: `translate(${tx}%, ${ty}%) translateY(${clip.offsetY ?? 0}px)`,
      }}
    >
      {clip.freeze ? (
        // луп в спокойном монтаже: последний кадр обратного клипа = кадр 0 ролика, держим его
        <Freeze frame={Math.max(0, clip.durationInFrames - 1)}>
      <OffthreadVideo
          src={staticFile(clip.src)}
          startFrom={clip.startFrom ?? 0}
          muted
          style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${scale})`,
            // уменьшенный кадр на поле того же цвета: верхний край растворяется в поле, без шва
            ...(clip.fillColor ? {
              maskImage: FILL_MASK, WebkitMaskImage: FILL_MASK} : {})}}
        />
        </Freeze>
      ) : (
      <OffthreadVideo
        src={staticFile(clip.src)}
        startFrom={clip.startFrom ?? 0}
        muted
        style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${scale})`,
          // уменьшенный кадр на поле того же цвета: верхний край растворяется в поле, без шва
          ...(clip.fillColor ? {
            maskImage: FILL_MASK, WebkitMaskImage: FILL_MASK} : {})}}
      />
      )}
    </AbsoluteFill>
  );
  // поле — на весь кадр и не сдвигается вместе с картинкой
  return clip.fillColor ? (
    <AbsoluteFill style={{backgroundColor: clip.fillColor, backgroundImage: clip.fillGradient, opacity}}>{inner}</AbsoluteFill>
  ) : inner;
};

/** Push / whip с настоящим размытием движения — только на кадрах перехода (§4.3), чтобы не раздувать рендер. */
const WithBlur: React.FC<{clip: ClipSpec}> = ({clip}) => {
  const frame = useCurrentFrame();
  const tin = clip.transitionIn, tout = clip.transitionOut;
  const moving = (t?: {type: string; frames: number}) => t && (t.type === 'push' || t.type === 'whip');
  const inT = moving(tin) && frame < tin!.frames;
  const outT = moving(tout) && frame >= clip.durationInFrames - tout!.frames;
  if (!clip.camera?.motionBlur || !(inT || outT)) return <Clip clip={clip} />;
  return (
    <CameraMotionBlur samples={clip.camera.motionBlur} shutterAngle={180}>
      <Clip clip={clip} />
    </CameraMotionBlur>
  );
};

export const ClipLayer: React.FC<{clips: ClipSpec[]}> = ({clips}) => (
  <AbsoluteFill style={{backgroundColor: '#000', overflow: 'hidden'}}>
    {clips.map((c, i) => (
      <Sequence key={i} from={c.from} durationInFrames={c.durationInFrames} layout="none">
        <WithBlur clip={c} />
      </Sequence>
    ))}
  </AbsoluteFill>
);
