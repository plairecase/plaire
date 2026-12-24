import React from 'react';

/** Мягкая тень только вокруг букв белой надписи — вместо затемнения полосой на всю ширину кадра (24.12: на светлой стене
 *  полоса была серой, а солнечная съёмка под ней тускнела). Копия надписи: толстый обвод и размытие; у самых букв фон темнее на
 *  0,9 силы (замер 24.12), дальше она сходит на нет за 90 px. Силу считает make_videos.text_tone. */
const STROKE = 0.6;               // em
const BLUR = 0.5;                 // em: резче — на ровном небе видно пятно по контуру букв
const REACH = 1.2;                // обвод размыт — добираем до 0,9 силы у букв

/** Куски строки, которые не рвутся («€19 · No / code needed» → «€19 · / No code needed»). */
export const parts = (ln: string): string[] => (ln.includes(' · ') ? ln.split(/(?<= ·) /) : [ln]);

export const Shade: React.FC<{lines: string[]; style: React.CSSProperties; alpha?: number; opacity: number;
  shown?: (word: number) => number}> = ({lines, style, alpha = 0.38, opacity, shown = () => 1}) => {
  let k = 0;                      // тень слова приходит вместе со словом: тёмного пятна впереди букв нет
  return (
    <div aria-hidden style={{position: 'absolute', textWrap: 'balance', ...style, color: '#000', textShadow: 'none',
      WebkitTextStroke: `${STROKE}em #000`, filter: `blur(${BLUR}em)`, opacity: Math.min(0.85, REACH * alpha) * opacity}}>
      {lines.map((ln, li) => (
        <div key={li}>
          {parts(ln).map((part, gi, all) => (
            <span key={gi} style={all.length > 1 ? {display: 'inline-block', whiteSpace: 'nowrap'} : undefined}>
              {part.split(' ').filter(Boolean).map((w, wi) => (
                <span key={wi} style={{marginRight: '0.22em', display: 'inline-block', opacity: shown(k++)}}>{w}</span>
              ))}
            </span>
          ))}
        </div>
      ))}
    </div>
  );
};
