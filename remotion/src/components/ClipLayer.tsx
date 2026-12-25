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
 *    входящий выходит из того же наезда 1.32 → 1 и тормозит — без перекрытия и двойной экспозиции.
 *  whip_blur — рывок камеры вбок сквозь склейку (владелец 17.12 вечер: «больше motion»): уходящий план срывается
 *    в сторону со смазом, входящий прилетает с той же стороны и тормозит. Без перекрытия планов (как zoom_blur):
 *    кадр на время рывка чуть крупнее — края не открываются.
 *  snap — склейка внутри одного дубля (planner/story, владелец 22.12: «видео должны идти по логике»): место и действие
 *    те же, кадр за несколько кадров подъезжает (или отъезжает) от прежней крупности к новой. Без смаза и вспышки.
 *  Камера плана (camera.pan / camera.roll): плавный проезд вбок/вверх и лёгкий поворот за план по кривой move —
 *    кадр всё время едет, без толчков. */
// кадр, опущенный под текст: только верхний край растворяется в поле (по бокам кадр не уменьшен — без краёв)
const fillMask = (k: number) => (k > 0.001 ? `linear-gradient(to bottom, transparent 0%, black ${(9 * k).toFixed(2)}%)` : undefined);

/** Насколько кадр опущен при крупности scale, px. Обычно наезд идёт от центра, и чехол, который ниже надписи, едет вверх —
 *  на неё. С pivot кадр растёт от строки под надписью: всё, что ниже, от неё отъезжает (planner/motion.drop — то же). */
const drop = (c: ClipSpec, scale: number) => {
  const r = c.pivot ? scale / (c.pushIn ?? [1, 1])[0] : 1;
  return (c.offsetY ?? 0) * r + (960 - (c.pivot ?? 960)) * (r - 1);
};

/** Где кадр плана стоит в самом конце: с этого места начинает склейка snap следующего плана. */
const endPose = (c: ClipSpec, fps: number) => {
  const cam = c.camera;
  const T = c.durationInFrames / fps;
  return {
    scale: (c.pushIn ?? [1, 1])[1],
    tx: (cam?.drift ? cam.drift[0] * T : 0) + (cam?.pan ? cam.pan[2] : 0),
    ty: (cam?.drift ? cam.drift[1] * T : 0) + (cam?.pan ? cam.pan[3] : 0),
    rot: cam?.roll ? cam.roll[1] : 0,
    off: drop(c, (c.pushIn ?? [1, 1])[1]) + (c.slide?.px ?? 0),
  };
};

const Clip: React.FC<{clip: ClipSpec; matte?: boolean; prev?: ClipSpec}> = ({clip, matte, prev}) => {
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
  let rot = 0;
  // проезд и поворот камеры за план (planner/script_video.energize проверяет, что кадр крупнее сдвига — без краёв)
  if (cam?.pan || cam?.roll) {
    const cm = interpolate(frame, [0, total], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: ease('move')});
    if (cam.pan) {
      tx += cam.pan[0] + (cam.pan[2] - cam.pan[0]) * cm;
      ty += cam.pan[1] + (cam.pan[3] - cam.pan[1]) * cm;
    }
    if (cam.roll) rot += cam.roll[0] + (cam.roll[1] - cam.roll[0]) * cm;
  }

  // карточка конца: картинка съезжает вниз, верх — под логотип; край растворяется в поле по мере сдвига
  const sl = clip.slide ? interpolate(frame, [clip.slide.at, clip.slide.at + clip.slide.frames], [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: ease('move')}) : 0;
  const place = (k: number) => drop(clip, k) + (clip.slide ? clip.slide.px * sl : 0);
  let offY = place(scale);
  const mask = clip.fillColor ? fillMask(clip.slide && !clip.offsetY ? sl : 1) : undefined;

  const tin = clip.transitionIn;
  if (tin && tin.type === 'snap' && frame < tin.frames) {
    const p = interpolate(frame, [0, tin.frames], [0, 1], {easing: ease('enter'), extrapolateRight: 'clamp'});
    // действие идёт дальше без пропуска — от того места, где стоял кадр; с пропуском — новая крупность сразу, посадка 4 %
    const a = prev && !tin.jump ? endPose(prev, fps) : {scale: scale * 1.04, tx, ty, rot, off: place(scale * 1.04)};
    scale = a.scale + (scale - a.scale) * p;
    tx = a.tx + (tx - a.tx) * p;
    ty = a.ty + (ty - a.ty) * p;
    rot = a.rot + (rot - a.rot) * p;
    offY = a.off + (offY - a.off) * p;
  } else if (tin && tin.type !== 'cut' && frame < tin.frames) {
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
      scale *= 1 + (tin.by ?? 0.12) * (1 - p);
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
  let bright = 1;
  // zoom_blur / zoom_spin (владелец 06.12: «переходы качественнее и энергичнее»): радиальный смаз — несколько
  // слоёв кадра с нарастающим масштабом (streak), лёгкое гауссово смягчение, вспышка света к склейке;
  // у zoom_spin ещё поворот 8° (в сторону склейки и обратно) — масштаб всегда перекрывает углы кадра
  let streak = 0;
  let streakX = 0;                         // рывок вбок: слои смаза сдвинуты по горизонтали (знак — куда тянется след)
  const zoomT = (t?: {type: string}) => !!t && (t.type === 'zoom_blur' || t.type === 'zoom_spin');
  if (tin && zoomT(tin) && frame < tin.frames) {
    // выход из наезда: быстро в начале, мягкая посадка (кривая enter)
    const p = interpolate(frame, [0, tin.frames], [0, 1], {easing: ease('enter'), extrapolateRight: 'clamp'});
    scale *= 1 + 0.36 * (1 - p);
    streak = 1 - p;
    blur = Math.max(blur, 7 * (1 - p));
    bright = 1 + 0.26 * (1 - p);
    if (tin.type === 'zoom_spin') rot = -8 * (1 - p);
  }
  // рывок вбок (whip_blur): входящий прилетает со стороны dir и тормозит; кадр на время рывка до 116 % (сдвиг 7 %)
  if (tin && tin.type === 'whip_blur' && frame < tin.frames) {
    const p = interpolate(frame, [0, tin.frames], [0, 1], {easing: ease('enter'), extrapolateRight: 'clamp'});
    const d = tin.dir ?? 1;
    tx += d * 7 * (1 - p);
    scale *= 1 + 0.16 * (1 - p);
    streak = 1 - p;
    streakX = d;
    blur = Math.max(blur, 5 * (1 - p));
  }
  const tout = clip.transitionOut;
  if (tout && zoomT(tout) && frame >= total - tout.frames) {
    // разгон в наезд (кривая exit: медленно → быстро), к склейке — пик смаза и света
    const q = interpolate(frame, [total - tout.frames, total - 1], [0, 1], {easing: ease('exit'),
      extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    scale *= 1 + 0.36 * q;
    streak = Math.max(streak, q);
    blur = Math.max(blur, 7 * q);
    bright = Math.max(bright, 1 + 0.26 * q);
    if (tout.type === 'zoom_spin') rot = 8 * q;
  }
  if (tout && tout.type === 'whip_blur' && frame >= total - tout.frames) {
    // уходящий срывается в сторону −dir (кривая exit: медленно → быстро), к склейке — пик смаза
    const q = interpolate(frame, [total - tout.frames, total - 1], [0, 1], {easing: ease('exit'),
      extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const d = tout.dir ?? 1;
    tx -= d * 7 * q;
    scale *= 1 + 0.16 * q;
    streak = Math.max(streak, q);
    streakX = -d;
    blur = Math.max(blur, 5 * q);
  }
  if (!(tin && tin.type === 'snap' && frame < tin.frames)) offY = place(scale);   // толчок и смаз — от той же строки
  // «текст за чехлом»: тот же план и те же трансформации, только чехол (альфа SAM 2.1) поверх текста.
  // На кадрах перехода (смаз, вспышка, размытие) чехол поверх не кладём — текст просто сверху, как обычно.
  if (matte) {
    if (!clip.matte || frame < (clip.matteFrom ?? 0) || streak > 0.06 || blur > 0.3 || bright > 1.005 || opacity < 0.999) return null;
    const mv = (
      <OffthreadVideo src={staticFile(clip.matte)} startFrom={clip.startFrom ?? 0} muted transparent
        style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${scale})`}} />
    );
    return (
      <AbsoluteFill style={{transform: `translate(${tx}%, ${ty}%) translateY(${offY}px)${
        Math.abs(rot) > 0.01 ? ` rotate(${rot.toFixed(2)}deg)` : ''}`}}>
        {clip.freeze ? <Freeze frame={Math.max(0, clip.durationInFrames - 1)}>{mv}</Freeze> : mv}
      </AbsoluteFill>
    );
  }
  // слои смаза: тот же кадр крупнее на 4.5 % × k, всё прозрачнее (только на кадрах перехода)
  const STREAKS = streak > 0.06 ? [1, 2, 3, 4] : [];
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
        transform: `translate(${tx}%, ${ty}%) translateY(${offY}px)${Math.abs(rot) > 0.01 ? ` rotate(${rot.toFixed(2)}deg)` : ''}`,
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
            ...(mask ? {maskImage: mask, WebkitMaskImage: mask} : {})}}
        />
        </Freeze>
      ) : (
      <>
      <OffthreadVideo
        src={staticFile(clip.src)}
        startFrom={clip.startFrom ?? 0}
        muted
        style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${scale})`,
          // уменьшенный кадр на поле того же цвета: верхний край растворяется в поле, без шва
          ...(mask ? {maskImage: mask, WebkitMaskImage: mask} : {})}}
      />
      {STREAKS.map((k) => (
        <OffthreadVideo key={k} src={staticFile(clip.src)} startFrom={clip.startFrom ?? 0} muted
          style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover',
            transform: streakX
              ? `translateX(${(streakX * 1.8 * streak * k).toFixed(3)}%) scale(${scale.toFixed(4)})`
              : `scale(${(scale * (1 + 0.045 * streak * k)).toFixed(4)})`, opacity: 0.42 / (k + 0.6),
            ...(mask ? {maskImage: mask, WebkitMaskImage: mask} : {})}} />
      ))}
      </>
      )}
    </AbsoluteFill>
  );
  // поле — на весь кадр и не сдвигается вместе с картинкой
  return clip.fillColor ? (
    <AbsoluteFill style={{backgroundColor: clip.fillColor, backgroundImage: clip.fillGradient, opacity}}>{inner}</AbsoluteFill>
  ) : inner;
};

/** Push / whip с настоящим размытием движения — только на кадрах перехода (§4.3), чтобы не раздувать рендер. */
const WithBlur: React.FC<{clip: ClipSpec; prev?: ClipSpec}> = ({clip, prev}) => {
  const frame = useCurrentFrame();
  const tin = clip.transitionIn, tout = clip.transitionOut;
  const moving = (t?: {type: string; frames: number}) => t && (t.type === 'push' || t.type === 'whip');
  const inT = moving(tin) && frame < tin!.frames;
  const outT = moving(tout) && frame >= clip.durationInFrames - tout!.frames;
  if (!clip.camera?.motionBlur || !(inT || outT)) return <Clip clip={clip} prev={prev} />;
  return (
    <CameraMotionBlur samples={clip.camera.motionBlur} shutterAngle={180}>
      <Clip clip={clip} prev={prev} />
    </CameraMotionBlur>
  );
};

export const ClipLayer: React.FC<{clips: ClipSpec[]}> = ({clips}) => (
  <AbsoluteFill style={{backgroundColor: '#000', overflow: 'hidden'}}>
    {clips.map((c, i) => (
      <Sequence key={i} from={c.from} durationInFrames={c.durationInFrames} layout="none">
        <WithBlur clip={c} prev={clips[i - 1]} />
      </Sequence>
    ))}
  </AbsoluteFill>
);

/** Чехол поверх текста (движки качества, этап C §4.2): только планы с альфа-маской SAM 2.1. */
export const MatteLayer: React.FC<{clips: ClipSpec[]}> = ({clips}) => (
  <AbsoluteFill style={{overflow: 'hidden', pointerEvents: 'none'}}>
    {clips.map((c, i) => !c.matte ? null : (
      <Sequence key={i} from={c.from} durationInFrames={c.durationInFrames} layout="none">
        <Clip clip={c} matte prev={clips[i - 1]} />
      </Sequence>
    ))}
  </AbsoluteFill>
);
