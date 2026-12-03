// Юнит-тест токенов и пружин (docs/apple-motion.md §2). Запуск: npm run test:motion
import assert from 'node:assert/strict';
import {appleConfig, appleSpring, ease, overshoot, springFrames, startForLanding, TOKENS} from '../src/motion';

const ok = (name: string, fn: () => void) => {
  fn();
  console.log('ok', name);
};

ok('bounce 0 — без перелёта', () => assert.ok(overshoot('smooth') < 1e-4));
ok('snappy (0.15) — перелёт ≤ 3 %', () => assert.ok(overshoot('snappy') <= 0.03));
ok('magnet — перелёт ≤ 8 %', () => assert.ok(overshoot('magnet') <= 0.08));
for (const name of Object.keys(TOKENS.spring) as (keyof typeof TOKENS.spring)[]) {
  // У критически затухающей пружины (bounce 0) по формулам Apple отклонение 0.6 % достигается за 1.154·duration
  // ((1 + u)·e^(−u) = 0.006 → u = 7.25 = 2π · 1.154) — поэтому допуск 16 %, а не ровно 15 %.
  ok(`${name}: длительность до покоя ≈ duration ± 16 %`, () => {
    const d = TOKENS.spring[name].duration;
    const real = springFrames(name, 240) / 240;
    assert.ok(Math.abs(real / d - 1) <= 0.16, `${name}: ${real.toFixed(3)} с при duration ${d}`);
  });
}
ok('формулы Apple → Remotion', () => {
  const c = appleConfig({duration: 0.5, bounce: 0});
  assert.ok(Math.abs(c.stiffness - (2 * Math.PI / 0.5) ** 2) < 1e-9);
  assert.ok(Math.abs(c.damping - 2 * Math.sqrt(c.stiffness)) < 1e-9);   // bounce 0 = критическое затухание
});
ok('посадка на долю: в кадр доли элемент стоит', () => {
  const fps = 30, land = 45, start = startForLanding(land, 'snappy', fps);
  assert.ok(start < land);
  assert.ok(Math.abs(appleSpring({frame: land, fps, preset: 'snappy', delay: start}) - 1) < 0.01);
});
ok('кривые: старт 0, конец 1, enter быстрый старт', () => {
  for (const k of Object.keys(TOKENS.ease) as (keyof typeof TOKENS.ease)[]) {
    assert.ok(Math.abs(ease(k)(0)) < 1e-6 && Math.abs(ease(k)(1) - 1) < 1e-6, k);
  }
  assert.ok(ease('enter')(0.2) > 0.5 && ease('exit')(0.2) < 0.1);
});
