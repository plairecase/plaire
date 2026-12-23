import {continueRender, delayRender, staticFile} from 'remotion';
import {brand} from './brand';

const FACES = [
  {file: 'fonts/TikTokSans-300-normal.ttf', weight: '300', stretch: '100%'},
  {file: 'fonts/TikTokSans-400-normal.ttf', weight: '400', stretch: '100%'},
  {file: 'fonts/TikTokSans-500-normal.ttf', weight: '500', stretch: '100%'},
  {file: 'fonts/TikTokSans-500-expanded.ttf', weight: '500', stretch: '125%'},
  {file: 'fonts/TikTokSans-600-normal.ttf', weight: '600', stretch: '100%'},
];

// Текст в роликах — как у Apple (владелец 01.12: «нужен как Apple motion»). SF Pro по лицензии нельзя использовать
// вне устройств Apple — берём Inter Display (OFL, лицензия в public/fonts/Inter-LICENSE.txt), ближайший аналог.
export const DISPLAY_FAMILY = 'Inter Display';
const DISPLAY_FACES = [
  {file: 'fonts/InterDisplay-Medium.woff2', weight: '500'},
  {file: 'fonts/InterDisplay-SemiBold.woff2', weight: '600'},
  {file: 'fonts/InterDisplay-Bold.woff2', weight: '700'},
];

// Переменный TikTok Sans (оси wdth 75–150, wght 300–900; латиница + €) — для пресетов width_morph / weight_morph
// (docs/apple-motion.md §3). Google Fonts, OFL 1.1.
export const VAR_FAMILY = 'TikTok Sans VF';
const VAR_FACE = {file: 'fonts/TikTokSans-VF-latin.woff2', weight: '300 900', stretch: '75% 150%'};

let arrived: () => void = () => undefined;
/** Все шрифты на месте — раньше места букв мерить нельзя (components/Letters.tsx). */
export const fontsReady = new Promise<void>((r) => {
  arrived = r;
});

let started = false;
export const loadFonts = () => {
  if (started || typeof document === 'undefined') return;
  started = true;
  const handle = delayRender('TikTok Sans');
  Promise.all([
    new FontFace(VAR_FAMILY, `url(${staticFile(VAR_FACE.file)}) format('woff2')`,
      {weight: VAR_FACE.weight, stretch: VAR_FACE.stretch})
      .load()
      .then((ff) => document.fonts.add(ff)),
    ...DISPLAY_FACES.map((f) =>
      new FontFace(DISPLAY_FAMILY, `url(${staticFile(f.file)}) format('woff2')`, {weight: f.weight})
        .load()
        .then((ff) => document.fonts.add(ff)),
    ),
    ...FACES.map((f) =>
      new FontFace(brand.type.font, `url(${staticFile(f.file)}) format('truetype')`, {
        weight: f.weight,
        stretch: f.stretch,
      })
        .load()
        .then((ff) => document.fonts.add(ff)),
    ),
  ])
    .then(() => {
      arrived();
      continueRender(handle);
    })
    .catch((e) => {
      // без шрифта рендер не продолжаем: другой шрифт запрещён
      throw new Error('Не загрузился TikTok Sans: ' + e);
    });
};
