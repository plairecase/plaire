import React, {useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import * as THREE from 'three';
import {FONT, palette} from '../brand';
import {DrawNow, MaterialTune, tuneMaterials, useModel} from '../components/Case3D';

/** Обложка TikTok (инструкция владельца «plaire-tiktok-covers v2», 01.12.2026). Холст 1080×1920.
 *  Безопасные зоны: текст x 120–960, y 270–1248; ниже y 840 — до x 780; нижние 672 px без текста.
 *  Чехол — настоящее вырезанное фото (PNG с прозрачностью), мягкая тень снизу. Линии 2 px, прямые углы. */
export type CoverTemplate = 'statement' | 'loop' | 'objection';
export type Part = {t: string; accent?: boolean};
export type CoverProps = {
  template: CoverTemplate;
  eyebrow: string;
  headline: Part[][];         // строки из частей; акцентная часть — одна на обложку
  cutout?: string;            // covers/<name>.png — вырезанный чехол (запасной вариант без модели)
  cutoutAspect?: number;      // ширина / высота выреза
  model?: string;             // models/<color>.glb — 3D-чехол (владелец 01.12: «можешь пользоваться 3д моделью»)
  tune?: MaterialTune;
  warm?: boolean;             // коньяк — тёплый свет
  callout?: {num: string; label: string};       // statement: «01 / Holds 2»
  list?: string[];            // objection: 3 строки-ответа
  price?: string;             // objection: «€29»
  site?: string;              // objection: «PLAIRE.EU»
  fine?: string;              // objection: «Free EU shipping»
  word?: Part[];              // loop: одно слово («Click.»)
};

const EYEBROW: React.CSSProperties = {fontFamily: FONT, fontWeight: 500, fontSize: 26, letterSpacing: '0.3em',
  textTransform: 'uppercase', color: palette.ink_muted, lineHeight: '32px', whiteSpace: 'nowrap'};

const Headline: React.FC<{lines: Part[][]; size: number; weight?: number}> = ({lines, size, weight = 300}) => (
  <div style={{fontFamily: FONT, fontWeight: weight, fontSize: size, lineHeight: 1.02, letterSpacing: '-0.035em',
    color: palette.ink}}>
    {lines.map((ln, i) => (
      <div key={i} style={{whiteSpace: 'nowrap'}}>
        {ln.map((p, j) => (
          <span key={j} style={p.accent ? {color: palette.cognac, fontWeight: 500} : undefined}>{p.t}</span>
        ))}
      </div>
    ))}
  </div>
);

// ---------------------------------------------------------------- 3D-чехол для обложки
const TANH = Math.tan((15 * Math.PI) / 180) * 4;        // камера fov 30, z = 4: половина высоты кадра в мире
const U = (2 * TANH) / 1920;                             // мировых единиц на пиксель
const D = Math.PI / 180;

const CoverCase: React.FC<{obj: THREE.Object3D; tune?: MaterialTune; cx: number; cy: number; w: number;
  yaw: number; pitch: number; roll: number}> = ({obj, tune, cx, cy, w, yaw, pitch, roll}) => {
  const clone = useMemo(() => {
    const c = obj.clone(true);
    c.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.isMesh && m.material) m.material = (m.material as THREE.Material).clone();
    });
    tuneMaterials(c, tune);
    return c;
  }, [obj, tune]);
  const x = (cx - 540) * U, y = -(cy - 960) * U, scale = (w * U) / 0.95;
  return (
    <group position={[x, y, 0]} rotation={[pitch * D, yaw * D, roll * D, 'ZXY']} scale={scale}>
      <DrawNow />
      <primitive object={clone} />
    </group>
  );
};

/** Студийный 3D-чехол на обложке: свет как у утверждённого пролёта (контровые, мягкий верх, блик),
 *  световое пятно за чехлом и мягкая контактная тень снизу. */
const Product3D: React.FC<{model: string; tune?: MaterialTune; warm?: boolean; cx: number; cy: number; w: number;
  yaw?: number; pitch?: number; roll?: number; halo?: boolean}> = (
  {model, tune, warm, cx, cy, w, yaw = 0, pitch = 0, roll = 0, halo = true}) => {
  const obj = useModel(model);
  const h = w * 1.05;
  return (
    <>
      {halo ? (
        <div style={{position: 'absolute', left: cx - w * 1.1, top: cy - h * 1.0, width: w * 2.2, height: h * 2.0,
          background: `radial-gradient(ellipse at center, ${warm ? 'rgba(255,244,230,0.95)' : 'rgba(255,255,255,0.95)'} 0%, rgba(255,255,255,0) 62%)`}} />
      ) : null}
      <div style={{position: 'absolute', left: cx - w * 0.46, top: cy + h * 0.47, width: w * 0.92, height: h * 0.1,
        borderRadius: '50%', background: 'rgba(18,18,18,0.30)', filter: 'blur(20px)'}} />
      <ThreeCanvas width={1080} height={1920} camera={{fov: 30, position: [0, 0, 4]}}
        style={{position: 'absolute', inset: 0}}
        gl={{alpha: true, antialias: true, preserveDrawingBuffer: true, toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.15}}>
        <ambientLight intensity={0.25} />
        <hemisphereLight args={['#ffffff', '#4a4642', 0.75]} />
        <directionalLight position={[-2, 3, 3]} intensity={2.6} color={warm ? '#fff1de' : '#ffffff'} />
        <directionalLight position={[-3, 1.5, -3]} intensity={3.4} color="#e8eeff" />
        <directionalLight position={[3, 0.8, -3]} intensity={2.8} />
        <pointLight position={[(cx - 540) * U + 0.6, -(cy - 960) * U + 0.5, 1.4]} intensity={4} distance={6} decay={1.5} />
        {obj ? <CoverCase obj={obj} tune={{...(tune ?? {}), normalScale: 0.3, roughness: 0.42}} cx={cx} cy={cy} w={w}
          yaw={yaw} pitch={pitch} roll={roll} /> : null}
      </ThreeCanvas>
    </>
  );
};

/** Лёгкое зерно бумаги — графика не выглядит «пластиковой». */
const PaperGrain: React.FC = () => (
  <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0.05, mixBlendMode: 'multiply'}}>
    <filter id="cg"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={7} stitchTiles="stitch" />
      <feColorMatrix type="saturate" values="0" /></filter>
    <rect width="100%" height="100%" filter="url(#cg)" />
  </svg>
);

/** Вырезанный чехол: центр (cx, cy), ширина w, поворот rot; мягкая тень снизу. */
const CutoutProduct: React.FC<{src: string; aspect: number; cx: number; cy: number; w: number; rot?: number}> = (
  {src, aspect, cx, cy, w, rot = 0}) => {
  const h = w / Math.max(0.2, aspect);
  return (
    <>
      <div style={{position: 'absolute', left: cx - w * 0.42, top: cy + h * 0.44, width: w * 0.84, height: h * 0.12,
        borderRadius: '50%', background: 'rgba(18,18,18,0.28)', filter: 'blur(22px)'}} />
      <Img src={staticFile(src)} style={{position: 'absolute', left: cx - w / 2, top: cy - h / 2, width: w, height: h,
        transform: `rotate(${rot}deg)`, filter: 'drop-shadow(0 18px 22px rgba(18,18,18,0.18))'}} />
    </>
  );
};

export const Cover: React.FC<CoverProps> = (p) => {
  // чехол: 3D-модель (основной вариант) или вырезка из кадра (запасной); у каждого шаблона свой ракурс
  const Product: React.FC<{cx: number; cy: number; w: number; rot?: number; yaw?: number; pitch?: number;
    halo?: boolean}> = ({cx, cy, w, rot = 0, yaw = 0, pitch = 0, halo}) => p.model
    ? <Product3D model={p.model} tune={p.tune} warm={p.warm} cx={cx} cy={cy} w={w} roll={-rot} yaw={yaw} pitch={pitch}
        halo={halo} />
    : <CutoutProduct src={p.cutout ?? ''} aspect={p.cutoutAspect ?? 0.95} cx={cx} cy={cy} w={w} rot={rot} />;
  if (p.template === 'loop') {
    // 5. LOOP: полная симметрия по x 540; чехол по центру без поворота; одно слово; круг-индикатор
    return (
      <AbsoluteFill style={{background: palette.paper}}>
        <div style={{...EYEBROW, position: 'absolute', top: 300, width: '100%', textAlign: 'center'}}>{p.eyebrow}</div>
        {/* тонкое кольцо за чехлом — симметрия и намёк на повтор */}
        <div style={{position: 'absolute', left: 540 - 330, top: 820 - 330, width: 660, height: 660, borderRadius: '50%',
          border: `2px solid ${palette.stone}`, boxSizing: 'border-box'}} />
        <Product cx={540} cy={820} w={440} pitch={8} />
        <div style={{position: 'absolute', top: 1124, width: '100%', textAlign: 'center', fontFamily: FONT,
          fontWeight: 300, fontSize: 110, lineHeight: 1.02, letterSpacing: '-0.035em', color: palette.ink}}>
          {(p.word ?? [{t: 'Click.', accent: true}]).map((w, i) => (
            <span key={i} style={w.accent ? {color: palette.cognac, fontWeight: 500} : undefined}>{w.t}</span>
          ))}
        </div>
        <div style={{position: 'absolute', left: 540 - 28, top: 1272, width: 56, height: 56, borderRadius: '50%',
          border: `2px solid ${palette.ink}`, boxSizing: 'border-box'}} />
        <PaperGrain />
      </AbsoluteFill>
    );
  }
  if (p.template === 'objection') {
    // 4. OBJECTION: вопрос + 3 строки-ответа + цена; чехол маленький справа внизу
    return (
      <AbsoluteFill style={{background: palette.paper}}>
        <div style={{...EYEBROW, position: 'absolute', left: 120, top: 300}}>{p.eyebrow}</div>
        <div style={{position: 'absolute', left: 120, top: 356}}><Headline lines={p.headline} size={96} /></div>
        <div style={{position: 'absolute', left: 120, top: 640, width: 660}}>
          {(p.list ?? []).slice(0, 3).map((x, i) => (
            <div key={i} style={{height: 100, display: 'flex', alignItems: 'center', gap: 32,
              borderTop: `2px solid ${palette.ink}`, fontFamily: FONT, fontSize: 40, fontWeight: 400, color: palette.ink}}>
              <span style={{color: palette.ink_muted, fontSize: 26, fontWeight: 500, letterSpacing: '0.1em'}}>
                {String(i + 1).padStart(2, '0')}</span>
              <span>{x}</span>
            </div>
          ))}
          <div style={{borderTop: `2px solid ${palette.ink}`}} />
        </div>
        {p.price ? (
          <div style={{position: 'absolute', left: 120, top: 1040, display: 'inline-flex', alignItems: 'center', gap: 24,
            padding: '14px 32px', border: `2px solid ${palette.ink}`}}>
            <span style={{fontFamily: FONT, fontWeight: 500, fontSize: 44, lineHeight: '52px', color: palette.ink}}>{p.price}</span>
            <span style={{width: 2, height: 44, background: palette.ink}} />
            <span style={{display: 'inline-flex', alignItems: 'center', gap: 12}}>
              <span style={{width: 12, height: 12, borderRadius: '50%', background: palette.signal}} />
              <span style={{...EYEBROW, color: palette.ink}}>{p.site}</span>
            </span>
          </div>
        ) : null}
        {p.fine ? (
          <div style={{position: 'absolute', left: 120, top: 1136, fontFamily: FONT, fontWeight: 400, fontSize: 26,
            color: palette.ink_muted}}>{p.fine}</div>
        ) : null}
        <Product cx={760} cy={1400} w={320} rot={8} yaw={22} pitch={10} halo={false} />
        <PaperGrain />
      </AbsoluteFill>
    );
  }
  // 1. STATEMENT: заголовок сверху, чехол крупно справа (−7°), одна выноска-линия на продукт
  const cx = 700, cy = 1150, w = 460;
  const dotX = cx - w * 0.28, dotY = 1080;
  return (
    <AbsoluteFill style={{background: palette.paper}}>
      <div style={{...EYEBROW, position: 'absolute', left: 120, top: 300}}>{p.eyebrow}</div>
      <div style={{position: 'absolute', left: 120, top: 356}}><Headline lines={p.headline} size={104} /></div>
      <Product cx={cx} cy={cy} w={w} rot={-7} yaw={-20} pitch={10} />
      {p.callout ? (
        <>
          <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
            <line x1={dotX - 240} y1={dotY} x2={dotX} y2={dotY} stroke={palette.ink} strokeWidth={2} />
            {/* точка видна и на чёрном, и на коньячном чехле: светлая с тонким контуром */}
            <circle cx={dotX} cy={dotY} r={8} fill={palette.paper} stroke={palette.ink} strokeWidth={2} />
          </svg>
          <div style={{position: 'absolute', left: 120, top: dotY - 76, fontFamily: FONT}}>
            <div style={{fontSize: 26, fontWeight: 500, letterSpacing: '0.1em', color: palette.ink_muted}}>{p.callout.num}</div>
            <div style={{fontSize: 36, fontWeight: 400, color: palette.ink}}>{p.callout.label}</div>
          </div>
        </>
      ) : null}
      <PaperGrain />
    </AbsoluteFill>
  );
};
