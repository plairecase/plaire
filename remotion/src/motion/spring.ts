// Пружины Apple (duration + bounce) → конфиг spring() Remotion (docs/apple-motion.md §2):
//   stiffness = (2π / duration)², damping = 4π · (1 − bounce) / duration, mass = 1.
// bounce = 0 — критическое затухание (без перелёта); 0.15 — перелёт ≈ 0.6 %; 0.25 — ≈ 2.8 %.
import {measureSpring, spring} from 'remotion';
import {AppleSpringParams, REST_THRESHOLD, SpringName, springParams} from './tokens';

export const appleConfig = (preset: SpringName | AppleSpringParams) => {
  const {duration, bounce} = springParams(preset);
  if (duration <= 0 || bounce < 0 || bounce >= 1) throw new Error(`пружина вне допустимого: ${duration}/${bounce}`);
  return {
    mass: 1,
    stiffness: (2 * Math.PI / duration) ** 2,
    damping: (4 * Math.PI * (1 - bounce)) / duration,
    overshootClamping: false,
  };
};

/** 0 → 1 (или from → to) на пружине из токенов; delay — в кадрах. */
export const appleSpring = ({frame, fps, preset, delay = 0, from = 0, to = 1}: {
  frame: number; fps: number; preset: SpringName | AppleSpringParams; delay?: number; from?: number; to?: number;
}) => spring({frame: frame - delay, fps, config: appleConfig(preset), from, to});

/** Кадров до покоя (отклонение < rest_threshold от цели). */
export const springFrames = (preset: SpringName | AppleSpringParams, fps: number) =>
  measureSpring({fps, config: appleConfig(preset), threshold: REST_THRESHOLD});

/** Посадка в сетку темпа (§2): элемент встаёт ровно на кадр доли — старт считаем назад от посадки. */
export const startForLanding = (landFrame: number, preset: SpringName | AppleSpringParams, fps: number) =>
  landFrame - springFrames(preset, fps);

/** Перелёт пружины, доля от пути (для проверки и timeline.json). */
export const overshoot = (preset: SpringName | AppleSpringParams, fps = 240) => {
  let mx = 0;
  const n = springFrames(preset, fps) * 2 + 10;
  for (let f = 0; f <= n; f++) mx = Math.max(mx, appleSpring({frame: f, fps, preset}));
  return Math.max(0, mx - 1);
};
