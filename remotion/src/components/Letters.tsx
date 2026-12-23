import React, {useLayoutEffect, useRef, useState} from 'react';
import {continueRender, delayRender} from 'remotion';
import {fontsReady} from '../fonts';
import type {MotionSpec} from '../types';

/** Буквы живут вместе с чехлом (владелец 22.12: «Хочу больше motion текста… Используй прошлый тип текста»). Буквы плоские,
 *  шрифт и место надписи прежние — новое только движение, и у него есть причина:
 *    into_case — вопрос затягивает в чехол: буквы собираются над ним и уходят внутрь, ближние первыми;
 *    from_case — ответ вылетает из раскрытого чехла, буква за буквой, и садится на место; последняя — в долю;
 *    click_in  — развязка поднимается из строки, а точка прилетает от чехла и встаёт ровно на щелчок.
 *  Remotion рисует кадры вразбивку, поэтому пружины — формулой от времени. Быстрые буквы смазаны, как в камере; севшая
 *  буква стоит (17.12: «убери тряску текста»). Когда всё стоит, строку рисует обычная вёрстка MotionText: места букв
 *  сняты с неё же, подмены не видно. */

export type Home = {ch: string; x: number; y: number; w: number; h: number; word: number};
type Pose = {x: number; y: number; r: number; s: number; a: number};

const DOT_S = 0.3;            // точка летит от чехла (planner/flight.DOT_S)
const DOT_K = 3.2;            // у чехла точка размером с кнопку магнита
const SHUTTER = 0.3;          // выдержка, доля кадра: смаз есть, а буква на лету ещё буква
const SMEAR_PX = 5;           // шаг копий смаза, px

/** Пружина массы 1 из покоя: 0 → 1; w — рад/с, z — затухание (меньше 1 — с лёгким перелётом). */
const springAt = (t: number, w: number, z: number) => {
  if (t <= 0) return 0;
  const d = w * Math.sqrt(1 - z * z);
  return 1 - Math.exp(-z * w * t) * (Math.cos(d * t) + ((z * w) / d) * Math.sin(d * t));
};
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

export const isFlight = (m: MotionSpec) =>
  m.enter.preset === 'from_case' || m.enter.preset === 'click_in' || m.exit?.preset === 'into_case';

/** Летят ли буквы в этом кадре (иначе строку рисует MotionText). */
export const inFlight = (m: MotionSpec, frame: number) =>
  ((m.enter.preset === 'from_case' || m.enter.preset === 'click_in') && frame < (m.enter.rest ?? m.enter.land))
  || (m.exit?.preset === 'into_case' && frame >= m.exit.start);

/** Позы букв надписи в момент sec (с от её начала); null — буквы ещё нет. left, top — угол блока надписи, px. */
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
  const e = m.enter;
  const x = m.exit;
  const e0 = e.start / fps;
  const e1 = e.land / fps;
  const [ix, iy] = [(e.from?.[0] ?? 540) - left, (e.from?.[1] ?? 1150) - top];
  const [ox, oy] = [(x?.to?.[0] ?? 540) - left, (x?.to?.[1] ?? 1150) - top];
  const near = at.map((p, j) => ({j, d: Math.hypot(p.cx - ox, p.cy - oy)})).sort((a, b) => a.d - b.d);
  const turn: number[] = [];
  near.forEach(({j}, k) => {
    turn[j] = n > 1 ? k / (n - 1) : 0;                                      // ближние к чехлу уходят первыми
  });
  const dot = e.preset === 'click_in' && n > 1 && /[.!?]/.test(homes[n - 1].ch) ? n - 1 : -1;

  return (j: number, sec: number): Pose | null => {
    const p = at[j];
    if (x?.preset === 'into_case' && sec >= x.start / fps) {
      const X = (x.end - x.start) / fps;
      const D = 0.62 * X;
      const u = clamp01((sec - x.start / fps - turn[j] * (X - D)) / D);
      const ex = u * u * (3 - 2 * u);
      const ey = u * u - 0.1 * Math.sin(Math.PI * u) * (1 - u);              // сначала собирается, потом срывается вниз
      return {x: (ox + (p.cx - mid[j]) * 0.2 - p.cx) * ex, y: (oy - p.cy) * ey, r: 12 * fan[j] * ex,
        s: 1 - 0.55 * Math.max(0, ey), a: u > 0.88 ? (1 - u) / 0.12 : 1};
    }
    if (e.preset === 'from_case') {
      const t = sec - e0 - (e.gap ?? 0) * j;
      if (t <= 0) return null;
      const px = springAt(t, 12, 0.82);
      const py = springAt(t, 14.5, 0.8);
      return {x: (ix + (p.cx - mid[j]) * 0.22 - p.cx) * (1 - px), y: (iy - p.cy) * (1 - py), r: -11 * fan[j] * (1 - px),
        s: 0.45 + 0.55 * springAt(t, 13, 0.9), a: clamp01(t / 0.05)};
    }
    if (e.preset === 'click_in') {
      if (j === dot) {
        const u = clamp01((sec - e1 + DOT_S) / DOT_S);
        if (u <= 0) return null;
        const q = u ** 2.2;                                                  // разгоняется к месту, как к магниту, и встаёт
        return {x: (ix - p.cx) * (1 - u) * (1 + 0.5 * u), y: (iy - p.cy) * (1 - q), r: 0, s: DOT_K + (1 - DOT_K) * q,
          a: clamp01(u / 0.2)};
      }
      const t = sec - e0 - (e.gap ?? 0) * j;
      if (t <= 0) return null;
      return {x: 0, y: 0.62 * homes[j].h * (1 - springAt(t, 17, 0.86)), r: 0, s: 1, a: clamp01(t / 0.12)};
    }
    return {x: 0, y: 0, r: 0, s: 1, a: 1};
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
        if (!now) return null;
        const was = pose(j, sec - SHUTTER / fps) ?? now;
        const far = Math.hypot(now.x - was.x, now.y - was.y) + Math.abs(now.s - was.s) * h.h;
        const n = Math.min(18, Math.max(1, Math.round(far / SMEAR_PX)));
        // n копий вдоль пути за выдержку: вместе — почти непрозрачная буква со смазом по движению
        const each = n === 1 ? 1 : 1 - 0.04 ** (1 / n);
        return Array.from({length: n}, (_, i) => {
          const p = n === 1 ? now : pose(j, sec - (SHUTTER / fps) * (i / (n - 1))) ?? now;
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
