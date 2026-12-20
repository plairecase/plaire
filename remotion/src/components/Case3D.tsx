import React, {useEffect, useMemo, useState} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {continueRender, delayRender, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {FONT, palette} from '../brand';
import {appleSpring, ease as mease} from '../motion';
import {setLook, StudioSet} from './StudioSet';

export type Scene3D = 'hero' | 'fly' | 'view' | 'two_colours' | 'profile' | 'spin' | 'flip' | 'push' | 'drop'
  | 'tumble' | 'spiral' | 'toss' | 'hero_spin' | 'float' | 'hero_reveal' | 'light_line';
type TKind = 'spin' | 'flip' | 'push' | 'drop' | 'tumble' | 'spiral' | 'toss';
const TKINDS: Scene3D[] = ['spin', 'flip', 'push', 'drop', 'tumble', 'spiral', 'toss'];
/** Поза чехла в кадре (пиксели 1080×1920, градусы) — из analyze/pose3d.py. */
export type Pose2D = {cx: number; cy: number; h: number; roll: number; yaw: number; pitch: number};
/** Свет как в соседнем реальном плане (раздел 4): откуда основной свет и тёплый ли он. */
export type Light3D = {x: number; y: number; warm: boolean};
export type View = 'top' | 'three_quarter' | 'edge' | 'back';

/** Модель .glb: нормируем по наибольшей стороне, центрируем, Y вверх (раздел 8 инструкции). */
// rgb — множитель цвета кожи по каналам (линейный, только material.color): подгонка оттенка 3D к реальному кадру
// hue / sat — сдвиг оттенка (°) и насыщенность только 3D-слоя (белый блик среды разбавляет цвет кожи, краской
// его не убрать); подбирает render3d/check_models по реальному кадру. Реальные кадры не трогаем (§9)
export type MaterialTune = {roughness?: number | null; tint?: number; normalScale?: number | null;
  rgb?: [number, number, number] | null; hue?: number | null; sat?: number | null};

export const gradeFilter = (tune?: MaterialTune): string =>
  [tune?.hue ? `hue-rotate(${tune.hue.toFixed(1)}deg)` : '', tune?.sat && tune.sat !== 1 ? `saturate(${tune.sat.toFixed(2)})` : '']
    .filter(Boolean).join(' ');

export const tuneMaterials = (obj: THREE.Object3D, tune?: MaterialTune) => {
  if (!tune) return;
  obj.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (!m || !(m as THREE.MeshStandardMaterial).isMeshStandardMaterial) return;
    const name = (m.name || '').toLowerCase();
    if (name.includes('metal') || name.includes('magnet') || m.metalness > 0.5) return;   // магниты не трогаем
    if (tune.roughness != null) m.roughness = tune.roughness;
    if (tune.tint != null && tune.tint !== 1) m.color.multiplyScalar(tune.tint);
    // оттенок — только кожа и торец (подкладка и окошко своего цвета)
    if (tune.rgb && !/lining|window/.test(name)) m.color.multiply(new THREE.Color(...tune.rgb));
    if (tune.normalScale != null && m.normalMap) m.normalScale.setScalar(tune.normalScale);
    m.needsUpdate = true;
  });
};

export const useModel = (src: string) => {
  const [obj, setObj] = useState<THREE.Object3D | null>(null);
  const [handle] = useState(() => delayRender(`3D ${src}`));
  useEffect(() => {
    new GLTFLoader().load(
      staticFile(src),
      (g) => {
        const root = g.scene;
        // рамка по вершинам в текущей позе (риг: закрыт, 0°). Без precise three.js берёт boundingBox геометрии,
        // а он у morph targets включает все цели до 180° — чехол выходил вдвое меньше и ложился плашмя (03.12)
        root.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(root, true);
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
            (o as THREE.Mesh).receiveShadow = true;
            // скользящие ракурсы: кожа не «мылится» (plaire-3d-open-rig.md, настройка рендера)
            const mats = ([] as THREE.Material[]).concat((o as THREE.Mesh).material as THREE.Material);
            for (const m of mats) {
              for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap'] as const) {
                const t = (m as THREE.MeshStandardMaterial)[k];
                if (t) t.anisotropy = 8;
              }
            }
          }
        });
        wrap.userData.clips = g.animations;      // риг: клип Open (время, с = угол / 100)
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
export const DrawNow: React.FC = () => {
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

/** Отражения окружения (металл магнитов, фольга) и мягкие тени — обязательны для рига, иначе модель
 *  выглядит пластиком (plaire-3d-open-rig.md). intensity — доля окружения (Apple: растёт со светом «край → заполнение»). */
export const RigEnv: React.FC<{intensity?: number}> = ({intensity = 0.6}) => {
  const gl = useThree((st) => st.gl);
  const scene = useThree((st) => st.scene);
  const tex = useMemo(() => {
    const pm = new THREE.PMREMGenerator(gl);
    const t = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    pm.dispose();
    return t;
  }, [gl]);
  gl.shadowMap.type = THREE.PCFSoftShadowMap;
  scene.environment = tex;
  scene.environmentIntensity = intensity;
  return null;
};

/** Тон-маппинг рига: ACES, экспозиция 1.0, вывод sRGB. */
export const RIG_GL = {toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.0,
  outputColorSpace: THREE.SRGBColorSpace};

/** Угол створки (°) по сцене: выноски — приоткрыт на 25°, чтобы было видно, что открывается; финал — медленно
 *  приоткрывается до 25° под вордмарком; остальное — закрыт (0° = старая модель один в один). */
export const openAngle = (scene: Scene3D, frame: number, total: number, angle?: number): number => {
  if (angle != null) return angle;
  if (scene === 'float') return 25;
  if (scene === 'hero') return interpolate(frame, [total * 0.35, total], [0, 25],
    {easing: Easing.bezier(0.16, 1, 0.3, 1), extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return 0;
};

const Model: React.FC<{obj: THREE.Object3D; scene: Scene3D; total: number; frame: number; view?: View;
  tune?: MaterialTune; slot?: number; size?: number; angle?: number}> = (
  {obj, scene, total, frame, view, tune, slot = 0, size, angle}) => {
  const clone = useMemo(() => {
    const c = obj.clone(true);
    c.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh && mesh.material) mesh.material = (mesh.material as THREE.Material).clone();
    });
    tuneMaterials(c, tune);
    return c;
  }, [obj, tune]);
  // риг: створка по номеру кадра (action.time, без delta — кадры воспроизводимы)
  const rig = useMemo(() => {
    const clip = (obj.userData.clips as THREE.AnimationClip[] | undefined)?.find((k) => k?.name === 'Open');
    // только настоящий клип three.js (копия через clone() — JSON без методов): иначе поза покоя (закрыт, 0°)
    if (!clip || !(clip instanceof THREE.AnimationClip)) return null;
    const mixer = new THREE.AnimationMixer(clone);
    const action = mixer.clipAction(clip);
    action.play();
    action.paused = true;
    return {mixer, action};
  }, [obj, clone]);
  if (rig) {
    rig.action.time = THREE.MathUtils.clamp(openAngle(scene, frame, total, angle), 0, 180) / 100;
    rig.mixer.update(0);
  }
  if (!clone) return null;
  const ease = Easing.bezier(0.16, 1, 0.3, 1);
  let rotY = 0, rotX = 0.35, rotZ = 0, scale = 1, x = 0, y = 0, z = 0;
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
  } else if (scene === 'hero_spin') {
    // s_hero_spin: чехол стоит вертикально, медленно 0 → 200°, свет скользит по фактуре
    const p = interpolate(frame, [0, total], [0, 1], {easing: inOut, extrapolateRight: 'clamp'});
    rotX = 0.1;
    rotY = -0.6 + p * (200 * Math.PI) / 180;
    y = 0.01 * Math.sin(frame / 12);
    scale = size ?? 0.8;
  } else if (scene === 'hero_reveal') {
    // Apple motion §4.2: камера стартует в макро у края чехла и отъезжает до целого на пружине без перелёта
    // (длительность = весь план, 2.5–3.5 с)
    const fps = 30;
    const sp = appleSpring({frame, fps, preset: {duration: Math.max(1.5, total / fps), bounce: 0}});
    z = 2.35 * (1 - sp);
    x = 0.18 * (1 - sp);
    y = -0.05 + 0.08 * (1 - sp);
    rotX = 0.32 - 0.1 * sp;
    rotY = -0.85 + 0.45 * sp;
    scale = size ?? 0.72;
  } else if (scene === 'light_line') {
    // линия света: чехол стоит почти на ребре (видно торец и лицевую сторону), свет едет вдоль края
    rotX = 0.14;
    rotY = 1.15;
    y = 0.01 * Math.sin(frame / 14);
    scale = size ?? 0.9;
  } else if (scene === 'float') {
    const [rx, ry, yy] = floatPose(frame);
    rotX = rx;
    rotY = ry;
    y = yy;
    scale = size ?? 0.55;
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
    // пролёт (правки владельца 30.11 и 01.12): чехол влетает из-за правого нижнего края, замедляется и
    // ≈ 0.45 с спокойно плывёт в центре лицом с тиснением (зритель успевает понять, что это чехол), затем
    // быстро наезжает на камеру — закрывает кадр на склейке (≈ 72 % пролёта) — и уходит за левый верхний край
    const p = Math.min(1, Math.max(0, frame / Math.max(1, total)));
    const K = FLY_K;
    // после склейки чехол уходит сразу (ease-out): кадр закрыт целиком лишь 2–3 кадра — у чёрного чехла
    // иначе ≈ 0.25 с чистого чёрного экрана, похоже на сбой (разбор 01.12)
    const pe = p <= 0.8 ? p : 0.8 + 0.2 * Easing.out(Easing.cubic)((p - 0.8) / 0.2);
    const opt = {easing: Easing.inOut(Easing.quad), extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const};
    // кадр 9:16 узкий: при проплыве чехол ≈ 60–65 % ширины кадра (камера z = 4, fov 30 → глубина ≈ −0.9…−0.5)
    x = interpolate(pe, K, [1.55, 0.04, -0.01, 0.0, -1.1], opt);
    y = interpolate(pe, K, [-2.1, -0.06, -0.02, 0.0, 1.2], opt);
    z = interpolate(pe, K, [-1.4, -0.95, -0.6, 3.25, 1.4], opt);
    // на проплыве чехол медленно поворачивается — блик скользит по коже, видна фактура и тиснение
    rotY = interpolate(pe, K, [-1.1, -0.5, -0.15, 0.1, 0.9], opt);
    rotX = interpolate(pe, K, [0.45, 0.12, 0.08, 0.05, -0.4], opt);
    rotZ = interpolate(pe, K, [0.35, 0.04, 0.0, 0.05, -0.3], opt);
    scale = 1.0;
  }
  return (
    <group position={[x, y, z]} rotation={[rotX, rotY, rotZ]} scale={scale}>
      <DrawNow />
      <primitive object={clone} />
    </group>
  );
};

/** Пролёт: ключевые моменты (доли длины): влёт, спокойный проплыв, наезд на камеру (склейка), уход. */
const FLY_K = [0, 0.22, 0.72, 0.8, 1];       // влёт 0.5 с · проплыв ≈ 1.1 с · наезд · уход
const flyBlur = (p: number) => interpolate(p, [0, 0.18, 0.22, 0.72, 0.76, 0.8, 0.88, 1], [6, 2, 0, 0, 4, 10, 6, 2],
  {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
/** Фон под пролётом мягко уходит в расфокус (глубина резкости), после склейки — обратно в резкость. */
export const flyBackdrop = (p: number) => interpolate(p, [0, 0.22, 0.8, 1], [0, 9, 9, 0],
  {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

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
export const transitionPose = (kind: TKind, A: Pose2D, B: Pose2D, t: number) => {
  const a = toWorld(A), b = toWorld(B);
  const tt = Math.min(1, Math.max(0, t));
  let yaw: number, move: number;
  if (kind === 'push') {
    // t_push_through: камера влетает в лицевую сторону чехла A до фактуры — кадр закрыт кожей к 60 %
    const e = Easing.in(Easing.cubic)(Math.min(1, tt / 0.6));
    return {x: lerp(a.x, 0, e), y: lerp(a.y, 0, e), scale: a.scale * (1 + 17 * e), yaw: lerp(a.yaw, 0, e),
      pitch: lerp(a.pitch, 0, e), roll: lerp(a.roll, 0, e)};
  }
  if (kind === 'drop') {
    // t_drop_in: падает сверху в позу B, один отскок 3.5 % высоты кадра, без мультяшности
    const Hw = 2 * TAN * 4;
    const fall = Math.min(1, tt / 0.7);
    const yy = tt < 0.7 ? lerp(b.y + Hw * 0.75, b.y, Easing.in(Easing.quad)(fall))
      : b.y + 0.035 * Hw * Math.sin(((tt - 0.7) / 0.3) * Math.PI);
    return {x: b.x, y: yy, scale: b.scale, yaw: b.yaw + (1 - fall) * 0.5, pitch: b.pitch, roll: b.roll + (1 - fall) * 0.15};
  }
  if (kind === 'tumble') {
    // t_tumble: кувырок вперёд через верхний край (360° вокруг горизонтали) — лёгкий отъезд и покачивание по
    // вертикали для объёма; приземляется лицом, как в B
    const p = premium(tt);
    const s = Math.sin(Math.PI * p);
    return {x: lerp(a.x, b.x, p), y: lerp(a.y, b.y, p) + 0.06 * s, scale: lerp(a.scale, b.scale, p) * (1 - 0.1 * s),
      yaw: lerp(a.yaw, b.yaw, p) + 0.28 * s, pitch: lerp(a.pitch, b.pitch + 2 * Math.PI, p), roll: lerp(a.roll, b.roll, p)};
  }
  if (kind === 'spiral') {
    // t_spiral: оборот в плоскости кадра (против часовой) с коротким отъездом (−30 % к середине) и наклоном
    // ~25° для объёма — «закрутка» под TikTok, посадка ровно в позу B
    const p = premium(tt);
    const s = Math.sin(Math.PI * Math.min(1, tt * 1.15));
    return {x: lerp(a.x, b.x, p), y: lerp(a.y, b.y, p), scale: lerp(a.scale, b.scale, p) * (1 - 0.3 * s),
      yaw: lerp(a.yaw, b.yaw, p) + 0.42 * s, pitch: lerp(a.pitch, b.pitch, p) - 0.18 * s,
      roll: lerp(a.roll, b.roll + 2 * Math.PI, p)};
  }
  if (kind === 'toss') {
    // t_toss: подброс — дуга вверх (≈10 % высоты кадра) с приближением к камере и один оборот вокруг
    // диагональной оси (кувырок + поворот разом), падает в позу B без отскока
    const p = premium(tt);
    const m = inOut(tt);
    const Hw = 2 * TAN * 4;
    const arc = Math.sin(Math.PI * m);
    const ax = new THREE.Vector3(0.75, 1, 0.2).normalize();
    const base = new THREE.Quaternion().setFromEuler(new THREE.Euler(lerp(a.pitch, b.pitch, m), lerp(a.yaw, b.yaw, m),
      lerp(a.roll, b.roll, m), 'ZXY'));
    const q = new THREE.Quaternion().setFromAxisAngle(ax, 2 * Math.PI * p).multiply(base);
    const e = new THREE.Euler().setFromQuaternion(q, 'ZXY');
    return {x: lerp(a.x, b.x, m), y: lerp(a.y, b.y, m) + 0.1 * Hw * arc, scale: lerp(a.scale, b.scale, m) * (1 + 0.14 * arc),
      yaw: e.y, pitch: e.x, roll: e.z};
  }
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
  // clone() копирует userData через JSON: клип Open рига становится простым объектом, и AnimationMixer падает
  // («tracks[i].createInterpolant is not a function», предпросмотр 30.12, пролёт со шлейфом) — клипы по ссылке
  c.userData.clips = obj.userData.clips;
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
const TransitionModel: React.FC<{obj: THREE.Object3D; kind: TKind; A: Pose2D; B: Pose2D; frame: number;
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
  // новые вариации (кувырок, спираль, подброс) крутятся быстрее по краям — шлейф плотнее (5 подкадров через 0.18),
  // чтобы не было «лесенки»; поворот и ребро — как были (владельцу нравятся)
  const dense = kind === 'tumble' || kind === 'spiral' || kind === 'toss';
  const ghostOp = dense ? [0.3, 0.24, 0.17, 0.11, 0.06] : [0.32, 0.2, 0.1];
  const step = dense ? 0.18 : 0.3;
  const ghosts = useMemo(() => ghostOp.map((o) => ghostClone(main, o)), [main, dense]);
  // в позу B приходит до начала растворения: всё растворение 3D стоит ровно в позе B (стык с B)
  const at = (f: number) => transitionPose(kind, A, B, f / Math.max(1, total - 1 - fade));
  const now = at(frame);
  const prev = at(frame - 1);
  const wrap = (d: number) => Math.abs(Math.atan2(Math.sin(d), Math.cos(d)));
  const speed = Math.max(wrap(now.yaw - prev.yaw), wrap(now.pitch - prev.pitch), wrap(now.roll - prev.roll)); // рад/кадр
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
      {showGhosts ? ghosts.map((g, k) => place(at(frame - step * (k + 1)), g, `g${k}`)) : null}
    </>
  );
};

/** s_float_callouts: чехол парит с лёгкой качкой. */
const floatPose = (frame: number): [number, number, number] =>
  [0.12, -0.3 + 0.12 * Math.sin(frame / 18), 0.015 * Math.sin(frame / 14)];

const project = (rot: [number, number, number], y: number, size: number, pt: [number, number, number]) => {
  const cam = new THREE.PerspectiveCamera(30, 1080 / 1920, 0.1, 100);
  cam.position.set(0, 0, 4);
  cam.updateMatrixWorld();
  const g = new THREE.Object3D();
  g.position.set(0, y, 0);
  g.rotation.set(rot[0], rot[1], rot[2]);
  g.scale.setScalar(size);
  g.updateMatrixWorld();
  const v = new THREE.Vector3(...pt).applyMatrix4(g.matrixWorld).project(cam);
  return [(v.x + 1) / 2 * 1080, (1 - v.y) / 2 * 1920];
};

/** Две выноски по очереди: тонкая линия 300 px от точки на модели + подпись (раздел 3: Eco-leather → Hidden
 *  magnetic closure). Первая — вверх, над чехлом; вторая — вниз, под чехлом; подписи не заходят на чехол,
 *  в безопасной зоне и левее кнопок TikTok/IG (x ≤ 760 ниже 840 px). */
const FloatCallouts: React.FC<{frame: number; total: number; color: string; size: number; labels: string[]}> = (
  {frame, total, color, size, labels}) => {
  const [rx, ry, yy] = floatPose(frame);
  const pts: [number, number, number][] = [[-0.22, 0.32, 0.0625], [0.2, -0.3, 0.0625]];
  const windows: [number, number][] = [[0.08, 0.52], [0.5, 0.97]];
  return (
    <svg style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
      {labels.slice(0, 2).map((label, k) => {
        const [a0, a1] = windows[k];
        const p = interpolate(frame, [total * a0, total * (a0 + 0.12)], [0, 1], {extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp', easing: Easing.bezier(0.16, 1, 0.3, 1)});
        const out = interpolate(frame, [total * a1 - 4, total * a1], [1, 0], {extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp'});
        if (p <= 0 || out <= 0) return null;
        const [x, y] = project([rx, ry, 0], yy, size, pts[k]);
        const dir = k === 0 ? -1 : 1;                   // 0 — вверх, 1 — вниз
        const y2 = y + dir * 300 * p;
        const tx = Math.min(k === 0 ? 900 : 760, Math.max(160, x));
        return (
          <g key={k} opacity={out}>
            <circle cx={x} cy={y} r={8} fill={color} />
            <line x1={x} y1={y} x2={x} y2={y2} stroke={color} strokeWidth={3} />
            <text x={tx} y={dir < 0 ? y2 - 24 : y2 + 56} fill={color} fontFamily={FONT} fontSize={48} fontWeight={500}
              textAnchor="middle" opacity={p}>{label}</text>
          </g>
        );
      })}
    </svg>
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

/** Расфокус живого плана под пролётом — отдельным слоем ПОД текстом: видео размыто, текст остаётся резким
 *  (владелец 01.12: текст может быть сзади чехла, но должен читаться). */
export const FlyBackdrop: React.FC<{total: number}> = ({total}) => {
  const frame = useCurrentFrame();
  const b = flyBackdrop(frame / Math.max(1, total));
  return (
    <div style={{position: 'absolute', inset: 0, backdropFilter: `blur(${b.toFixed(1)}px)`,
      WebkitBackdropFilter: `blur(${b.toFixed(1)}px)`, background: `rgba(0,0,0,${(0.012 * b).toFixed(3)})`}} />
  );
};

export const Case3D: React.FC<{src: string; scene: Scene3D; total: number; view?: View; tune?: MaterialTune;
  src2?: string; tune2?: MaterialTune; bg?: string; bgImage?: string; light?: Light3D; grain?: number; fade?: number;
  ink?: string; size?: number; bgImage2?: string; poseA?: Pose2D; poseB?: Pose2D; labels?: string[];
  set?: 'rich' | 'plain'; angle?: number; bgSharp?: boolean}> = (
  {src, scene, total, view, tune, src2, tune2, bg, bgImage, light, grain = 0, fade = 0, ink, size, bgImage2,
    poseA, poseB, labels, set, angle, bgSharp}) => {
  const {width, height} = useVideoConfig();
  const frame = useCurrentFrame();
  const obj = useModel(src);
  const obj2 = useModel(src2 ?? src);
  const flyGhosts = useMemo(() => (scene === 'fly' && obj ? [0.3, 0.18, 0.09].map((o) => ghostClone(obj, o)) : null),
    [scene, obj]);
  const L = light ?? {x: -1, y: 1, warm: false};
  const key = L.warm ? '#fff1de' : '#ffffff';
  const trans = TKINDS.includes(scene);
  const apple = scene === 'hero_reveal' || scene === 'light_line';
  const segment = scene === 'two_colours' || scene === 'profile' || scene === 'hero_spin' || scene === 'float' || trans || apple;
  const fpsA = 30;
  // свет «край → заполнение»: контровые сразу, заполняющий плавно включается за ~1 с после 0.3 с (кривая enter)
  const fill = apple ? interpolate(frame, [0.3 * fpsA, 1.3 * fpsA], [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: mease('enter')}) : 1;
  // линия света едет вдоль ребра (кривая move), повторно не возвращается
  const lineX = interpolate(frame, [0, total], [-1.1, 1.1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
    easing: mease('move')});
  // пролёт и «влёт в фактуру» — поверх живого кадра A (прозрачно): 3D-чехол стартует ровно на чехле A
  const clear = scene === 'fly' || scene === 'push';
  const back = clear ? 'transparent' : (bg ?? palette.paper);
  // 3 кадра кросс-фейда реальный → 3D и 3D → реальный (раздел 2, механика п. 4)
  let opacity = fade > 0 ? Math.min(interpolate(frame, [0, fade], [0, 1], {extrapolateRight: 'clamp'}),
    interpolate(frame, [total - fade, total], [1, 0], {extrapolateLeft: 'clamp'})) : 1;
  if (scene === 'push') {
    // кожа закрыла кадр → растворяется, под ней план B выходит из наезда (переход zoom у клипа B)
    opacity = Math.min(interpolate(frame, [0, 2], [0, 1], {extrapolateRight: 'clamp'}),
      interpolate(frame, [total * 0.6, total * 0.9], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  }
  const floor = segment ? (scene === 'profile' ? -0.5 : -0.46) : -0.5;
  // насыщенная площадка (владелец 03.12): у отдельных 3D-планов и финала; не у переходов поверх живого кадра
  const rich = set !== 'plain' && !clear && !trans && (segment || scene === 'hero');
  // верх подиума — под низом чехла в позе сцены (нет подиума — чехол парит / два чехла лесенкой)
  // (низ чехла: y позы − половина высоты × масштаб; −0.01 — запас на лёгкое парение sin)
  const PLINTH: Partial<Record<Scene3D, number>> = {hero_reveal: -0.385, light_line: -0.425, hero_spin: -0.385,
    profile: -0.5, hero: -0.565};
  const plinthTop = PLINTH[scene] ?? null;
  const floorY = rich ? (plinthTop !== null ? plinthTop - 0.34 : floor - 0.12) : floor;
  // «камера» 3D-перехода (владелец 04.12: «переходы профессиональнее, под TikTok»): фоны A/B резкие на стыках
  // с живыми планами; к середине — наезд 1 → 1.12 на чехол, размытие фона и вспышка света, на пике — смена фона
  // A → B за ~4 кадра (не долгий «мыльный» наплыв); к посадке камера и фон возвращаются ровно в кадр B
  const cam = trans && !clear && !!bgSharp && !!poseA;
  const T3 = Math.max(1, total - 1 - fade);                // кадр, где чехол уже в позе B
  const u3 = Math.min(1, Math.max(0, frame / T3));
  const zoom = cam ? 1 + 0.12 * Math.sin(Math.PI * u3) : 1;
  const pB = poseB ?? poseA;
  const camOrigin = cam && poseA && pB ? `${lerp(poseA.cx, pB.cx, u3).toFixed(1)}px ${lerp(poseA.cy, pB.cy, u3).toFixed(1)}px`
    : '50% 50%';
  // настоящий чехол на фонах стёрт (planner/media.erase_case) — фон может быть резким и на взлёте, и на посадке
  const blurA = cam ? 26 * Math.pow(Math.min(1, u3 / 0.5), 1.4) : 0;
  const blurB = !cam ? 0 : 26 * Math.pow(Math.min(1, Math.max(0, (1 - u3) / 0.5)), 2.2);
  const swapB = cam ? interpolate(u3, [0.44, 0.56], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 0;
  const flash = cam ? 0.2 * Math.exp(-Math.pow((u3 - 0.5) / 0.09, 2)) : 0;
  const bgFilter = (b: number) => [b > 0.3 ? `blur(${b.toFixed(1)}px)` : '', flash > 0.005 ? `brightness(${(1 + flash).toFixed(3)})` : '']
    .filter(Boolean).join(' ') || undefined;
  const isBlack = /black/i.test(src);
  const look = setLook(isBlack ? 'black' : 'cognac');
  const dk = isBlack ? 0.45 : 1;
  return (
    <div style={{position: 'absolute', inset: 0, background: back, opacity, overflow: 'hidden'}}>
      <div style={{position: 'absolute', inset: 0, transform: zoom > 1.0005 ? `scale(${zoom.toFixed(4)})` : undefined,
        transformOrigin: camOrigin}}>
      {apple ? (
        // фон-градиент paper → stone, мягкая контактная тень (слои: фон, тень, чехол, текст)
        <div style={{position: 'absolute', inset: 0,
          background: `radial-gradient(ellipse at 50% 42%, ${palette.paper} 0%, ${palette.stone} 78%)`}} />
      ) : null}
      {apple && !rich ? <div style={{position: 'absolute', left: '28%', right: '28%', top: '61%', height: '5%', borderRadius: '50%',
        background: 'radial-gradient(ellipse at center, rgba(0,0,0,0.22) 0%, rgba(0,0,0,0) 70%)', filter: 'blur(10px)',
        opacity: fill}} /> : null}
      {cam && bgImage ? (
        <>
          <Img src={staticFile(bgImage)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%',
            objectFit: 'cover', filter: bgFilter(blurA)}} />
          {bgImage2 ? <Img src={staticFile(bgImage2)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%',
            objectFit: 'cover', opacity: swapB, filter: bgFilter(blurB)}} /> : null}
          {/* лёгкая светлая вуаль по мере размытия: 3D-чехол читается на пёстром фоне */}
          <div style={{position: 'absolute', inset: 0, background: 'rgb(238,236,232)',
            opacity: 0.16 * Math.max(blurA * (1 - swapB), blurB * swapB) / 28}} />
        </>
      ) : null}
      {segment && bgImage && !clear && !apple && !rich && !cam ? (
        // фон — тот же мир: последний кадр соседнего реального плана, размытый (раздел 2, п. 6)
        <Img src={staticFile(bgImage)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%',
          objectFit: 'cover'}} />
      ) : null}
      {trans && bgImage2 && !cam ? (
        // переход: фон плавно от фона A к фону B
        <Img src={staticFile(bgImage2)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%',
          objectFit: 'cover', opacity: interpolate(frame, [total * 0.3, total * 0.7], [0, 1],
            {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}} />
      ) : null}
      {segment && !clear ? <div style={{position: 'absolute', inset: 0,
        background: 'radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.16) 100%)'}} /> : null}
      <div style={{position: 'absolute', inset: 0, filter: [segment ? 'blur(0.5px)'
        : scene === 'fly' ? `blur(${flyBlur(frame / Math.max(1, total)).toFixed(1)}px)` : '',
        rich ? '' : gradeFilter(tune)].filter(Boolean).join(' ') || undefined}}>
        <ThreeCanvas width={width} height={height} shadows camera={{fov: 30, position: [0, 0, 4]}}
          gl={{alpha: true, antialias: true, preserveDrawingBuffer: true, ...RIG_GL,
            ...(scene === 'fly' ? {toneMappingExposure: 1.15} : {})}}>
          <RigEnv intensity={(apple ? 0.08 + 0.22 * fill : 0.3) * (apple && isBlack ? 0.3 : 1)} />
          {apple ? (
            <>
              {/* чёрная кожа: контровые и линия света слабее — иначе блик заливает лицевую сторону и
                  «Midnight Black» выглядит серебристо-серым (ролик 03.12) */}
              <ambientLight intensity={0.08 + 0.4 * fill} />
              <directionalLight position={[-3, 1.6, -3]} intensity={3.4 * dk} color="#eef2ff" />
              <directionalLight position={[3.2, 1.0, -2.6]} intensity={2.8 * dk} />
              <directionalLight position={[0, 3.5, -2]} intensity={1.6 * dk} />
              <directionalLight position={[-1.8, 2.4, 3.2]} intensity={2.2 * fill * (isBlack ? 0.7 : 1)} color={key} castShadow
                shadow-mapSize-width={1024} shadow-mapSize-height={1024} />
              {scene === 'light_line' ? (
                <pointLight position={[lineX, 0.35, 0.55]} intensity={6 * dk * dk} distance={1.6} decay={2} />
              ) : null}
            </>
          ) : scene === 'fly' ? (
            // студийный свет для пролёта (владелец 01.12: «добавь освещение»): мягкий верх, ключевой сверху
            // слева, контровые сзади — светятся края и прострочка, и блик, который бежит по коже на проплыве
            <>
              <ambientLight intensity={0.22} />
              <hemisphereLight args={['#ffffff', '#3a3a3a', 0.7]} />
              <directionalLight position={[-2, 3, 3]} intensity={2.6} color={key} />
              <directionalLight position={[-3, 1.5, -3]} intensity={3.6} color="#e8eeff" />
              <directionalLight position={[3, 0.8, -3]} intensity={3.0} />
              <pointLight position={[interpolate(frame / Math.max(1, total), [0.22, 0.72], [-1.6, 1.6],
                {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}), 0.6, 0.5]} intensity={5} distance={6} decay={1.5} />
            </>
          ) : (
            <>
              <ambientLight intensity={0.3} />
              <directionalLight position={[2.8 * L.x, 3 * Math.max(0.4, L.y), 3]} intensity={2.2} color={key} castShadow
                shadow-mapSize-width={1024} shadow-mapSize-height={1024} />
              <directionalLight position={[-2.6 * L.x, 1, 2]} intensity={0.6} />
            </>
          )}
          {trans && !clear ? (
            // мягкая тень на плоскости фона за чехлом (руки в кадре держат чехол в воздухе — пола нет)
            <mesh position={[0, 0, -0.45]} receiveShadow>
              <planeGeometry args={[10, 10]} />
              <shadowMaterial opacity={0.1} />
            </mesh>
          ) : null}
          {rich ? <StudioSet floorY={floorY} plinthTop={plinthTop} look={look} clearFront={scene === 'float'} /> : null}
          {rich ? (
            // мягкий заполняющий свет площадки и тени от объектов (ключ сверху слева, как у реальных съёмок)
            <>
              <hemisphereLight args={['#fffaf2', '#b9ab98', 0.12]} />
              <directionalLight position={[-1.6, 3.2, 2.4]} intensity={1.1} color={key} castShadow
                shadow-mapSize-width={2048} shadow-mapSize-height={2048} shadow-camera-left={-2} shadow-camera-right={2}
                shadow-camera-top={2} shadow-camera-bottom={-2} shadow-bias={-0.0004} shadow-radius={6} />
            </>
          ) : null}
          {scene !== 'fly' && !trans && !rich ? (
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, floor, 0]} receiveShadow>
              <planeGeometry args={[10, 10]} />
              <shadowMaterial opacity={0.2} />
            </mesh>
          ) : null}
          {obj && trans && poseA ? (
            <TransitionModel obj={obj} kind={scene as TKind} A={poseA} B={poseB ?? poseA} frame={frame} total={total}
              tune={tune} fade={fade} />
          ) : null}
          {obj && !trans ? <Model obj={obj} scene={scene} total={total} frame={frame} view={view} angle={angle}
            tune={scene === 'fly' ? {...(tune ?? {}), normalScale: 0.3, roughness: 0.42} : tune} slot={0} size={size} /> : null}
          {/* пролёт: «шлейф» из 3 подкадров — смаз движения, как у быстрого переноса продукта в рекламе */}
          {scene === 'fly' && flyGhosts ? flyGhosts.map((g, k) => (
            <Model key={`fg${k}`} obj={g} scene={scene} total={total} frame={frame - 0.35 * (k + 1)} tune={undefined} />
          )) : null}
          {scene === 'two_colours' && obj2 ? (
            <Model obj={obj2} scene={scene} total={total} frame={frame} tune={tune2} slot={1} size={size} />
          ) : null}
        </ThreeCanvas>
      </div>
      </div>
      {segment && !clear ? <Grain amount={grain} seed={frame % 97} /> : null}
      {scene === 'profile' ? <Callout frame={frame} total={total} color={ink ?? palette.ink} size={size ?? 0.85} /> : null}
      {scene === 'float' ? <FloatCallouts frame={frame} total={total} color={ink ?? palette.ink} size={size ?? 0.55}
        labels={labels ?? ['Eco-leather', 'Hidden magnetic closure']} /> : null}
    </div>
  );
};
