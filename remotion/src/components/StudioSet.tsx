import React, {useMemo} from 'react';
import * as THREE from 'three';
import {palette} from '../brand';

/** Насыщенная 3D-площадка для чехла (владелец 03.12: «намного насыщенный фон с подходящими объектами»).
 *  Натюрморт как в рекламе аксессуаров: циклорама, травертиновый подиум, каменные блоки, керамика и латунь,
 *  ваза с сухой веткой, складка льна. Всё процедурное (без чужих моделей, логотипов и брендов).
 *  Верх кадра (зона текста y 270–560 px) — ровный фон: объекты ниже линии ≈ 0.3 в координатах сцены.
 *  Камера: z = 4, fov 30 (видимая половина высоты при z = 0 ≈ 1.07, половина ширины ≈ 0.6). */

export type SetLook = {wall: string; floor: string; plinth: string; block: string; accent: string; ceramic: string;
  cloth: string; stem: string};

/** Цвета площадки от цвета чехла: к коньяку — холодноватый светлый камень и графит; к чёрному — тёплый
 *  травертин, коньячная керамика и латунь (контраст с чехлом, палитра бренда). */
export const setLook = (caseColor: 'cognac' | 'black' | string): SetLook => caseColor === 'black'
  ? {wall: '#d8ccbb', floor: '#e4d9c9', plinth: '#efe6d8', block: '#c9b8a2', accent: '#b08d57', ceramic: palette.cognac,
    cloth: '#d9cbb6', stem: '#a8865a'}
  : {wall: '#d4d0c8', floor: '#e2ded6', plinth: '#f1ede6', block: '#bdb6aa', accent: '#b08d57', ceramic: palette.ink,
    cloth: '#cfc6b8', stem: '#9c8460'};

// детерминированный шум (кадры рендерятся в разных процессах — картинка одна и та же)
const rnd = (seed: number) => () => {
  seed = (seed * 16807) % 2147483647;
  return (seed - 1) / 2147483646;
};

/** Текстура травертина/камня: мелкие поры и мягкие полосы; цвет — в материале. */
const useStoneTexture = (seed: number, pores = 900, bands = true) => useMemo(() => {
  const c = document.createElement('canvas');
  c.width = c.height = 512;
  const g = c.getContext('2d')!;
  g.fillStyle = '#ffffff';
  g.fillRect(0, 0, 512, 512);
  const r = rnd(seed);
  if (bands) {
    for (let i = 0; i < 14; i++) {
      const y = r() * 512;
      g.fillStyle = `rgba(120,105,85,${0.03 + 0.05 * r()})`;
      g.fillRect(0, y, 512, 2 + r() * 10);
    }
  }
  for (let i = 0; i < pores; i++) {
    g.fillStyle = `rgba(90,80,65,${0.12 + 0.3 * r()})`;
    g.beginPath();
    g.ellipse(r() * 512, r() * 512, 0.6 + r() * 2.6, 0.4 + r() * 1.2, 0, 0, Math.PI * 2);
    g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}, [seed, pores, bands]);

/** Циклорама: пол плавно переходит в стену (без линии горизонта). */
const useCyc = (floorY: number) => useMemo(() => {
  const w = 9;
  const zFront = 3.2;
  const zBack = -1.9;
  const R = 1.1;
  const wallH = 5;
  const floorLen = zFront - (zBack + R);
  const arc = (Math.PI / 2) * R;
  const total = floorLen + arc + wallH;
  const seg = 80;
  const geo = new THREE.PlaneGeometry(w, total, 1, seg);
  const pos = geo.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < pos.count; i++) {
    const s = (pos.getY(i) + total / 2);          // 0 … total вдоль профиля, от переднего края
    let y: number;
    let z: number;
    if (s <= floorLen) {
      y = floorY;
      z = zFront - s;
    } else if (s <= floorLen + arc) {
      const a = (s - floorLen) / R;
      y = floorY + R - R * Math.cos(a);
      z = zBack + R - R * Math.sin(a);
    } else {
      y = floorY + R + (s - floorLen - arc);
      z = zBack;
    }
    pos.setXYZ(i, pos.getX(i), y, z);
  }
  geo.computeVertexNormals();
  return geo;
}, [floorY]);

/** Ветка: изогнутый стебель и мелкие сухие листья вдоль него. */
const Branch: React.FC<{base: [number, number, number]; color: string; seed: number}> = ({base, color, seed}) => {
  const parts = useMemo(() => {
    const r = rnd(seed);
    const out: {tube: THREE.TubeGeometry; leaves: [number, number, number, number][]}[] = [];
    for (let k = 0; k < 3; k++) {
      const lean = -0.12 + 0.12 * k + (r() - 0.5) * 0.05;
      const h = 0.42 + r() * 0.16;
      const pts = [0, 0.33, 0.66, 1].map((t) => new THREE.Vector3(lean * t * t * 1.4, h * t, (r() - 0.5) * 0.03 * t));
      const curve = new THREE.CatmullRomCurve3(pts);
      const tube = new THREE.TubeGeometry(curve, 24, 0.0045, 6, false);
      const leaves: [number, number, number, number][] = [];
      for (let j = 0; j < 9; j++) {
        const t = 0.35 + 0.65 * (j / 9);
        const p = curve.getPoint(t);
        leaves.push([p.x, p.y, p.z, (j % 2 ? 1 : -1) * (0.5 + r() * 0.4)]);
      }
      out.push({tube, leaves});
    }
    return out;
  }, [seed]);
  return (
    <group position={base}>
      {parts.map((p, k) => (
        <group key={k}>
          <mesh geometry={p.tube} castShadow>
            <meshStandardMaterial color={color} roughness={0.9} />
          </mesh>
          {p.leaves.map(([x, y, z, a], j) => (
            <mesh key={j} position={[x, y, z]} rotation={[0, 0, a]} scale={[0.012, 0.03, 0.004]} castShadow>
              <sphereGeometry args={[1, 8, 6]} />
              <meshStandardMaterial color={color} roughness={0.95} />
            </mesh>
          ))}
        </group>
      ))}
    </group>
  );
};

/** Складка льна: плоскость с мягкими волнами, свисает с края подиума. */
const useCloth = () => useMemo(() => {
  const geo = new THREE.PlaneGeometry(0.62, 0.5, 40, 30);
  const pos = geo.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const v = (y + 0.25) / 0.5;                     // 0 — низ (свисает), 1 — на подиуме
    const fold = 0.018 * Math.sin(x * 26 + v * 2) * (1 - v) + 0.006 * Math.sin(x * 61);
    // верхняя половина лежит на подиуме, нижняя загибается вниз по краю
    if (v > 0.5) pos.setXYZ(i, x, 0, -(v - 0.5) * 0.5 + fold * 0.3);
    else pos.setXYZ(i, x, -(0.5 - v) * 0.5, fold + 0.004);
  }
  geo.computeVertexNormals();
  return geo;
}, []);

export const StudioSet: React.FC<{floorY: number; plinthTop?: number | null; look: SetLook; plinthR?: number;
  clearFront?: boolean}> = ({floorY, plinthTop, look, plinthR = 0.4, clearFront = false}) => {
  const cyc = useCyc(floorY);
  const trav = useStoneTexture(7);
  const stone = useStoneTexture(19, 500, false);
  const cloth = useCloth();
  useMemo(() => {
    trav.repeat.set(1.5, 1);
    stone.repeat.set(1, 1);
  }, [trav, stone]);
  const top = plinthTop ?? null;
  const plinthH = top !== null ? top - floorY : 0;
  return (
    <group>
      {/* циклорама */}
      <mesh geometry={cyc} receiveShadow>
        <meshStandardMaterial color={look.wall} roughness={0.95} side={THREE.DoubleSide} />
      </mesh>
      {/* травертиновый подиум под чехлом */}
      {top !== null && plinthH > 0.02 ? (
        <group position={[0, floorY + plinthH / 2, -0.06]}>
          <mesh castShadow receiveShadow>
            <cylinderGeometry args={[plinthR, plinthR, plinthH, 72]} />
            <meshStandardMaterial color={look.plinth} map={trav} roughness={0.82} />
          </mesh>
          {/* лён на краю подиума, спереди слева */}
          <mesh geometry={cloth} position={[-0.2, plinthH / 2 + 0.002, plinthR * 0.55]} rotation={[0, 0.35, 0]}
            receiveShadow castShadow>
            <meshStandardMaterial color={look.cloth} roughness={1} side={THREE.DoubleSide} />
          </mesh>
        </group>
      ) : null}
      {/* низкий каменный блок слева сзади, на нём латунная сфера */}
      <group position={[-0.62, floorY, -0.75]}>
        <mesh position={[0, 0.16, 0]} castShadow receiveShadow>
          <boxGeometry args={[0.55, 0.32, 0.42]} />
          <meshStandardMaterial color={look.block} map={stone} roughness={0.9} />
        </mesh>
        <mesh position={[0.08, 0.32 + 0.065, 0.05]} castShadow>
          <sphereGeometry args={[0.065, 48, 32]} />
          <meshStandardMaterial color={look.accent} metalness={1} roughness={0.32} />
        </mesh>
      </group>
      {/* высокий цилиндр справа сзади и ваза с сухой веткой на нём */}
      <group position={[0.62, floorY, -1.05]}>
        <mesh position={[0, 0.3, 0]} castShadow receiveShadow>
          <cylinderGeometry args={[0.2, 0.2, 0.6, 64]} />
          <meshStandardMaterial color={look.plinth} map={trav} roughness={0.85} />
        </mesh>
        <mesh position={[-0.02, 0.6 + 0.11, 0]} castShadow>
          <cylinderGeometry args={[0.05, 0.065, 0.22, 48]} />
          <meshStandardMaterial color={look.ceramic} roughness={0.55} />
        </mesh>
        <Branch base={[-0.02, 0.8, 0]} color={look.stem} seed={3} />
      </group>
      {/* матовая керамическая сфера на полу спереди справа (нет у выносок внизу кадра) */}
      {clearFront ? null : <mesh position={[0.46, floorY + 0.1, 0.45]} castShadow receiveShadow>
        <sphereGeometry args={[0.1, 64, 48]} />
        <meshStandardMaterial color={look.ceramic} roughness={0.6} />
      </mesh>}
      {/* плоский камень спереди слева */}
      <mesh position={[-0.42, floorY + 0.02, 0.62]} rotation={[0, 0.5, 0]} castShadow receiveShadow scale={[1, 0.25, 0.7]}>
        <cylinderGeometry args={[0.13, 0.14, 0.16, 40]} />
        <meshStandardMaterial color={look.block} map={stone} roughness={0.9} />
      </mesh>
    </group>
  );
};
