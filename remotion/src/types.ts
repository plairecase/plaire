export type TextColor = 'ink' | 'white';

export type TransitionType = 'cut' | 'zoom' | 'push' | 'whip' | 'punch' | 'impact';

export type Transition = {
  type: TransitionType;
  frames: number;           // длительность перехода (для zoom/push/whip = перекрытие планов)
};

export type ClipSpec = {
  src: string;              // путь в public/, например clips/c0.mp4
  from: number;             // кадр начала на таймлайне
  durationInFrames: number; // включая перекрытие для перехода
  pushIn?: [number, number];// масштаб в начале и в конце плана (премиум)
  transitionIn?: Transition;
  transitionOut?: Transition;
  offsetY?: number;         // сдвиг кадра вниз, px (финал promote: чехол не под текстом)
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
};

export type EndFrameSpec = {
  from: number;
  durationInFrames: number;
  color: TextColor;
  eyebrow: string;
  price: string;
  site: string;
  shipping: string;
  tagTop?: number;          // y ценника: ниже чехла, выше 1248
};

export type Layer3D = {
  // fly — переход-пролёт; hero — финал promote на бумаге;
  // two_colours / profile — 3D-планы внутри ролика (s_two_colours, s_profile)
  type: 'fly' | 'hero' | 'two_colours' | 'profile';
  model: string;             // путь в public/, например models/cognac.glb
  model2?: string;           // второй чехол (two_colours)
  tune?: {roughness?: number | null; tint?: number; normalScale?: number | null};
  tune2?: {roughness?: number | null; tint?: number; normalScale?: number | null};
  bg?: string;               // фон мира (из соседнего реального плана)
  bgImage?: string;          // размытый кадр соседнего реального плана (public/), поверх bg
  size?: number;             // масштаб модели: чехол того же размера, что в соседнем кадре
  light?: {x: number; y: number; warm: boolean};
  grain?: number;            // зерно под исходники, 0…0.2
  fade?: number;             // кадров кросс-фейда на входе и выходе
  ink?: string;              // цвет выноски
  from: number;
  durationInFrames: number;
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
};
