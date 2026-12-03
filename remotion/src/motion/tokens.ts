// Токены движения — только отсюда (docs/apple-motion.md §2). Источник: brand/motion.json.
import {Easing} from 'remotion';
import tokens from '../../../brand/motion.json';

export type EaseName = keyof typeof tokens.ease;
export type SpringName = keyof typeof tokens.spring;
export type AppleSpringParams = {duration: number; bounce: number};

export const TOKENS = tokens;
export const TIMING = tokens.timing;
export const REST_THRESHOLD = tokens.rest_threshold;

const curves = Object.fromEntries(
  Object.entries(tokens.ease).map(([k, v]) => [k, Easing.bezier(v[0], v[1], v[2], v[3])]),
) as Record<EaseName, (t: number) => number>;

/** Кривая по имени токена. Линейная — только для дрейфа камеры (`Easing.linear` там явно). */
export const ease = (name: EaseName) => curves[name];

export const springParams = (preset: SpringName | AppleSpringParams): AppleSpringParams =>
  typeof preset === 'string' ? tokens.spring[preset] : preset;
