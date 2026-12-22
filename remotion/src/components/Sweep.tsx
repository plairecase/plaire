import React from 'react';
import {AbsoluteFill, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {H, W} from '../brand';
import type {SweepSpec} from '../types';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
// чёрный 3D-чехол в тёплом свете сцены — с рыжими краями, и рядом с настоящим чехлом в том же кадре он читался как
// коричневый (репетиция 23.12). Тон убираем только у 3D-модели, кадры владельца не трогаем
const BLACK = 'saturate(0.35)';
// смаз движения: копии чехла в пределах «выдержки» кадра (CSS не умеет направленный blur); края смаза — прозрачнее,
// чтобы не было чётких «двойников» (предпросмотр 19.12: тиснение читалось дважды)
const TAPS: [number, number][] = [[-0.5, 0.18], [-0.33, 0.26], [-0.17, 0.4], [0, 1], [0.17, 0.4], [0.33, 0.26],
  [0.5, 0.18]];

/** 3D-пролёт (владелец 19.12): реалистичный чехол Blender без фона пролетает через кадр от края до края на склейке —
 *  целиком, размером как в обычном плане (владелец 19.12 днём: «3д пролёт странный, сделай чтобы чехол был полного
 *  размера при переходе»; до этого чехол в 4–5 раз закрывал кадр, и была видна только кожа). Чехол чуть наклонён по
 *  ходу и на склейке «подлетает» к камере; фон под ним рвётся в ту же сторону (whip_blur у планов). Тень из альфы
 *  клипа обрезана (crop). Позу настоящего чехла повторять не нужно — пролёт встаёт и между планами разного цвета. */
const SweepOne: React.FC<{s: SweepSpec}> = ({s}) => {
  const frame = useCurrentFrame();
  const d = Math.max(2, s.dur);
  const dir = s.dir ?? 1;
  const cx = s.cx ?? 0.5;
  const cy = s.cy ?? 0.5;
  const S = s.scale ?? 1;
  const x0 = s.x0 ?? (W / 2 + 0.34 * W * S + 40);
  const y0 = s.y0 ?? 0;
  const [c0, c1] = s.crop ?? [0, 1];
  const at = (f: number) => {
    const t = interpolate(f, [0, d - 1], [0, 1], clamp);
    const k = 1 - Math.abs(2 * t - 1);                    // 0 по краям, 1 на склейке
    return {x: interpolate(t, [0, 1], [x0, -x0]) * dir, y: y0 + 40 * (1 - k) - 20,
      sc: S * (0.9 + 0.12 * k), rot: interpolate(t, [0, 1], [-7, 7]) * dir};
  };
  return (
    <AbsoluteFill style={{pointerEvents: 'none', filter: `blur(1px)${s.color === 'black' ? ` ${BLACK}` : ''}`}}>
      {TAPS.map(([dt, op], i) => {
        const q = at(frame + dt);
        return (
          <AbsoluteFill key={i} style={{opacity: op,
            transformOrigin: `${(cx * 100).toFixed(2)}% ${(cy * 100).toFixed(2)}%`,
            transform: `translate(${(q.x + (0.5 - cx) * W).toFixed(1)}px, ${(q.y + (0.5 - cy) * H).toFixed(1)}px) `
              + `rotate(${q.rot.toFixed(2)}deg) scale(${q.sc.toFixed(4)})`}}>
            <OffthreadVideo src={staticFile(s.src)} startFrom={s.startFrom ?? 0} muted transparent
              style={{width: '100%', height: '100%', objectFit: 'cover',
                clipPath: `inset(${(c0 * 100).toFixed(2)}% 0 ${((1 - c1) * 100).toFixed(2)}% 0)`}} />
          </AbsoluteFill>
        );
      })}
    </AbsoluteFill>
  );
};

/** 3D-переход целиком из Blender (владелец 22.12: «разнообразие 3д роликов с 3д переходами»): чехол зависает, шлёпается
 *  на кадр, чехлы волной или створками закрывают его, чехол раскрывается на лету. Вес, смаз и тени — в клипе; здесь
 *  только положить его поверх съёмки так, чтобы его кадр склейки совпал со склейкой. */
const SweepFull: React.FC<{s: SweepSpec}> = ({s}) => (
  <AbsoluteFill style={{pointerEvents: 'none'}}>
    <OffthreadVideo src={staticFile(s.src)} startFrom={s.startFrom ?? 0} muted transparent
      style={{width: '100%', height: '100%', objectFit: 'cover'}} />
  </AbsoluteFill>
);

export const SweepLayer: React.FC<{sweeps: SweepSpec[]}> = ({sweeps}) => (
  <>
    {sweeps.map((s, i) => (
      <Sequence key={`sw${i}`} from={s.full ? s.at - (s.pre ?? 0) : Math.max(0, s.at - Math.floor(s.dur / 2))}
        durationInFrames={s.dur} layout="none">
        {s.full ? <SweepFull s={s} /> : <SweepOne s={s} />}
      </Sequence>
    ))}
  </>
);
