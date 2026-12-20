import React from 'react';
import {AbsoluteFill, Freeze, Img, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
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

/** Раскладка крупного текста (reference: слова во всю ширину, 1–2 слова в строке). Перебираем переносы между словами
 *  (« / » сценария — обязательный перенос), не больше 4 строк; размер — по самой длинной строке и по высоте зоны
 *  (room — от верха безопасной зоны до низа текста; overlap — доля нижней строки, ушедшая за чехол).
 *  Штраф: перенос внутри имени («Secret | Santa»), строка из одного короткого слова или из одного знака. */
export const bigLayout = (text: string, width: number, room: number, cap: number, overlap = 0) => {
  const words: string[] = [];
  const forced: boolean[] = [];
  text.split(' / ').forEach((sg, si) => sg.split(' ').filter(Boolean).forEach((w, wi) => {
    words.push(w);
    forced.push(si > 0 && wi === 0);
  }));
  const opt = words.map((_, i) => i).filter((i) => i > 0 && !forced[i]);
  let best = {lines: [words.join(' ')], size: 0, score: -1};
  const tries = opt.length > 11 ? 1 : 1 << opt.length;
  for (let m = 0; m < tries; m++) {
    const brk = new Set(words.map((_, i) => i).filter((i) => forced[i]));
    opt.forEach((i, b) => {
      if (m & (1 << b)) brk.add(i);
    });
    if (brk.size > 3) continue;
    const lines: string[][] = [[]];
    words.forEach((w, i) => {
      if (brk.has(i)) lines.push([]);
      lines[lines.length - 1].push(w);
    });
    const strs = lines.map((l) => l.join(' '));
    const longest = Math.max(...strs.map((l) => l.length), 1);
    const size = Math.floor(Math.min(lines.length > 1 ? cap * 0.92 : cap, width / (0.52 * longest),
      room / Math.max(0.5, 0.96 * lines.length - overlap)));
    let score = size * Math.pow(0.95, lines.length - 1);
    brk.forEach((i) => {
      const a = words[i - 1];
      const b = words[i];
      if (/^[A-Z]/.test(a) && /^[A-Z]/.test(b) && !/[.,!?:;·]$/.test(a)) score *= 0.85;
      if (/^[·•|—–-]/.test(b)) score *= 0.6;
    });
    if (lines.length > 1 && lines.some((l) => l.length === 1 && l[0].length <= 2)) score *= 0.8;
    if (strs.some((l) => !/[\p{L}\p{N}]/u.test(l))) score *= 0.5;
    if (score > best.score) best = {lines: strs, size, score};
  }
  return best;
};

const BigWords: React.FC<{text: string; frame: number; fps: number; total: number; color: string; bottom: number;
  animateIn: boolean; hookIn?: boolean; exitAt: number; room: number; overlap?: number; firstLineOnly?: boolean}> = (
  {text, frame, fps, total, color, bottom, animateIn, hookIn, exitAt, room, overlap = 0, firstLineOnly}) => {
  const {lines, size} = bigLayout(text, 940, room, 210, overlap);
  const lh = Math.round(size * 0.96);
  let k = 0;
  const unit = Math.round(0.09 * fps);
  return (
    <div style={{position: 'absolute', left: 0, width: W, top: bottom - lh * lines.length, textAlign: 'center',
      fontFamily: FAMILY, fontWeight: 700, fontSize: size, lineHeight: `${lh}px`, letterSpacing: '-0.045em',
      color}}>
      {lines.map((ln, li) => {
        // хук: первая строка с кадра 0 (первый кадр — обложка), остальные врезаются по очереди с толчком масштаба
        const h = hookIn && li > 0 ? lerp(frame, 3 + (li - 1) * 4, 3 + (li - 1) * 4 + Math.round(0.2 * fps), 0, 1,
          ease('settle')) : firstLineOnly && li > 0 ? 0 : 1;
        return (
          <div key={li} style={{overflow: 'visible', whiteSpace: 'nowrap', opacity: h,
            transform: h < 1 ? `scale(${(1.16 - 0.16 * h).toFixed(3)})` : undefined,
            filter: h < 0.98 ? `blur(${((1 - h) * 10).toFixed(1)}px)` : undefined}}>
            {ln.split(' ').filter(Boolean).map((w, wi) => {
              const i = k++;
              // слова влетают снизу по очереди (кинетика Lipton / iPhone 13); у хука — построчно (выше)
              const p = animateIn && !hookIn ? lerp(frame, i * unit, i * unit + Math.round(0.42 * fps)) : 1;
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
        );
      })}
    </div>
  );
};

type Pt = [number, number, boolean];

const Callouts: React.FC<{spec: StageSpec; frame: number; fps: number; clipFrame: number; top: number;
  bottom: number; textEdge: number;
  clipAt: (f: number) => number; placeAt: (p: Pt, f: number) => [number, number]}> = (
  {spec, frame, fps, clipFrame, clipAt, top, bottom, textEdge, placeAt}) => {
  const pts = spec.points ?? {};
  const rowAt = (cf: number) => pts[String(cf)] ?? pts[String(Math.max(1, cf - 1))];
  const row = rowAt(clipFrame);
  if (!row) return null;
  // место подписей (19.12: «eco-leather» легла на заголовок «Shipping across the EU»): подпись — над чехлом, только
  // если целиком помещается между низом заголовка и верхом чехла; иначе — под чехлом, на подиуме/поле. Подпись
  // кегля 52 стоит над линией: её верх ≈ ey − 20 − 40
  const LABEL_UP = 60;
  let nAbove = 0;
  let nBelow = 0;
  // под чехлом подпись стоит под линией (линия приходит сверху от детали и не перечёркивает текст)
  const yOf = (yr: number): [number, boolean] => {
    const up = Math.round(Math.min(yr - 90, top - 40 - 70 * nAbove));
    if (up - LABEL_UP >= textEdge + 24) {
      nAbove += 1;
      return [up, false];
    }
    // низ чехла по точке лица занижен ≈ на 90 px (клип парящего чехла, наезд камеры 1.07): запас 150
    const down = Math.round(Math.min(Math.max(bottom + 150, yr + 90) + 80 * nBelow, H - 400));
    nBelow += 1;
    return [down, true];
  };
  // место подписи — по кадру, где выноска дорисована (как и раньше), считаем по порядку выносок
  const eys = (spec.callouts ?? []).map((c) => {
    const fRef = c.at + Math.round(0.45 * fps);
    const ref = (rowAt(clipAt(fRef))?.[c.feature] as Pt | undefined) ?? (row[c.feature] as Pt | undefined);
    return ref ? yOf(placeAt(ref, fRef)[1]) : null;
  });
  return (
    <svg width={W} height={H} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
      {(spec.callouts ?? []).map((c, i) => {
        const pt = row[c.feature] as Pt | undefined;
        if (!pt) return null;
        const t0 = c.at;
        // видна ли деталь сейчас: выноска гаснет за 6 кадров, если деталь ушла за чехол (не пропадает разом)
        let seenNow = 0;
        for (let b = 0; b <= 6; b++) {
          const r = rowAt(clipFrame - b)?.[c.feature] as Pt | undefined;
          if (r && r[2]) {
            seenNow = 1 - b / 6;
            break;
          }
        }
        const pIn = lerp(frame, t0, t0 + Math.round(0.5 * fps));
        const vis = pIn * seenNow;
        if (vis < 0.01) return null;
        // точка детали — за чехлом и камерой сцены (кадр сейчас)
        const [x, y] = placeAt(pt, frame);
        // подпись и колено линии стоят (17.12 вечер: «убери тряску текста»): их место — по кадру, где выноска
        // дорисована, а за деталью едет только точка и первый отрезок линии
        const fRef = t0 + Math.round(0.45 * fps);
        const ref = (rowAt(clipAt(fRef))?.[c.feature] as Pt | undefined) ?? pt;
        const [xr, yr] = placeAt(ref, fRef);
        const left = c.side === 'left';
        const ex = left ? 130 : W - 130;             // конец линии у края зоны текста
        // подпись — не на коже (читается на поле) и не на заголовке: над чехлом или под ним (eys выше)
        const [ey, under] = eys[i] ?? [Math.round(yr - 90), false];
        const elbowX = Math.round(xr + (left ? -70 : 70));
        const len = Math.hypot(elbowX - x, ey - y) + Math.abs(ex - elbowX);
        const draw = lerp(frame, t0 + 3, t0 + Math.round(0.45 * fps));
        const lab = lerp(frame, t0 + Math.round(0.25 * fps), t0 + Math.round(0.6 * fps));
        const dot = lerp(frame, t0, t0 + Math.round(0.18 * fps), 0, 1, ease('settle'));
        return (
          <g key={i} opacity={vis}>
            {/* подложка цвета поля: на чёрном чехле тёмная точка и линия тонули в коже (превью 21.12); на светлом
                поле подложка того же цвета и не видна */}
            <circle cx={x} cy={y} r={12 * dot + 4} fill={spec.field} opacity={0.9} />
            <circle cx={x} cy={y} r={26 * dot} fill="none" stroke={spec.field} strokeWidth={8} opacity={0.6} />
            <path d={`M ${x} ${y} L ${elbowX} ${ey} L ${ex} ${ey}`} fill="none" stroke={spec.field} strokeWidth={10}
              strokeLinecap="round" strokeDasharray={len} strokeDashoffset={len * (1 - draw)} opacity={0.85} />
            <circle cx={x} cy={y} r={12 * dot} fill={spec.ink} />
            <circle cx={x} cy={y} r={26 * dot} fill="none" stroke={spec.ink} strokeWidth={3} opacity={0.55} />
            <path d={`M ${x} ${y} L ${elbowX} ${ey} L ${ex} ${ey}`} fill="none" stroke={spec.ink} strokeWidth={4}
              strokeLinecap="round" strokeDasharray={len} strokeDashoffset={len * (1 - draw)} />
            <text x={ex} y={under ? ey + 58 : ey - 20} textAnchor={left ? 'start' : 'end'} fill={spec.ink} opacity={lab}
              style={{fontFamily: FAMILY, fontWeight: 700, fontSize: 52, letterSpacing: '-0.015em'}}
              transform={`translate(0 ${((1 - lab) * 14).toFixed(2)})`}>{c.label}</text>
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
  const bgScale = spec.bgScale ?? 1.8;
  const dy = spec.caseY ?? 0;
  // камера сцены (владелец 17.12 вечер: «больше motion»): наезд 1 → 1.07 и боковой проезд по кривой move —
  // кадр всё время едет. Двигаются только декорация и чехол (вместе: тень чехла остаётся на подиуме);
  // текст и логотип стоят неподвижно («убери тряску текста»)
  const last = (spec.clipFrames ?? 1e9) - 1;          // клип короче сцены — держим его последний кадр
  const clipAt = (f: number) => Math.min(last + 1, Math.max(1, (spec.startFrom ?? 0) - pre + f + 1));
  const clipFrame = clipAt(frame);
  // текст стоит по положению чехла в первом кадре сцены — не прыгает вместе с ним
  const pts = spec.points?.[String(Math.max(1, (spec.startFrom ?? 0) - pre + 1))];
  const face = pts?.face as Pt | undefined;
  // верх чехла сейчас: по точке лицевой стороны (кадр рендера), иначе по постановке камеры
  const top = ((face ? face[1] - CASE_HALF : CASE_TOP) * H - H / 2) * scale + H / 2 + dy;
  const bottom = ((face ? face[1] + CASE_HALF : CASE_TOP + 2 * CASE_HALF) * H - H / 2) * scale + H / 2 + dy;
  // камера кадра f; посадка чехла: камера вздрагивает вниз и успокаивается за ≈ 0.4 с (затухающий отскок + толчок
  // масштаба 1.2 %) — вздрагивают декорация и чехол, текст и логотип стоят
  const camAt = (f: number) => {
    let sy = 0;
    let pu = 1;
    if (spec.impactAt != null && f >= spec.impactAt && f < spec.impactAt + 13) {
      const t = f - spec.impactAt;
      const k = Math.exp(-t / 3.2);
      sy = 12 * k * Math.cos(t * 1.7);
      pu = 1 + 0.012 * k;
    }
    const c = lerp(f, 0, total, 0, 1, ease('move'));
    return {s: (1 + (spec.camPush ?? 0.07) * c) * pu, x: (spec.camPan ?? 0) * (c - 0.5) * 2, y: sy};
  };
  const cam = camAt(frame);
  // точка кадра рендера → экран: слой чехла (масштаб, сдвиг), затем камера сцены кадра f
  const placeAt = (p: Pt, f: number): [number, number] => {
    const c = camAt(f);
    const x0 = ((p[0] * W) - W / 2) * scale + W / 2;
    const y0 = ((p[1] * H) - H / 2) * scale + H / 2 + dy;
    return [(x0 - W / 2) * c.s + W / 2 + c.x, (y0 - H / 2) * c.s + H / 2 + c.y];
  };
  // хук: чехол поднимается на место за первые 0.6 с — движение с кадра 0, текст стоит по конечному положению
  const rise = (spec.caseRise ? (1 - lerp(frame, 0, Math.round(0.6 * fps))) * spec.caseRise : 0)
    + (spec.caseSink ? lerp(frame, total - Math.round(0.6 * fps), total, 0, 1, ease('exit')) * spec.caseSink : 0);
  const textFrame = frame - (spec.textAt ?? pre);
  const SAFE_TOP = 270;
  const field = spec.field2 ? `radial-gradient(circle at 50% 46%, ${spec.field2} 0%, ${spec.field} 72%)` : spec.field;
  const logoIn = spec.logoAt != null ? lerp(frame, spec.logoAt, spec.logoAt + Math.round(0.7 * fps)) : 0;
  const above = bigLayout(spec.text ?? '', 940, top - SAFE_TOP, 210, 0.25);
  const textBottom = spec.textBottom ?? Math.round(top + 0.25 * above.size);
  // финал: текст под логотипом — зона от низа логотипа до textBottom
  const logoBottom = spec.logoAt != null ? (spec.logoTop ?? 300) + Math.round(560 * (spec.logoAspect ?? 0.2513)) + 50 : SAFE_TOP;
  const exitAt = post > 0 ? total - post - Math.round(0.12 * fps) : total + 1;
  const camStyle: React.CSSProperties = {transform: `translate(${cam.x.toFixed(2)}px, ${cam.y.toFixed(2)}px) scale(${cam.s.toFixed(5)})`};
  return (
    <AbsoluteFill style={{transform: `translateX(${tx}%)`, filter: blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : undefined}}>
      <AbsoluteFill style={{background: field}} />
      {spec.bg ? (
        // студийная декорация (подиум под чехлом, стена, арка, свет из окна): плита шире кадра, сдвиг и масштаб —
        // как у слоя чехла, тень чехла на подиуме — в его клипе
        <AbsoluteFill style={camStyle}>
          <AbsoluteFill style={{transform: `translateY(${dy}px) scale(${scale})`}}>
            <Img src={staticFile(spec.bg)} style={{position: 'absolute', width: W * bgScale, height: H * bgScale,
              left: -W * (bgScale - 1) / 2, top: -H * (bgScale - 1) / 2}} />
          </AbsoluteFill>
        </AbsoluteFill>
      ) : null}
      {spec.text && !spec.textFront ? (
        <BigWords text={spec.text} frame={textFrame} fps={fps} total={total - pre} color={spec.ink}
          bottom={textBottom} animateIn={!!spec.animateIn} hookIn={spec.hookIn} exitAt={exitAt - pre}
          firstLineOnly={spec.firstLineOnly}
          room={spec.textBottom != null ? spec.textBottom - SAFE_TOP : top - SAFE_TOP}
          overlap={spec.textBottom != null ? 0 : 0.25} />
      ) : null}
      {spec.src ? (
        <AbsoluteFill style={camStyle}>
          <AbsoluteFill style={{transform: `translateY(${dy + rise}px) scale(${scale})`}}>
            {(() => {
              const v = (
                <OffthreadVideo src={staticFile(spec.src)} startFrom={Math.max(0, (spec.startFrom ?? 0) - pre)} muted
                  transparent style={{width: '100%', height: '100%', objectFit: 'cover'}} />
              );
              const hold = last - Math.max(0, (spec.startFrom ?? 0) - pre);
              return frame >= hold ? <Freeze frame={hold}>{v}</Freeze> : v;
            })()}
          </AbsoluteFill>
        </AbsoluteFill>
      ) : null}
      {spec.text && spec.textFront ? (
        <BigWords text={spec.text} frame={textFrame} fps={fps} total={total - pre} color={spec.ink}
          bottom={spec.textBottom ?? 560} animateIn={!!spec.animateIn} hookIn={spec.hookIn} exitAt={exitAt - pre}
          room={(spec.textBottom ?? 560) - logoBottom} />
      ) : null}
      {spec.callouts?.length ? (
        <Callouts spec={spec} frame={frame} fps={fps} clipFrame={clipFrame} clipAt={clipAt} top={top} bottom={bottom}
          textEdge={!spec.text ? SAFE_TOP : spec.textFront ? (spec.textBottom ?? 560) : textBottom} placeAt={placeAt} />
      ) : null}
      {spec.logoAt != null ? (
        <div style={{position: 'absolute', left: 0, width: W, top: spec.logoTop ?? 300, display: 'flex',
          flexDirection: 'column', alignItems: 'center', opacity: logoIn,
          transform: `translateY(${(1 - logoIn) * 30}px) scale(${1.06 - 0.06 * logoIn})`}}>
          {/* логотип проявляется из расфокуса целиком (шторка слева направо в кадре читалась как «PLAIR|» — QC 16.12) */}
          <div style={{filter: logoIn < 0.98 ? `blur(${((1 - logoIn) * 18).toFixed(1)}px)` : undefined}}>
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
