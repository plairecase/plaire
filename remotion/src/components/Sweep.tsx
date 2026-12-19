import React from 'react';
import {AbsoluteFill, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {H, W} from '../brand';
import type {SweepSpec} from '../types';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
// смаз движения: несколько копий чехла в пределах «выдержки» кадра (CSS не умеет направленный blur)
const TAPS = [-0.42, -0.21, 0, 0.21, 0.42];

/** 3D-пролёт (владелец 19.12): реалистичный чехол Blender без фона крупно проносится по диагонали — ближе к камере
 *  в середине (крупнее), на склейке закрывает кадр целиком. Позу настоящего чехла повторять не нужно — поэтому
 *  пролёт встаёт и между планами разного цвета (Three.js-переход садился в позу B с допуском 5° и не вставал). */
const SweepOne: React.FC<{s: SweepSpec}> = ({s}) => {
  const frame = useCurrentFrame();
  const d = Math.max(2, s.dur);
  const dir = s.dir ?? 1;
  const cx = s.cx ?? 0.5;
  const cy = s.cy ?? 0.5;
  const at = (f: number) => {
    const t = interpolate(f, [0, d - 1], [0, 1], clamp);
    const k = 1 - Math.abs(2 * t - 1);                    // 0 по краям, 1 на склейке
    const x = interpolate(t, [0, 1], [1.05 * W, -1.05 * W]) * dir;
    const y = interpolate(t, [0, 1], [0.62 * H, -0.62 * H]);
    const sc = (s.scale ?? 3.3) * (0.62 + 0.38 * k);
    const rot = interpolate(t, [0, 1], [-24, 18]) * dir;
    return {x, y, sc, rot};
  };
  return (
    <AbsoluteFill style={{pointerEvents: 'none', filter: 'blur(2.5px)'}}>
      {TAPS.map((dt, i) => {
        const q = at(frame + dt);
        return (
          <AbsoluteFill key={i} style={{opacity: i === 2 ? 1 : 0.42,
            transformOrigin: `${(cx * 100).toFixed(2)}% ${(cy * 100).toFixed(2)}%`,
            transform: `translate(${(q.x + (0.5 - cx) * W).toFixed(1)}px, ${(q.y + (0.5 - cy) * H).toFixed(1)}px) `
              + `rotate(${q.rot.toFixed(2)}deg) scale(${q.sc.toFixed(4)})`}}>
            <OffthreadVideo src={staticFile(s.src)} startFrom={s.startFrom ?? 0} muted transparent
              style={{width: '100%', height: '100%', objectFit: 'cover'}} />
          </AbsoluteFill>
        );
      })}
    </AbsoluteFill>
  );
};

export const SweepLayer: React.FC<{sweeps: SweepSpec[]}> = ({sweeps}) => (
  <>
    {sweeps.map((s, i) => (
      <Sequence key={`sw${i}`} from={Math.max(0, s.at - Math.floor(s.dur / 2))} durationInFrames={s.dur} layout="none">
        <SweepOne s={s} />
      </Sequence>
    ))}
  </>
);
