import React, {useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {AbsoluteFill, Easing, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {DrawNow, MaterialTune, tuneMaterials, useModel} from '../components/Case3D';
import {Wordmark} from '../components/Wordmark';
import {FONT} from '../brand';

/** Студийный 3D-ролик (уровень образцов из Reference: AirPods Pro, iPhone 16 Pro).
 *  Тёмная студия, контурный свет, медленные проезды камеры по деталям, склейки в долю, в конце вордмарк.
 *  Только модель чехла: без живых кадров и без переходов «3D ↔ съёмка». */
export type StudioProps = {
  fps: number;
  durationInFrames: number;
  color: 'black' | 'cognac';
  model: string;           // models/black.glb
  model2: string;          // второй цвет (план «два цвета»)
  tune?: MaterialTune;
  tune2?: MaterialTune;
  segs: Seg[];             // монтаж: 3D-планы и уличные кадры по очереди, склейки на долях музыки
  tagline: string;         // подпись под вордмарком (из texts.json)
  hook?: string;           // короткая строка в начале (необязательно)
};

/** 3D-план (номер в SHOTS) или живой уличный кадр (клип 1080×1920 в public/clips). */
export type Seg = {kind: 'cgi'; shot: number; from: number; dur: number}
  | {kind: 'clip'; src: string; from: number; dur: number; text?: string};

const D = Math.PI / 180;
const ease = Easing.bezier(0.33, 0, 0.2, 1);           // плавный проезд, без рывка в начале и конце
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const lerp3 = (a: number[], b: number[], t: number) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

type Shot = {
  cam: [number[], number[]];      // положение камеры: начало → конец
  look: [number[], number[]];     // куда смотрит
  fov: number;
  rot: [number[], number[]];      // поворот чехла (градусы X, Y, Z)
  key: number;                    // сила основного света
  sweep?: [number, number];       // «пробегающий» блик: x света от → до
  rake?: boolean;                 // скользящий свет сбоку (тиснение, прострочка)
  two?: boolean;                  // оба цвета
  reveal?: boolean;               // появление из темноты
  hero?: boolean;                 // финал с вордмарком
  soft?: boolean;                 // лицо под скользящим углом: без верхнего света и блика (иначе выжигается в белое)
};

// чехол нормирован: высота 1.0, ширина 0.95, толщина 0.125; лицо смотрит на +Z; тиснение PLAIRE — справа внизу
const SHOTS: Shot[] = [
  {   // 1. появление из темноты: 3/4, медленный наезд, свет разгорается
    cam: [[0.0, 0.05, 3.9], [0.0, 0.02, 3.2]], look: [[0, 0, 0], [0, 0, 0]], fov: 30,
    rot: [[12, -42, 0], [10, -28, 0]], key: 1, reveal: true, sweep: [-2.2, 1.6]},
  {   // 2. макро: тиснение PLAIRE, камера скользит вдоль, скользящий свет
    cam: [[0.5, -0.2, 1.55], [0.1, -0.26, 1.45]], look: [[0.24, -0.3, 0], [0.16, -0.31, 0]], fov: 30,
    rot: [[4, -12, 0], [4, -4, 0]], key: 0.6, rake: true},
  {   // 3. торец: толщина 1 см, камера едет вдоль ребра сверху вниз
    cam: [[-0.1, 0.45, 2.1], [-0.1, -0.15, 2.0]], look: [[0, 0.22, 0], [0, -0.2, 0]], fov: 30,
    rot: [[4, 64, 0], [4, 58, 0]], key: 0.45, sweep: [1.8, -1.2], soft: true},
  {   // 4. угол и прострочка: медленный облёт
    cam: [[-0.7, 0.62, 1.7], [-0.5, 0.56, 1.6]], look: [[-0.3, 0.32, 0], [-0.26, 0.3, 0]], fov: 30,
    rot: [[8, -14, 0], [6, -4, 0]], key: 0.7, rake: true},
  {   // 5. два цвета: лесенкой, медленный облёт
    cam: [[0.25, 0.05, 4.6], [-0.2, 0.02, 4.4]], look: [[0, 0, 0], [0, 0, 0]], fov: 30,
    rot: [[8, -24, 0], [8, -8, 0]], key: 1, two: true, sweep: [-1.6, 1.8]},
  {   // 6. герой: чехол встаёт лицом, вордмарк и подпись
    cam: [[0, 0.0, 4.6], [0, 0.0, 4.3]], look: [[0, 0.05, 0], [0, 0.05, 0]], fov: 30,
    rot: [[6, -30, 0], [4, 8, 0]], key: 1, hero: true},
];

/** Материал для студии: зерно кожи мягче (на крупных планах карта нормалей «под лупой» выглядит грубо),
 *  у чёрного — чуть глаже, чтобы был блик. */
const studioTune = (t: MaterialTune | undefined, black: boolean): MaterialTune =>
  ({...(t ?? {}), normalScale: 0.3, roughness: black ? 0.38 : (t?.roughness ?? 0.45)});

const Rig: React.FC<{pos: number[]; look: number[]; fov: number}> = ({pos, look, fov}) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  camera.position.set(pos[0], pos[1], pos[2]);
  camera.fov = fov;
  camera.near = 0.02;
  camera.updateProjectionMatrix();
  camera.lookAt(look[0], look[1], look[2]);
  return null;
};

const CaseModel: React.FC<{obj: THREE.Object3D; tune?: MaterialTune; rot: number[]; pos?: number[]}> = (
  {obj, tune, rot, pos = [0, 0, 0]}) => {
  const clone = useMemo(() => {
    const c = obj.clone(true);
    c.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh && mesh.material) mesh.material = (mesh.material as THREE.Material).clone();
    });
    tuneMaterials(c, tune);
    return c;
  }, [obj, tune]);
  return (
    <group position={[pos[0], pos[1], pos[2]]} rotation={[rot[0] * D, rot[1] * D, rot[2] * D]}>
      <DrawNow />
      <primitive object={clone} />
    </group>
  );
};

/** Плёночное зерно: 3D без зерна выглядит «пластиковым». */
const Grain: React.FC<{seed: number}> = ({seed}) => (
  <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0.07, mixBlendMode: 'overlay'}}>
    <filter id={`sg${seed}`}>
      <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves={2} seed={seed} stitchTiles="stitch" />
      <feColorMatrix type="saturate" values="0" />
    </filter>
    <rect width="100%" height="100%" filter={`url(#sg${seed})`} />
  </svg>
);

/** Подпись на уличном кадре: по центру сверху, тем же шрифтом, что вордмарк-подпись; проявляется и гаснет. */
const ClipText: React.FC<{text: string; total: number}> = ({text, total}) => {
  const f = useCurrentFrame();
  const op = Math.min(interpolate(f, [6, 16], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
    interpolate(f, [total - 8, total - 2], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  return (
    <div style={{position: 'absolute', top: 330, width: '100%', textAlign: 'center', opacity: op, fontFamily: FONT,
      fontWeight: 400, fontSize: 54, color: '#f6f6f6', textShadow: '0 2px 18px rgba(0,0,0,0.55)'}}>{text}</div>
  );
};

export const Studio: React.FC<StudioProps> = (p) => {
  const frame = useCurrentFrame();
  const {width, height, fps} = useVideoConfig();
  const obj = useModel(p.model);
  const obj2 = useModel(p.model2);
  const cur = p.segs.find((g) => frame >= g.from && frame < g.from + g.dur) ?? p.segs[p.segs.length - 1];
  const cgi = p.segs.filter((g) => g.kind === 'cgi');
  // на уличном кадре 3D не видно — держим соседний 3D-план (модель уже загружена, без пустых кадров)
  const sg = (cur.kind === 'cgi' ? cur : [...cgi].reverse().find((g) => g.from < cur.from) ?? cgi[0]) as
    Extract<Seg, {kind: 'cgi'}>;
  const k = sg.shot;
  const s = SHOTS[k];
  const f0 = sg.from, f1 = sg.from + sg.dur;
  const t = ease(Math.min(1, Math.max(0, (frame - f0) / Math.max(1, f1 - f0 - 1))));
  const cam = lerp3(s.cam[0], s.cam[1], t);
  const look = lerp3(s.look[0], s.look[1], t);
  const rot = lerp3(s.rot[0], s.rot[1], t);
  const local = frame - f0;
  // свет: появление из темноты (план 1), в финале — ровный; блик пробегает по коже
  const lightUp = s.reveal ? interpolate(local, [0, 0.7 * (f1 - f0)], [0, 1], {extrapolateRight: 'clamp',
    easing: Easing.bezier(0.4, 0, 0.2, 1)}) : 1;
  const sweepX = s.sweep ? lerp(s.sweep[0], s.sweep[1], t) : -1.6;
  const warm = p.color === 'cognac';
  const black = !warm;
  const glow = warm ? 'rgba(150, 82, 40, 0.42)' : 'rgba(120, 130, 150, 0.30)';
  // финал: вордмарк и подпись проявляются (как в образцах — только бренд, без плашек)
  const heroIn = s.hero ? interpolate(local, [0.25 * (f1 - f0), 0.25 * (f1 - f0) + 0.6 * fps], [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.bezier(0.16, 1, 0.3, 1)}) : 0;
  const hookOp = p.hook && k === 0 && cur.kind === 'cgi' ? Math.min(
    interpolate(local, [0.35 * fps, 0.75 * fps], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
    interpolate(local, [f1 - f0 - 0.5 * fps, f1 - f0 - 0.15 * fps], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
  ) : 0;
  // начало ролика — из чёрного, конец — в чёрный (луп через темноту, как у образцов)
  const fadeAll = Math.min(interpolate(frame, [0, 8], [0, 1], {extrapolateRight: 'clamp'}),
    interpolate(frame, [p.durationInFrames - 10, p.durationInFrames - 1], [1, 0], {extrapolateLeft: 'clamp'}));
  return (
    <AbsoluteFill style={{backgroundColor: '#050505'}}>
      <AbsoluteFill style={{opacity: fadeAll}}>
        {/* фон: тёмная студия и мягкое свечение за чехлом */}
        <AbsoluteFill style={{background: `radial-gradient(ellipse 70% 45% at 50% ${s.hero ? 56 : 48}%, ${glow} 0%, rgba(0,0,0,0) 70%), #060606`,
          opacity: s.reveal ? 0.25 + 0.75 * lightUp : 1}} />
        <ThreeCanvas width={width} height={height} camera={{fov: 30, position: [0, 0, 4]}}
          gl={{alpha: true, antialias: true, preserveDrawingBuffer: true, toneMapping: THREE.ACESFilmicToneMapping,
            outputColorSpace: THREE.SRGBColorSpace, toneMappingExposure: black ? (s.soft ? 1.0 : 1.3) : 1.0}}>
          <Rig pos={cam} look={look} fov={s.fov} />
          <ambientLight intensity={0.06 + 0.08 * lightUp} />
          {/* основной свет сверху слева */}
          <spotLight position={[-1.6, 2.2, 2.6]} angle={0.55} penumbra={1} intensity={(warm ? 26 : 34) * s.key * lightUp}
            color={warm ? '#fff0e0' : '#ffffff'} decay={1.6} />
          {/* контурный свет сзади с двух сторон — выделяет силуэт на тёмном фоне */}
          {/* на торце (лицо повернуто к правому контровому) правый почти гасим — иначе лицо выжигается в белое */}
          <directionalLight position={[-3, 1.2, -2.2]} intensity={(black ? 6 : 3.2) * (s.soft ? 0.6 : 1)} color="#dfe8ff" />
          <directionalLight position={[3, 0.4, -2.0]} intensity={(black ? 5 : 2.6) * (s.soft ? 0.08 : 1)}
            color={warm ? '#ffd9b0' : '#ffffff'} />
          {/* верхний мягкий свет: блик по коже (у чёрного без него лицо сливается с фоном) */}
          <directionalLight position={[0.3, 3, 1.2]} intensity={(black ? 2.2 : 0.8) * (s.soft ? 0.1 : 1)} />
          {/* пробегающий блик по коже */}
          <pointLight position={[sweepX, 0.6, 1.4]} intensity={(warm ? 4 : 6) * lightUp * (s.soft ? 0.25 : 1)} distance={4} decay={2} />
          {/* скользящий свет почти вдоль поверхности: проявляет тиснение и прострочку */}
          {s.rake ? <directionalLight position={[-2.5, 0.3, 0.35]} intensity={warm ? 2.4 : 3.4} /> : null}
          {s.two ? (
            <>
              {obj ? <CaseModel obj={obj} tune={studioTune(p.tune, black)} rot={[rot[0], rot[1] - 6, 0]} pos={[-0.3, -0.12, 0.15]} /> : null}
              {obj2 ? <CaseModel obj={obj2} tune={studioTune(p.tune2, !black)} rot={[rot[0], rot[1] + 6, 0]} pos={[0.3, 0.14, -0.2]} /> : null}
            </>
          ) : obj ? (
            <CaseModel obj={obj} tune={studioTune(p.tune, black)} rot={rot} pos={[0, s.hero ? -0.2 : 0, 0]} />
          ) : null}
        </ThreeCanvas>
        {/* уличные кадры: чистая склейка в долю; цвет и контраст ближе к студии (темнее, плотнее) */}
        {p.segs.map((g, i) => g.kind === 'clip' ? (
          <Sequence key={`c${i}`} from={g.from} durationInFrames={g.dur} layout="none">
            <AbsoluteFill style={{backgroundColor: '#050505'}}>
              <OffthreadVideo src={staticFile(g.src)} muted style={{width: '100%', height: '100%', objectFit: 'cover',
                filter: 'contrast(1.08) saturate(0.92) brightness(0.9)'}} />
            </AbsoluteFill>
            {g.text ? <ClipText text={g.text} total={g.dur} /> : null}
          </Sequence>
        ) : null)}
        {/* виньетка — поверх и 3D, и уличных кадров */}
        <AbsoluteFill style={{background: 'radial-gradient(ellipse 90% 70% at 50% 50%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.55) 100%)'}} />
        {hookOp > 0 ? (
          <div style={{position: 'absolute', top: 330, width: '100%', textAlign: 'center', opacity: hookOp,
            fontFamily: FONT, fontWeight: 400, fontSize: 54, letterSpacing: '0.01em', color: '#f2f2f2'}}>{p.hook}</div>
        ) : null}
        {s.hero ? (
          <div style={{position: 'absolute', top: 330, width: '100%', display: 'flex', flexDirection: 'column',
            alignItems: 'center', opacity: heroIn, transform: `translateY(${(1 - heroIn) * 18}px)`}}>
            <Wordmark width={420} color="#f4f4f4" />
            <div style={{marginTop: 34, fontFamily: FONT, fontWeight: 400, fontSize: 50, color: '#e6e6e6',
              letterSpacing: '0.01em'}}>{p.tagline}</div>
          </div>
        ) : null}
        <Grain seed={frame % 97} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
