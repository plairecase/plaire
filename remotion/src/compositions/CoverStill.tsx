import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {FONT, palette} from '../brand';

/** Обложка v3 (инструкция владельца «plaire-covers-v3», 07.12.2026). Холст 1080×1920.
 *  Фото уже обработано в Python (covers/grade.py): кадр, фон, свет. Здесь — только текст сценариста и тонкая
 *  графика. Все координаты посчитаны заранее (covers/layout.py, тот же шрифт TikTok Sans), компонент ничего
 *  не переносит и не сокращает. Цвета — только из брендкита, красный не используется. */
export type CoverWord = {t: string; accent?: boolean};
export type CoverText = {
  kind: 'eyebrow' | 'head' | 'label';
  lines: CoverWord[][];
  x: number; y: number; size: number; weight: number; track: number; lh: number;
  align: 'left' | 'center'; upper?: boolean;
  color: string; accent: string; muted: string;
};
export type CoverGraphic =
  | {type: 'frame'; inset: number; stroke: number}
  | {type: 'callout'; dot: [number, number]; end: [number, number]; label: string; lx: number; ly: number; size: number}
  | {type: 'index'; text: string; x: number; y: number; size: number; opacity: number; behind: true}
  | {type: 'measure'; x: number; y0: number; y1: number; label: string; lx: number; ly: number; size: number}
  | {type: 'grid'; x: number; y: number; w: number; rows: string[]; row_h: number; size: number};
export type CoverStillProps = {
  image: string;                 // covers/<id>_bg.png — обработанный кадр 1080×1920
  fg?: string | null;            // covers/<id>_fg.png — вырез чехла поверх номера G3
  items: CoverText[];
  card?: [number, number, number, number] | null;   // T3: белая плитка surface, без тени
  graphics: CoverGraphic[];
  line: string;                  // цвет линий графики (ink-muted на светлом, белый на тёмном)
  labelColor: string;
};

const Text: React.FC<{it: CoverText}> = ({it}) => (
  <div style={{position: 'absolute', left: it.x, top: it.y, transform: it.align === 'center' ? 'translateX(-50%)' : undefined,
    fontFamily: FONT, fontWeight: it.weight, fontSize: it.size, lineHeight: `${Math.round(it.size * it.lh)}px`,
    letterSpacing: `${it.track}em`, textTransform: it.upper ? 'uppercase' : undefined, textAlign: it.align,
    color: it.kind === 'eyebrow' ? it.muted : it.color, whiteSpace: 'nowrap'}}>
    {it.lines.map((ln, i) => (
      <div key={i}>
        {ln.map((w, j) => (
          <span key={j} style={w.accent ? {color: it.accent} : undefined}>{(j ? ' ' : '') + w.t}</span>
        ))}
      </div>
    ))}
  </div>
);

const Label: React.FC<{x: number; y: number; size: number; color: string; text: string}> = ({x, y, size, color, text}) => (
  <div style={{position: 'absolute', left: x, top: y, fontFamily: FONT, fontWeight: 500, fontSize: size,
    lineHeight: `${Math.round(size * 1.2)}px`, letterSpacing: '-0.02em', color, whiteSpace: 'nowrap'}}>{text}</div>
);

export const CoverStill: React.FC<CoverStillProps> = ({image, fg, items, card, graphics, line, labelColor}) => {
  const behind = graphics.filter((g) => g.type === 'index');
  const front = graphics.filter((g) => g.type !== 'index');
  return (
    <AbsoluteFill style={{backgroundColor: palette.paper}}>
      <Img src={staticFile(image)} style={{position: 'absolute', inset: 0, width: 1080, height: 1920}} />
      {behind.map((g, i) => g.type === 'index' ? (
        <div key={`b${i}`} style={{position: 'absolute', left: g.x, top: g.y, fontFamily: FONT, fontWeight: 300,
          fontSize: g.size, lineHeight: 1, letterSpacing: '-0.03em', color: line, opacity: g.opacity, whiteSpace: 'nowrap'}}>
          {g.text}</div>) : null)}
      {behind.length && fg ? <Img src={staticFile(fg)} style={{position: 'absolute', inset: 0, width: 1080, height: 1920}} /> : null}
      {card ? <div style={{position: 'absolute', left: card[0], top: card[1], width: card[2], height: card[3],
        background: palette.surface, borderRadius: 24}} /> : null}
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        {front.map((g, i) => {
          if (g.type === 'frame') {
            return <rect key={i} x={g.inset} y={g.inset} width={1080 - 2 * g.inset} height={1920 - 2 * g.inset}
              fill="none" stroke={line} strokeWidth={g.stroke} />;
          }
          if (g.type === 'callout') {
            return <g key={i}>
              <line x1={g.dot[0]} y1={g.dot[1]} x2={g.end[0]} y2={g.end[1]} stroke={line} strokeWidth={2} />
              <circle cx={g.dot[0]} cy={g.dot[1]} r={7} fill={line} />
            </g>;
          }
          if (g.type === 'measure') {
            return <g key={i} stroke={line} strokeWidth={2}>
              <line x1={g.x} y1={g.y0} x2={g.x} y2={g.y1} />
              <line x1={g.x - 8} y1={g.y0} x2={g.x + 8} y2={g.y0} />
              <line x1={g.x - 8} y1={g.y1} x2={g.x + 8} y2={g.y1} />
            </g>;
          }
          if (g.type === 'grid') {
            return <g key={i} stroke={line} strokeWidth={2}>
              {g.rows.map((_, k) => <line key={k} x1={g.x} y1={g.y + k * g.row_h} x2={g.x + g.w} y2={g.y + k * g.row_h} />)}
            </g>;
          }
          return null;
        })}
      </svg>
      {front.map((g, i) => {
        if (g.type === 'callout' || g.type === 'measure') {
          return <Label key={`l${i}`} x={g.lx} y={g.ly} size={g.size} color={labelColor} text={g.label} />;
        }
        if (g.type === 'grid') {
          return <React.Fragment key={`l${i}`}>{g.rows.map((r, k) => (
            <Label key={k} x={g.x} y={g.y + k * g.row_h + 14} size={g.size} color={labelColor} text={r} />))}</React.Fragment>;
        }
        return null;
      })}
      {items.map((it, i) => <Text key={i} it={it} />)}
    </AbsoluteFill>
  );
};
