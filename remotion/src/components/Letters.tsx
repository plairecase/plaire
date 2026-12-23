import React, {useLayoutEffect, useRef, useState} from 'react';
import {continueRender, delayRender} from 'remotion';
import {fontsReady} from '../fonts';
import type {MotionSpec} from '../types';

/** Надпись, которую прочли, затягивает в чехол: буквы собираются над ним и уходят вниз, внутрь, ближние первыми
 *  (владелец 22.12: «Хочу больше motion текста, чтобы он мог быть и сзади чехла»). Буквы плоские, шрифт и место надписи
 *  прежние. Появляются надписи на месте (MotionText): «не хочу чтобы он поднимался», 23.12.
 *  Remotion рисует кадры вразбивку, поэтому движение — формулой от времени. Быстрые буквы смазаны, как в камере. Пока
 *  надпись стоит, строку рисует обычная вёрстка MotionText: места букв сняты с неё же, подмены не видно. */

export type Home = {ch: string; x: number; y: number; w: number; h: number; word: number};
type Pose = {x: number; y: number; r: number; s: number; a: number};

const SHUTTER = 0.3;          // выдержка, доля кадра: смаз есть, а буква на лету ещё буква
const SMEAR_PX = 5;           // шаг копий смаза, px

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

const measure = (root: HTMLElement): Home[] => {
  const b = root.getBoundingClientRect();
  const k = root.offsetWidth / (b.width || 1);             // предпросмотр в Studio уменьшен
  const out: Home[] = [];
  root.querySelectorAll<HTMLElement>('[data-w]').forEach((el) => {
    const t = el.firstChild as Text | null;
    const box = el.getBoundingClientRect();
    for (let j = 0; t && j < t.data.length; j++) {
      const r = document.createRange();
      r.setStart(t, j);
      r.setEnd(t, j + 1);
      const c = r.getBoundingClientRect();
      out.push({ch: t.data[j], x: (c.left - b.left) * k, y: (box.top - b.top) * k, w: c.width * k, h: box.height * k,
        word: Number(el.dataset.w)});
    }
  });
  return out;
};

/** Места букв в настоящей вёрстке (кернинг, переносы). Кадр не снимается, пока они не измерены. */
export const useHomes = (on: boolean, key: string) => {
  const ref = useRef<HTMLDivElement>(null);
  const [homes, setHomes] = useState<Home[] | null>(null);
  useLayoutEffect(() => {
    if (!on) return undefined;
    const handle = delayRender('места букв');
    let live = true;
    fontsReady.then(() => {
      if (live && ref.current) setHomes(measure(ref.current));
      continueRender(handle);
    });
    return () => {
      live = false;
      continueRender(handle);
    };
  }, [on, key]);
  return {ref, homes};
};

export const isFlight = (m: MotionSpec) => m.exit?.preset === 'into_case';

/** Летят ли буквы в этом кадре (иначе строку рисует MotionText). */
export const inFlight = (m: MotionSpec, frame: number) => m.exit?.preset === 'into_case' && frame >= m.exit.start;

/** Позы букв надписи в момент sec (с от её начала). left, top — угол блока надписи, px. */
export const poses = (homes: Home[], m: MotionSpec, fps: number, left: number, top: number) => {
  const n = homes.length;
  const at = homes.map((h) => ({cx: h.x + h.w / 2, cy: h.y + h.h / 2}));
  const rows = new Map<number, number[]>();
  homes.forEach((h, j) => rows.set(Math.round(h.y), [...(rows.get(Math.round(h.y)) ?? []), j]));
  const mid: number[] = [];
  const fan: number[] = [];
  rows.forEach((js) => {
    const c = (at[js[0]].cx + at[js[js.length - 1]].cx) / 2;
    js.forEach((j, i) => {
      mid[j] = c;
      fan[j] = js.length > 1 ? (2 * i) / (js.length - 1) - 1 : 0;           // −1 … 1: место буквы в строке
    });
  });
  const x = m.exit;
  const [ox, oy] = [(x?.to?.[0] ?? 540) - left, (x?.to?.[1] ?? 1150) - top];
  const near = at.map((p, j) => ({j, d: Math.hypot(p.cx - ox, p.cy - oy)})).sort((a, b) => a.d - b.d);
  const turn: number[] = [];
  near.forEach(({j}, k) => {
    turn[j] = n > 1 ? k / (n - 1) : 0;                                      // ближние к чехлу уходят первыми
  });

  return (j: number, sec: number): Pose => {
    if (x?.preset !== 'into_case' || sec < x.start / fps) return {x: 0, y: 0, r: 0, s: 1, a: 1};
    const p = at[j];
    const X = (x.end - x.start) / fps;
    const D = 0.62 * X;
    const u = clamp01((sec - x.start / fps - turn[j] * (X - D)) / D);
    const ex = u * u * (3 - 2 * u);
    const ey = u * u;                                                        // срывается вниз, всё быстрее
    return {x: (ox + (p.cx - mid[j]) * 0.2 - p.cx) * ex, y: (oy - p.cy) * ey, r: 12 * fan[j] * ex,
      s: 1 - 0.55 * ey, a: u > 0.88 ? (1 - u) / 0.12 : 1};
  };
};

export const Letters: React.FC<{homes: Home[]; m: MotionSpec; frame: number; fps: number; left: number; top: number;
  colorOf: (h: Home) => string | undefined}> = ({homes, m, frame, fps, left, top, colorOf}) => {
  const pose = poses(homes, m, fps, left, top);
  const sec = frame / fps;
  return (
    <>
      {homes.map((h, j) => {
        const now = pose(j, sec);
        const was = pose(j, sec - SHUTTER / fps);
        const far = Math.hypot(now.x - was.x, now.y - was.y) + Math.abs(now.s - was.s) * h.h;
        const n = Math.min(18, Math.max(1, Math.round(far / SMEAR_PX)));
        // n копий вдоль пути за выдержку: вместе — почти непрозрачная буква со смазом по движению
        const each = n === 1 ? 1 : 1 - 0.04 ** (1 / n);
        return Array.from({length: n}, (_, i) => {
          const p = n === 1 ? now : pose(j, sec - (SHUTTER / fps) * (i / (n - 1)));
          return (
            <span key={`${j}.${i}`} style={{position: 'absolute', left: h.x, top: h.y, height: h.h, lineHeight: `${h.h}px`,
              whiteSpace: 'pre', color: colorOf(h), opacity: p.a * each, transformOrigin: `${(h.w / 2).toFixed(2)}px 50%`,
              transform: `translate(${p.x.toFixed(2)}px, ${p.y.toFixed(2)}px) rotate(${p.r.toFixed(2)}deg) scale(${p.s.toFixed(4)})`}}>
              {h.ch}
            </span>
          );
        });
      })}
    </>
  );
};
