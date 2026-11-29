import React, {useEffect, useMemo, useState} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {continueRender, delayRender, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {palette} from '../brand';

export type Scene3D = 'hero' | 'fly' | 'view' | 'two_colours' | 'profile' | 'spin' | 'flip';
/** Поза чехла в кадре (пиксели 1080×1920, градусы) — из analyze/pose3d.py. */
export type Pose2D = {cx: number; cy: number; h: number; roll: number; yaw: number; pitch: number};
/** Свет как в соседнем реальном плане (раздел 4): откуда основной свет и тёплый ли он. */
export type Light3D = {x: number; y: number; warm: boolean};
export type View = 'top' | 'three_quarter' | 'edge' | 'back';

/** Модель .glb: нормируем по наибольшей стороне, центрируем, Y вверх (раздел 8 инструкции). */
export type MaterialTune = {roughness?: number | null; tint?: number; normalScale?: number | null};

const tuneMaterials = (obj: THREE.Object3D, tune?: MaterialTune) => {
  if (!tune) return;
  obj.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (!m || !(m as THREE.MeshStandardMaterial).isMeshStandardMaterial) return;
    const name = (m.name || '').toLowerCase();
    if (name.includes('metal') || name.includes('magnet') || m.metalness > 0.5) return;   // магниты не трогаем
    if (tune.roughness != null) m.roughness = tune.roughness;
    if (tune.tint != null && tune.tint !== 1) m.color.multiplyScalar(tune.tint);
    if (tune.normalScale != null && m.normalMap) m.normalScale.setScalar(tune.normalScale);
    m.needsUpdate = true;
  });
};

const useModel = (src: string) => {
  const [obj, setObj] = useState<THREE.Object3D | null>(null);
  const [handle] = useState(() => delayRender(`3D ${src}`));
  useEffect(() => {
    new GLTFLoader().load(
      staticFile(src),
      (g) => {
        const root = g.scene;
        const box = new THREE.Box3().setFromObject(root);
        const size = box.getSize(new THREE.Vector3());
        const center = box.getCenter(new THREE.Vector3());
        const s = 1 / Math.max(size.x, size.y, size.z);
        root.position.sub(center.multiplyScalar(1));
        const face = new THREE.Group();          // разворот: самая тонкая ось чехла → к камере (Z)
        face.add(root);
        const thin = Math.min(size.x, size.y, size.z);
        if (thin === size.y) face.rotation.x = Math.PI / 2;
        else if (thin === size.x) face.rotation.y = Math.PI / 2;
        const wrap = new THREE.Group();
        wrap.add(face);
        wrap.scale.setScalar(s);
        root.traverse((o) => {
          if ((o as THREE.Mesh).isMesh) {
            (o as THREE.Mesh).castShadow = true;
          }
        });
        setObj(wrap);
        continueRender(handle);
      },
      undefined,
      (e) => {
        throw new Error('Не загрузилась 3D-модель ' + src + ': ' + e);
      },
    );
  }, [src, handle]);
  return obj;
};

/** Сцена рисуется только при смене кадра; модель, загруженная позже, иначе не попадёт в кадр
 *  (особенно в стоп-кадре). Принудительно перерисовываем и только потом отпускаем рендер. */
const DrawNow: React.FC = () => {
  const advance = useThree((st) => st.advance);
  const [handle] = useState(() => delayRender('3D: первая отрисовка модели'));
  useEffect(() => {
    advance(performance.now());
    const id = requestAnimationFrame(() => {
      advance(performance.now());
      continueRender(handle);
    });
    return () => cancelAnimationFrame(id);
  }, [advance, handle]);
  return null;
};

const Model: React.FC<{obj: THREE.Object3D; scene: Scene3D; total: number; frame: number; view?: View;
  tune?: MaterialTune; slot?: number; size?: number}> = ({obj, scene, total, frame, view, tune, slot = 0, size}) => {
  const clone = useMemo(() => {
    const c = obj.clone(true);
    c.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh && mesh.material) mesh.material = (mesh.material as THREE.Material).clone();
    });
    tuneMaterials(c, tune);
    return c;
  }, [obj, tune]);
  if (!clone) return null;
  const ease = Easing.bezier(0.16, 1, 0.3, 1);
  let rotY = 0, rotX = 0.35, scale = 1, y = 0, z = 0;
  if (scene === 'view') {
    // контрольный лист: фиксированные ракурсы
    const deg = Math.PI / 180;
    const V: Record<View, [number, number]> = {top: [0, 0], three_quarter: [18 * deg, -38 * deg],
      edge: [8 * deg, 88 * deg], back: [0, 180 * deg]};
    [rotX, rotY] = V[view ?? 'top'];
    scale = 0.85;
  } else if (scene === 'hero') {
    // финал: медленный поворот 0 → 200°, лёгкое парение; чехол ниже текста
    const p = interpolate(frame, [0, total], [0, 1], {easing: ease, extrapolateRight: 'clamp'});
    rotY = -0.6 + p * (200 * Math.PI) / 180;
    y = -0.26 + 0.015 * Math.sin(frame / 12);       // центр чехла ≈ 62 % высоты кадра, под ценой
    scale = 0.64;
  } else if (scene === 'two_colours') {
    // s_two_colours: оба чехла рядом, «лесенкой» (передний ниже и ближе), синхронный поворот на 30°, лёгкий параллакс
    const p = interpolate(frame, [0, total], [0, 1], {easing: ease, extrapolateRight: 'clamp'});
    const side = slot === 0 ? -1 : 1;
    rotX = 0.12;
    rotY = (-15 + 30 * p) * (Math.PI / 180) - side * 0.1;
    scale = size ?? 0.62;
    const drift = (slot === 0 ? 0.035 : 0.012) * (p - 0.5);
    const pos: [number, number, number] = slot === 0 ? [-0.22 + drift, -0.12, 0.15] : [0.22 + drift, 0.13, -0.15];
    return (
      <group position={pos} rotation={[rotX, rotY, 0]} scale={scale}>
        <DrawNow />
        <primitive object={clone} />
      </group>
    );
  } else if (scene === 'profile') {
    // s_profile: из 3/4 поворачивается почти на ребро и останавливается (последняя треть — стоп).
    // Ровно 90° читается как «палочка» (правка владельца 29.11.2026): стоп на 72°, чуть сверху —
    // видно и тонкий торец, и лицевую сторону с тиснением, понятно, что это плоский чехол.
    const [rx, ry] = profilePose(frame, total);
    rotX = rx;
    rotY = ry;
    scale = size ?? 0.85;
    y = 0.0;
  } else {
    // переход: чехол влетает, вращаясь, закрывает кадр в середине (там склейка) и пролетает сквозь камеру
    const p = frame / Math.max(1, total);
    rotY = p * Math.PI * 2.2;
    rotX = 0.5 - p * 0.6;
    // полностью закрывает кадр лишь 2–3 кадра (иначе читается как «пустая вставка»)
    scale = interpolate(p, [0, 0.62, 0.8, 1], [0.25, 2.4, 6, 14], {easing: Easing.in(Easing.quad)});
    z = 0;
  }
  return (
    <group position={[0, y, z]} rotation={[rotX, rotY, 0]} scale={scale}>
      <DrawNow />
      <primitive object={clone} />
    </group>
  );
};

// ---------------------------------------------------------------- 3D-переходы (этап 3)
const TAN = Math.tan((15 * Math.PI) / 180);          // камера fov 30, z = 4
const toWorld = (pose: Pose2D) => {
  const x = ((pose.cx / 1080) * 2 - 1) * TAN * (1080 / 1920) * 4;
  const y = -((pose.cy / 1920) * 2 - 1) * TAN * 4;
  const pitch = (pose.pitch * Math.PI) / 180;
  const scale = (pose.h * 2 * 4 * TAN) / 1920 / Math.max(0.55, Math.cos(pitch));
  return {x, y, scale, yaw: (pose.yaw * Math.PI) / 180, pitch, roll: (pose.roll * Math.PI) / 180};
};
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const premium = Easing.bezier(0.16, 1, 0.3, 1);
const inOut = Easing.inOut(Easing.cubic);

/** Поза в момент t (0…1) перехода: старт = поза A, конец = поза B (раздел 2, п. 3). */
export const transitionPose = (kind: 'spin' | 'flip', A: Pose2D, B: Pose2D, t: number) => {
  const a = toWorld(A), b = toWorld(B);
  const tt = Math.min(1, Math.max(0, t));
  let yaw: number, move: number;
  if (kind === 'spin') {
    // t_spin_match: полный оборот вокруг вертикали (360° — приземляется лицом, как в B)
    const p = premium(tt);
    yaw = lerp(a.yaw, b.yaw + 2 * Math.PI, p);
    move = p;
  } else {
    // t_flip_profile: на ребро (≈80°) → держим 3 кадра (≈10 % длины) → ложится в позу B
    const edge = Math.abs(b.yaw) > (60 * Math.PI) / 180 ? b.yaw : (80 * Math.PI) / 180;
    if (tt < 0.45) yaw = lerp(a.yaw, edge, inOut(tt / 0.45));
    else if (tt < 0.58) yaw = edge;
    else yaw = lerp(edge, b.yaw, inOut((tt - 0.58) / 0.42));
    move = inOut(tt);
  }
  return {x: lerp(a.x, b.x, move), y: lerp(a.y, b.y, move), scale: lerp(a.scale, b.scale, move),
    yaw, pitch: lerp(a.pitch, b.pitch, move), roll: lerp(a.roll, b.roll, move)};
};

const ghostClone = (obj: THREE.Object3D, opacity: number) => {
  const c = obj.clone(true);
  c.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && mesh.material) {
      const m = (mesh.material as THREE.Material).clone();
      m.transparent = true;
      m.opacity = opacity;
      m.depthWrite = false;
      mesh.material = m;
      mesh.castShadow = false;
    }
  });
  return c;
};

/** Модель перехода + «шлейф» из 3 подкадров на быстрых поворотах (motion blur, раздел 2, п. 5). */
const TransitionModel: React.FC<{obj: THREE.Object3D; kind: 'spin' | 'flip'; A: Pose2D; B: Pose2D; frame: number;
  total: number; tune?: MaterialTune; fade: number}> = ({obj, kind, A, B, frame, total, tune, fade}) => {
  const main = useMemo(() => {
    const c = obj.clone(true);
    c.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh && mesh.material) mesh.material = (mesh.material as THREE.Material).clone();
    });
    tuneMaterials(c, tune);
    return c;
  }, [obj, tune]);
  const ghosts = useMemo(() => [0.32, 0.2, 0.1].map((o) => ghostClone(main, o)), [main]);
  // в позу B приходит до начала растворения: всё растворение 3D стоит ровно в позе B (стык с B)
  const at = (f: number) => transitionPose(kind, A, B, f / Math.max(1, total - 1 - fade));
  const now = at(frame);
  const speed = Math.abs(at(frame).yaw - at(frame - 1).yaw);        // рад/кадр
  const showGhosts = speed > 0.12;
  const place = (p: ReturnType<typeof at>, child: THREE.Object3D, key: string, draw?: boolean) => (
    <group key={key} position={[p.x, p.y, 0]} rotation={[p.pitch, p.yaw, p.roll, 'ZXY']} scale={p.scale}>
      {draw ? <DrawNow /> : null}
      <primitive object={child} />
    </group>
  );
  return (
    <>
      {place(now, main, 'main', true)}
      {showGhosts ? ghosts.map((g, k) => place(at(frame - 0.3 * (k + 1)), g, `g${k}`)) : null}
    </>
  );
};

/** Плёночное зерно под уровень исходников: 3D не должна быть чище и резче реальных кадров (раздел 4). */
const Grain: React.FC<{amount: number; seed: number}> = ({amount, seed}) =>
  amount > 0 ? (
    <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: amount, mixBlendMode: 'overlay'}}>
      <filter id={`g${seed}`}>
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={seed} stitchTiles="stitch" />
        <feColorMatrix type="saturate" values="0" />
      </filter>
      <rect width="100%" height="100%" filter={`url(#g${seed})`} />
    </svg>
  ) : null;

const PROFILE_STOP = 72;          // градусов: торец к камере, лицевая сторона ещё видна
const profilePose = (frame: number, total: number): [number, number] => {
  const p = interpolate(frame, [0, total * 0.62], [0, 1], {easing: Easing.bezier(0.16, 1, 0.3, 1),
    extrapolateRight: 'clamp'});
  return [0.06 + 0.12 * p, (-30 + (PROFILE_STOP + 30) * p) * (Math.PI / 180)];
};

/** Точка торца на экране: та же поза, что у модели (ширина 0.95, толщина 0.125 от высоты, камера fov 30, z = 4). */
const edgeOnScreen = (frame: number, total: number, size: number, W: number, H: number): [number, number] => {
  const [rx, ry] = profilePose(frame, total);
  const cam = new THREE.PerspectiveCamera(30, W / H, 0.1, 100);
  cam.position.set(0, 0, 4);
  cam.updateMatrixWorld();
  const g = new THREE.Object3D();
  g.rotation.set(rx, ry, 0);
  g.scale.setScalar(size);
  g.updateMatrixWorld();
  const pt = new THREE.Vector3(-0.475, 0.12, 0).applyMatrix4(g.matrixWorld).project(cam);
  return [(pt.x + 1) / 2 * W, (1 - pt.y) / 2 * H];
};

/** Выноска к торцу (s_profile): точка на торце и тонкая линия влево (справа — кнопки TikTok/IG). */
const Callout: React.FC<{frame: number; total: number; color: string; size: number}> = ({frame, total, color, size}) => {
  const p = interpolate(frame, [total * 0.62, total * 0.82], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
    easing: Easing.bezier(0.16, 1, 0.3, 1)});
  if (p <= 0) return null;
  const [ex, ey] = edgeOnScreen(total, total, size, 1080, 1920);
  const x0 = ex - 14, y0 = ey, len = Math.min(260, x0 - 90) * p;
  return (
    <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
      <circle cx={x0} cy={y0} r={7 * Math.min(1, p * 3)} fill={color} />
      <line x1={x0} y1={y0} x2={x0 - len} y2={y0} stroke={color} strokeWidth={3} />
    </svg>
  );
};

export const Case3D: React.FC<{src: string; scene: Scene3D; total: number; view?: View; tune?: MaterialTune;
  src2?: string; tune2?: MaterialTune; bg?: string; bgImage?: string; light?: Light3D; grain?: number; fade?: number;
  ink?: string; size?: number; bgImage2?: string; poseA?: Pose2D; poseB?: Pose2D}> = (
  {src, scene, total, view, tune, src2, tune2, bg, bgImage, light, grain = 0, fade = 0, ink, size, bgImage2,
    poseA, poseB}) => {
  const {width, height} = useVideoConfig();
  const frame = useCurrentFrame();
  const obj = useModel(src);
  const obj2 = useModel(src2 ?? src);
  const L = light ?? {x: -1, y: 1, warm: false};
  const key = L.warm ? '#fff1de' : '#ffffff';
  const trans = scene === 'spin' || scene === 'flip';
  const segment = scene === 'two_colours' || scene === 'profile' || trans;
  const back = scene === 'fly' ? 'transparent' : (bg ?? palette.paper);
  // 3 кадра кросс-фейда реальный → 3D и 3D → реальный (раздел 2, механика п. 4)
  const opacity = fade > 0 ? Math.min(interpolate(frame, [0, fade], [0, 1], {extrapolateRight: 'clamp'}),
    interpolate(frame, [total - fade, total], [1, 0], {extrapolateLeft: 'clamp'})) : 1;
  const floor = segment ? (scene === 'profile' ? -0.5 : -0.46) : -0.5;
  return (
    <div style={{position: 'absolute', inset: 0, background: back, opacity}}>
      {segment && bgImage ? (
        // фон — тот же мир: последний кадр соседнего реального плана, размытый (раздел 2, п. 6)
        <Img src={staticFile(bgImage)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%',
          objectFit: 'cover'}} />
      ) : null}
      {trans && bgImage2 ? (
        // переход: фон плавно от фона A к фону B
        <Img src={staticFile(bgImage2)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%',
          objectFit: 'cover', opacity: interpolate(frame, [total * 0.3, total * 0.7], [0, 1],
            {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}} />
      ) : null}
      {segment ? <div style={{position: 'absolute', inset: 0,
        background: 'radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.16) 100%)'}} /> : null}
      <div style={{position: 'absolute', inset: 0, filter: segment ? 'blur(0.5px)' : undefined}}>
        <ThreeCanvas width={width} height={height} shadows camera={{fov: 30, position: [0, 0, 4]}}
          gl={{alpha: true, antialias: true, preserveDrawingBuffer: true}}>
          <ambientLight intensity={0.55} />
          <directionalLight position={[2.8 * L.x, 3 * Math.max(0.4, L.y), 3]} intensity={2.2} color={key} castShadow
            shadow-mapSize-width={1024} shadow-mapSize-height={1024} />
          <directionalLight position={[-2.6 * L.x, 1, 2]} intensity={0.6} />
          {trans ? (
            // мягкая тень на плоскости фона за чехлом (руки в кадре держат чехол в воздухе — пола нет)
            <mesh position={[0, 0, -0.45]} receiveShadow>
              <planeGeometry args={[10, 10]} />
              <shadowMaterial opacity={0.1} />
            </mesh>
          ) : null}
          {scene !== 'fly' && !trans ? (
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, floor, 0]} receiveShadow>
              <planeGeometry args={[10, 10]} />
              <shadowMaterial opacity={0.2} />
            </mesh>
          ) : null}
          {obj && trans && poseA && poseB ? (
            <TransitionModel obj={obj} kind={scene as 'spin' | 'flip'} A={poseA} B={poseB} frame={frame} total={total}
              tune={tune} fade={fade} />
          ) : null}
          {obj && !trans ? <Model obj={obj} scene={scene} total={total} frame={frame} view={view} tune={tune} slot={0}
            size={size} /> : null}
          {scene === 'two_colours' && obj2 ? (
            <Model obj={obj2} scene={scene} total={total} frame={frame} tune={tune2} slot={1} size={size} />
          ) : null}
        </ThreeCanvas>
      </div>
      {segment ? <Grain amount={grain} seed={frame % 97} /> : null}
      {scene === 'profile' ? <Callout frame={frame} total={total} color={ink ?? palette.ink} size={size ?? 0.85} /> : null}
    </div>
  );
};
