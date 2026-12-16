import React from 'react';
import {AbsoluteFill, Freeze, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT, H, W} from '../brand';
import {DISPLAY_FAMILY} from '../fonts';
import {ease} from '../motion';
import type {FlashSpec, StageSpec} from '../types';
import {Wordmark} from './Wordmark';

/** Сцена под reference владельца (16.12: «крупная типографика, чехол на цветных фонах, выноски, финал с логотипом»):
 *  цветное поле бренда → крупное слово → 3D-чехол без фона (Blender, webm с альфой и тенью) поверх слова → выноски
 *  к деталям по точкам из рендера → логотип в финале. Кадры реального плана под сценой не видны.
 *  Слово стоит над чехлом и заходит за него нижней четвертью букв (QC 16.12: глубже — читается как обрезанное). */

const FAMILY = `'${DISPLAY_FAMILY}', ${FONT}`;
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const lerp = (f: number, a: number, b: number, from = 0, to = 1, e = ease('enter')) =>
  interpolate(f, [a, Math.max(b, a + 0.001)], [from, to], {...clamp, easing: e});

// чехол в кадре рендера (камера cut_*: 3.6 м, 75 мм): верх и низ при покое, доли высоты кадра
const CASE_TOP = 627 / 1920;
const CASE_HALF = (1289 - 627) / 1920 / 2;

/** Размер крупного слова: самая длинная строка во всю ширину зоны текста, не больше max. */
const bigSize = (lines: string[], width: number, max: number) => {
  const longest = Math.max(...lines.map((l) => l.length), 1);
  return Math.round(Math.min(max, width / (0.56 * longest)));
};

const BigWords: React.FC<{text: string; frame: number; fps: number; total: number; color: string; bottom: number;
  animateIn: boolean; exitAt: number}> = ({text, frame, fps, total, color, bottom, animateIn, exitAt}) => {
  const lines = text.split(' / ');
  const size = bigSize(lines, 940, lines.length > 1 ? 168 : 210);
  const lh = Math.round(size * 0.96);
  let k = 0;
  const unit = Math.round(0.09 * fps);
  return (
    <div style={{position: 'absolute', left: 0, width: W, top: bottom - lh * lines.length, textAlign: 'center',
      fontFamily: FAMILY, fontWeight: 700, fontSize: size, lineHeight: `${lh}px`, letterSpacing: '-0.045em',
      color}}>
      {lines.map((ln, li) => (
        <div key={li} style={{overflow: 'visible', whiteSpace: 'nowrap'}}>
          {ln.split(' ').filter(Boolean).map((w, wi) => {
            const i = k++;
            // слова влетают снизу по очереди (кинетика Lipton / iPhone 13); у хука — целиком с кадра 0
            const p = animateIn ? lerp(frame, i * unit, i * unit + Math.round(0.42 * fps)) : 1;
            // уход: слова уезжают вверх с расфокусом перед сменой плана
            const q = lerp(frame, exitAt + i * 2, Math.min(total, exitAt + i * 2 + Math.round(0.22 * fps)), 0, 1,
              ease('exit'));
            const y = (1 - p) * 70 - q * 60;
            const blur = (1 - p) * 12 + q * 14;
            return (
              <span key={wi} style={{display: 'inline-block', marginRight: '0.2em', transform: `translateY(${y}%)`,
                opacity: p * (1 - q), filter: blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : undefined}}>{w}</span>
            );
          })}
        </div>
      ))}
    </div>
  );
};

type Pt = [number, number, boolean];

const Callouts: React.FC<{spec: StageSpec; frame: number; fps: number; clipFrame: number; top: number;
  place: (p: Pt) => [number, number]}> = ({spec, frame, fps, clipFrame, top, place}) => {
  const pts = spec.points ?? {};
  const row = pts[String(clipFrame)] ?? pts[String(Math.max(1, clipFrame - 1))];
  if (!row) return null;
  return (
    <svg width={W} height={H} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
      {(spec.callouts ?? []).map((c, i) => {
        const pt = row[c.feature] as Pt | undefined;
        if (!pt) return null;
        const t0 = c.at;
        // видна ли деталь сейчас: выноска гаснет, если деталь ушла за чехол
        const seenNow = pt[2] ? 1 : 0;
        const pIn = lerp(frame, t0, t0 + Math.round(0.5 * fps));
        const vis = pIn * (seenNow ? 1 : 0.0);
        if (vis < 0.01) return null;
        const [x, y] = place(pt);
        const left = c.side === 'left';
        const ex = left ? 130 : W - 130;             // конец линии у края зоны текста
        // подпись — над чехлом, не на коже (читается на поле), с шагом, если выносок две
        const ey = Math.min(y - 90, top - 40 - 70 * i);
        const elbowX = x + (left ? -70 : 70);
        const len = Math.hypot(elbowX - x, ey - y) + Math.abs(ex - elbowX);
        const draw = lerp(frame, t0 + 3, t0 + Math.round(0.45 * fps));
        const lab = lerp(frame, t0 + Math.round(0.25 * fps), t0 + Math.round(0.6 * fps));
        const dot = lerp(frame, t0, t0 + Math.round(0.18 * fps), 0, 1, ease('settle'));
        return (
          <g key={i} opacity={vis}>
            <circle cx={x} cy={y} r={12 * dot} fill={spec.ink} />
            <circle cx={x} cy={y} r={26 * dot} fill="none" stroke={spec.ink} strokeWidth={3} opacity={0.55} />
            <path d={`M ${x} ${y} L ${elbowX} ${ey} L ${ex} ${ey}`} fill="none" stroke={spec.ink} strokeWidth={4}
              strokeLinecap="round" strokeDasharray={len} strokeDashoffset={len * (1 - draw)} />
            <text x={ex} y={ey - 20} textAnchor={left ? 'start' : 'end'} fill={spec.ink} opacity={lab}
              style={{fontFamily: FAMILY, fontWeight: 700, fontSize: 52, letterSpacing: '-0.015em'}}
              transform={`translate(0 ${(1 - lab) * 14})`}>{c.label}</text>
          </g>
        );
      })}
    </svg>
  );
};

export const Stage: React.FC<{spec: StageSpec}> = ({spec}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const total = spec.durationInFrames;
  const pre = spec.pre ?? 0;                          // кадров захода до склейки (свайп поверх прошлого плана)
  const post = spec.post ?? 0;                        // кадров ухода после склейки (свайп открывает следующий план)
  // свайп входа и выхода: вся сцена едет вбок с размытием движения
  let tx = 0;
  let blur = 0;
  if (pre > 0 && frame < pre) {
    const p = lerp(frame, 0, pre);
    tx = (1 - p) * 100;
    blur = (1 - p) * 26;
  }
  if (post > 0 && frame >= total - post) {
    const q = lerp(frame, total - post, total, 0, 1, ease('exit'));
    tx = -q * 100;
    blur = Math.max(blur, q * 26);
  }
  const scale = spec.caseScale ?? 1;
  const dy = spec.caseY ?? 0;
  // лёгкий наезд всей сцены — кадр не стоит
  const push = interpolate(frame, [0, total], [1, 1.035], clamp);
  const last = (spec.clipFrames ?? 1e9) - 1;          // клип короче сцены — держим его последний кадр
  const clipFrame = Math.min(last + 1, Math.max(1, (spec.startFrom ?? 0) - pre + frame + 1));
  // текст стоит по положению чехла в первом кадре сцены — не прыгает вместе с ним
  const pts = spec.points?.[String(Math.max(1, (spec.startFrom ?? 0) - pre + 1))];
  const face = pts?.face as Pt | undefined;
  // верх чехла сейчас: по точке лицевой стороны (кадр рендера), иначе по постановке камеры
  const top = ((face ? face[1] - CASE_HALF : CASE_TOP) * H - H / 2) * scale + H / 2 + dy;
  const place = (p: Pt): [number, number] => [((p[0] * W) - W / 2) * scale + W / 2, ((p[1] * H) - H / 2) * scale + H / 2 + dy];
  const field = spec.field2 ? `radial-gradient(circle at 50% 46%, ${spec.field2} 0%, ${spec.field} 72%)` : spec.field;
  const logoIn = spec.logoAt != null ? lerp(frame, spec.logoAt, spec.logoAt + Math.round(0.7 * fps)) : 0;
  const textBottom = spec.textBottom ?? Math.round(top + 0.25 * bigSize((spec.text ?? '').split(' / '), 940,
    (spec.text ?? '').includes(' / ') ? 168 : 210));
  const exitAt = post > 0 ? total - post - Math.round(0.12 * fps) : total + 1;
  return (
    <AbsoluteFill style={{transform: `translateX(${tx}%)`, filter: blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : undefined}}>
      <AbsoluteFill style={{background: field}} />
      <AbsoluteFill style={{transform: `scale(${push})`}}>
        {spec.text && !spec.textFront ? (
          <BigWords text={spec.text} frame={frame - pre} fps={fps} total={total - pre} color={spec.ink}
            bottom={textBottom} animateIn={!!spec.animateIn} exitAt={exitAt - pre} />
        ) : null}
        {spec.src ? (
          <AbsoluteFill style={{transform: `translateY(${dy}px) scale(${scale})`}}>
            {(() => {
              const v = (
                <OffthreadVideo src={staticFile(spec.src)} startFrom={Math.max(0, (spec.startFrom ?? 0) - pre)} muted
                  transparent style={{width: '100%', height: '100%', objectFit: 'cover'}} />
              );
              const hold = last - Math.max(0, (spec.startFrom ?? 0) - pre);
              return frame >= hold ? <Freeze frame={hold}>{v}</Freeze> : v;
            })()}
          </AbsoluteFill>
        ) : null}
        {spec.text && spec.textFront ? (
          <BigWords text={spec.text} frame={frame - pre} fps={fps} total={total - pre} color={spec.ink}
            bottom={spec.textBottom ?? 560} animateIn={!!spec.animateIn} exitAt={exitAt - pre} />
        ) : null}
        {spec.callouts?.length ? (
          <Callouts spec={spec} frame={frame} fps={fps} clipFrame={clipFrame} top={top} place={place} />
        ) : null}
        {spec.logoAt != null ? (
          <div style={{position: 'absolute', left: 0, width: W, top: spec.logoTop ?? 300, display: 'flex',
            flexDirection: 'column', alignItems: 'center', opacity: logoIn,
            transform: `translateY(${(1 - logoIn) * 30}px) scale(${1.06 - 0.06 * logoIn})`}}>
            {/* логотип раскрывается слева направо (маска), как финалы AirPods / Speedy Tigers */}
            <div style={{clipPath: `inset(0 ${(100 - 100 * logoIn).toFixed(1)}% 0 0)`}}>
              {spec.logo ? (
                // PNG владельца — только форма (альфа), цвет — как у текста сцены
                <div style={{width: 560, height: Math.round(560 * (spec.logoAspect ?? 0.2513)), backgroundColor: spec.ink,
                  maskImage: `url(${staticFile(spec.logo)})`, WebkitMaskImage: `url(${staticFile(spec.logo)})`,
                  maskSize: '100% 100%', WebkitMaskSize: '100% 100%'}} />
              ) : <Wordmark width={560} color={spec.ink} />}
            </div>
            {spec.site ? (
              <div style={{marginTop: 26, fontFamily: FAMILY, fontWeight: 500, fontSize: 40, letterSpacing: '0.12em',
                color: spec.ink, opacity: lerp(frame, spec.logoAt + Math.round(0.35 * fps), spec.logoAt + Math.round(0.9 * fps))}}>
                {spec.site}
              </div>
            ) : null}
          </div>
        ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Вспышка света на склейке (тёмные 3D-вставки, как iPhone 16 Pro / AirPods): пик ровно на кадре склейки. */
export const Flash: React.FC<{f: FlashSpec}> = ({f}) => {
  const frame = useCurrentFrame();
  const up = f.up ?? 2;
  const o = frame <= up ? interpolate(frame, [0, up], [0, f.peak ?? 0.85], clamp)
    : interpolate(frame, [up, up + (f.down ?? 5)], [f.peak ?? 0.85, 0], {...clamp, easing: ease('enter')});
  return <AbsoluteFill style={{backgroundColor: f.color ?? '#FFF6EC', opacity: o, pointerEvents: 'none'}} />;
};

export const StageLayer: React.FC<{stages: StageSpec[]; flashes: FlashSpec[]}> = ({stages, flashes}) => (
  <>
    {stages.map((s, i) => (
      <Sequence key={`st${i}`} from={s.from} durationInFrames={s.durationInFrames} layout="none">
        <Stage spec={s} />
      </Sequence>
    ))}
    {flashes.map((f, i) => (
      <Sequence key={`fl${i}`} from={Math.max(0, f.at - (f.up ?? 2))} durationInFrames={(f.up ?? 2) + (f.down ?? 5) + 1}
        layout="none">
        <Flash f={f} />
      </Sequence>
    ))}
  </>
);
