export type TextColor = 'ink' | 'white';

export type TransitionType = 'cut' | 'zoom' | 'push' | 'whip' | 'punch' | 'impact' | 'zoom_blur' | 'zoom_spin'
  | 'whip_blur' | 'snap';

export type Transition = {
  type: TransitionType;
  frames: number;           // длительность перехода (для zoom/push/whip = перекрытие планов)
  dir?: number;             // whip_blur: 1 — входящий прилетает справа (камера рвётся вправо), −1 — слева
  jump?: boolean;           // snap: действие внутри дубля перескочило вперёд — новая крупность сразу, с мягкой посадкой
  by?: number;              // punch: насколько кадр крупнее в начале (нет — 0.12)
};

export type ClipSpec = {
  src: string;              // путь в public/, например clips/c0.mp4
  from: number;             // кадр начала на таймлайне
  durationInFrames: number; // включая перекрытие для перехода
  pushIn?: [number, number];// масштаб в начале и в конце плана (премиум)
  transitionIn?: Transition;
  transitionOut?: Transition;
  offsetY?: number;         // сдвиг кадра вниз, px (финал promote: чехол не под текстом)
  pivot?: number;           // высота на экране, px, от которой растёт кадр: строка под надписью (нет — центр кадра)
  // карточка конца: чехол на весь кадр, фон ровный — с кадра at за frames кадров картинка плавно съезжает вниз на px и
  // освобождает верх под логотип (planner/script_video.card_spot)
  slide?: {at: number; frames: number; px: number};
  startFrom?: number;       // с какого кадра клипа начинать (вторая половина плана после jump-zoom)
  role?: string;            // роль плана (для разбивки и проверок)
  punch?: boolean;          // вторая половина плана после резкого наезда
  fill?: boolean;           // кадр уменьшен на ровном фоне — сверху поле под текст
  fillColor?: string;       // цвет поля (по верхнему краю кадра)
  fillGradient?: string;    // поле по ширине кадра: CSS-градиент цветов верхнего края
  freeze?: boolean;         // луп спокойного монтажа: стоп-кадр (кадр 0 ролика)
  preroll?: boolean;   // луп = живой разбег дубля перед кадром 0
  holdStart?: number;  // луп-разбег: кадров стоп-кадра в начале (разбег короче лупа)
  // виртуальная камера Apple motion: наезд по кривой move, линейный дрейф (% кадра/с, x/y), motion blur на переходах;
  // pan — проезд за план [x0, y0, x1, y1] в % кадра, roll — поворот [от, до] в градусах (кривая move, 17.12 вечер)
  camera?: {drift?: [number, number]; motionBlur?: number; pan?: [number, number, number, number]; roll?: [number, number]};
  // «текст за чехлом» (движки качества, этап C): альфа-видео чехла того же плана (SAM 2.1), кладётся поверх текста
  matte?: string;
  matteFrom?: number;       // с какого кадра плана: до него пальцы на словах, и надпись стоит поверх них
  same?: boolean;           // тот же дубль продолжается (planner/story): склейка snap, без смаза и смены места
  pack?: boolean;           // последний план: закрытый чехол с логотипом и сайтом (planner/story)
};

/** Apple-style motion текста (planner/motion.py → MotionText): кадры относительно начала экрана. */
export type MotionSpec = {
  style: 'apple' | 'native';
  // ready — слова стоят, dot — последний знак ждёт щелчка (land): planner/lines.py
  enter: {preset: string; start: number; land: number; frames: number; spring?: {duration: number; bounce: number};
    ready?: number; dot?: boolean};
  accent: {preset: string; word: number; pair?: number; start: number; land: number} | null;   // pair — «condom case»: второе слово названия
  exit: {preset: string; start: number; end: number} | null;
  drift: {dir: number; pct_per_s: number};
  stagger: number;
  // толчок масштаба на каждую долю — выключен (17.12 вечер «убери тряску текста»), поле оставлено для старых планов
  pulse?: {beat: number; start: number; end: number; amp?: number} | null;
};

export type TextScreen = {
  from: number;
  durationInFrames: number;
  text: string;
  eyebrow?: string;
  animateIn: boolean;       // первый экран = обложка, виден с кадра 0
  color?: TextColor;        // цвет по кадру под текстом (иначе общий textColor)
  plate?: boolean;          // тёмная плашка под текстом на пёстром/среднем фоне (fix-03)
  top?: number;             // y блока текста, px (по умолчанию 300; ниже чехла, если он высоко)
  holdEnd?: boolean;        // луп: текст держится до последнего кадра
  callout?: {x: number; y: number; until?: number};   // выноска к слоту, px; until — кадр, до которого видна
  scrim?: boolean;          // мягкое затемнение сверху под белым текстом на пёстром фоне
  scrimAlpha?: number;      // сила затемнения (по яркости фона под надписью; нет — 0.38)
  glow?: number[];          // [r, g, b, сила]: светлый ореол тёмной надписи над предметами — цвета самой стены
  box?: boolean;            // тёмная подложка под надписью L1 (план масштаба владельца: сверху пёстро — растение, предметы)
  layout?: 'L1' | 'L2' | 'L3' | 'L4' | 'L5';   // ролики по сценарию: раскладка текста (ScriptText)
  size?: number;            // L1: размер букв, px (нет — 92): один на все надписи ролика (planner/rows)
  anim?: 'none' | 'slide_up' | 'words' | 'reveal' | 'type_on';
  motion?: MotionSpec;      // Apple-style motion (docs/apple-motion.md), при config.motion.apple_enabled или тесте
  stage?: boolean;          // текст этого экрана рисует сцена (Stage), не ScriptText
};

export type EndFrameSpec = {
  from: number;
  durationInFrames: number;
  color: TextColor;
  eyebrow?: string;
  price?: string;
  site: string;
  shipping?: string;
  tagTop?: number;          // y ценника: ниже чехла, выше 1248
  // карточка конца ролика по сценарию (владелец 21.12 «Добавь конец»): логотип + сайт поверх живого кадра,
  // только появление (без наезда и сдвига), мягкое затемнение сверху под белым логотипом
  card?: boolean;
  scrim?: boolean;
  logo?: string | null;     // файл логотипа владельца (public/brand_logo); нет — векторный PLAIRE
  logoAspect?: number;      // высота / ширина файла логотипа
  what?: string | null;     // что это за вещь — строкой под логотипом («The condom case»)
  cost?: string | null;     // цена — в строке с названием вещи («The condom case · €29»); владелец 01.01 «Начинай с 1,2,3»
  ship?: string | null;     // доставка — в строке с адресом («plaire.eu · Free EU shipping»)
  cta?: string | null;      // призыв кнопкой под логотипом («Link in bio»); нет — логотип и сайт
  top?: number;             // верх карточки, px: там, где нет чехла (planner/script_video.card_spot); обычно 300
  size?: number;            // 1 — обычная; 0.82 — поменьше, чтобы не лечь на чехол
  deep?: boolean;           // чехол на весь кадр — затемнение гуще
};

export type Layer3D = {
  // fly — переход-пролёт; hero — финал promote на бумаге;
  // two_colours / profile — 3D-планы внутри ролика (s_two_colours, s_profile)
  // spin / flip / tumble / spiral / toss — 3D-переходы t_spin_match / t_flip_profile / t_tumble / t_spiral / t_toss
  // (поза A → поза B)
  // push / drop — t_push_through / t_drop_in; hero_spin / float — s_hero_spin / s_float_callouts
  // hero_reveal / light_line — Apple motion §4.2: отъезд из макро со светом «край → заполнение», линия света по ребру
  type: 'fly' | 'hero' | 'two_colours' | 'profile' | 'spin' | 'flip' | 'push' | 'drop' | 'tumble' | 'spiral' | 'toss' | 'hero_spin' | 'float'
    | 'hero_reveal' | 'light_line';
  labels?: string[];         // подписи выносок (float)
  set?: 'rich' | 'plain';    // площадка 3D-плана: rich — натюрморт (по умолчанию), plain — прежний фон
  model: string;             // путь в public/, например models/cognac.glb
  model2?: string;           // второй чехол (two_colours)
  tune?: {roughness?: number | null; tint?: number; normalScale?: number | null};
  tune2?: {roughness?: number | null; tint?: number; normalScale?: number | null};
  bg?: string;               // фон мира (из соседнего реального плана)
  bgImage?: string;          // размытый кадр соседнего реального плана (public/), поверх bg
  size?: number;             // масштаб модели: чехол того же размера, что в соседнем кадре
  bgImage2?: string;         // переход: размытый кадр плана B (фон плавно A → B)
  bgSharp?: boolean;         // переход: фоны A/B резкие — размытие, наезд камеры и вспышку на смене рисует Case3D
  poseA?: {cx: number; cy: number; h: number; roll: number; yaw: number; pitch: number};
  poseB?: {cx: number; cy: number; h: number; roll: number; yaw: number; pitch: number};
  light?: {x: number; y: number; warm: boolean};
  grain?: number;            // зерно под исходники, 0…0.2
  fade?: number;             // кадров кросс-фейда на входе и выходе
  ink?: string;              // цвет выноски
  from: number;
  durationInFrames: number;
};

/** Выноска к детали 3D-чехла (точки деталей из рендера Blender, manifest 3d_library). */
export type CalloutSpec = {
  feature: string;          // magnet | window | edge | face | logo
  label: string;            // факт из brand.json (product.facts), не выдумываем
  side: 'left' | 'right';
  at: number;               // кадр появления от начала сцены
};

/** Сцена reference-приёмов (planner/hybrid.py → Stage): поле, крупное слово, 3D-чехол без фона, выноски, логотип. */
export type StageSpec = {
  from: number;
  durationInFrames: number;
  kind: 'hook' | 'feature' | 'end' | 'loop';
  field: string;            // цвет поля
  field2?: string;          // центр радиального градиента поля (светлее)
  ink: string;              // цвет текста, выносок и логотипа
  text?: string;            // текст бита крупно (тот же, что в сценарии; « / » — перенос)
  textBottom?: number;      // y нижнего края текста, px (иначе — над чехлом с заходом за него на четверть букв)
  textFront?: boolean;      // текст перед чехлом (финал: под логотипом)
  animateIn?: boolean;      // слова влетают по очереди (у хука — целиком с кадра 0)
  hookIn?: boolean;         // хук: первая строка видна с кадра 0, остальные врезаются за ~0.3 с (движение в первые 2 с)
  textAt?: number;          // кадр сцены, с которого входит текст (финал: после посадки чехла)
  caseRise?: number;        // чехол поднимается на столько px за первые 0.6 с сцены (хук: движение с кадра 0)
  caseSink?: number;        // луп: чехол опускается на столько px за последние 0.6 с (конец = кадр 0 хука)
  firstLineOnly?: boolean;  // луп: та же раскладка текста, видна только первая строка (как кадр 0 хука)
  impactAt?: number;        // кадр сцены, на котором чехол садится: короткий затухающий удар камеры
  camPush?: number;         // наезд камеры сцены за показ (0.07 = 1 → 1.07; декорация и чехол, текст стоит)
  camPan?: number;          // боковой проезд камеры, px: от −camPan до +camPan за показ (знак — направление)
  src?: string;             // public/: webm чехла без фона
  bg?: string;              // public/: плита студийной декорации (Blender, JPG; подиум, стена, арка, свет) вместо поля
  bgScale?: number;         // плита шире кадра во столько раз (двигается и масштабируется вместе с чехлом)
  startFrom?: number;       // кадр клипа на склейке (начало бита)
  clipFrames?: number;      // длина клипа, кадров: дальше держим последний кадр
  points?: Record<string, Record<string, [number, number, boolean]>>;   // кадр клипа (с 1) → деталь → [x, y, видно]
  callouts?: CalloutSpec[];
  caseScale?: number;       // масштаб слоя чехла
  caseY?: number;           // сдвиг слоя чехла вниз, px
  logo?: string;            // public/: PNG логотипа владельца (нет — векторный Wordmark)
  logoAt?: number;          // кадр появления логотипа от начала сцены
  logoAspect?: number;      // высота / ширина PNG логотипа
  logoTop?: number;
  site?: string;
  pre?: number;             // кадров свайпа до склейки (сцена въезжает поверх прошлого плана)
  post?: number;            // кадров свайпа после склейки (сцена уезжает, открывая следующий план)
};

/** Вспышка света на склейке (вход и выход тёмной 3D-вставки). */
export type FlashSpec = {at: number; up?: number; down?: number; peak?: number; color?: string};

/** 3D-переход чехла без фона на склейке двух планов. Без full — пролёт (владелец 19.12: «нет 3D переходов, хотя они были бы уместны»): чехол Blender без фона крупно
 *  проносится по диагонали через кадр и на склейке закрывает её — позу настоящего чехла повторять не нужно. */
export type SweepSpec = {
  at: number;               // кадр склейки (чехол в центре кадра)
  dur: number;              // кадров пролёта (склейка — посередине)
  src: string;              // public/: webm чехла без фона
  startFrom?: number;       // кадр клипа в начале пролёта
  dir?: 1 | -1;             // 1 — справа налево, −1 — слева направо
  scale?: number;           // масштаб клипа на склейке (1 — чехол как в обычном плане, целиком)
  cx?: number;              // центр чехла в кадре клипа, доли
  cy?: number;
  x0?: number;              // px: центр чехла в начале пролёта (за краем кадра), в конце — −x0
  y0?: number;              // px: центр чехла от центра кадра по вертикали
  crop?: [number, number];  // доли высоты клипа: видимая полоса (чехол без тени под ним)
  color?: string;           // цвет чехла в клипе: чёрный — без рыжего тона от тёплого света
  // 3D-переходы tr_* (render3d/transitions.py, planner/tr3d.py): движение — в самом клипе, он идёт на весь кадр как есть
  full?: boolean;
  pre?: number;             // full: кадров клипа до склейки
  kind?: string;
  hide?: [number, number];  // кадры клипа, в которые чехлы закрывают середину кадра (для проверок монтажа)
};

export type VideoProps = {
  template: string;
  style: 'premium' | 'native';
  fps: number;
  durationInFrames: number;
  clips: ClipSpec[];
  screens: TextScreen[];
  textColor: TextColor;
  endFrame?: EndFrameSpec | null;
  threeD?: Layer3D[];
  textAnim?: 'words' | 'fade' | 'reveal';   // fade — текст проявляется целиком (спокойный монтаж)
  textMode?: 'script';      // ролик по сценарию агентов: текст рисует ScriptText (раскладки L1–L5)
  stages?: StageSpec[];     // reference-приёмы: сцены поверх реальных планов (их текст рисует сама сцена)
  flashes?: FlashSpec[];
  sweeps?: SweepSpec[];
};
