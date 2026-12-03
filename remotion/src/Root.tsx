import React from 'react';
import {CalculateMetadataFunction, Composition} from 'remotion';
import {Video} from './compositions/Video';
import {Studio, StudioProps} from './compositions/Studio';
import {Cover, CoverProps} from './compositions/Cover';
import {Case3D, MaterialTune, View} from './components/Case3D';
import {loadFonts} from './fonts';
import type {VideoProps} from './types';

loadFonts();

const meta: CalculateMetadataFunction<VideoProps> = ({props}) => ({
  durationInFrames: props.durationInFrames,
  fps: props.fps,
});

const demo: VideoProps = {
  template: 'p_one_line',
  style: 'premium',
  fps: 30,
  durationInFrames: 90,
  clips: [],
  screens: [{from: 0, durationInFrames: 60, text: 'Introducing Plaire.', eyebrow: 'PLAIRE', animateIn: false}],
  textColor: 'white',
  endFrame: null,
};

type ModelStillProps = {model: string; view: View; tune?: MaterialTune; angle?: number};
const ModelStill: React.FC<ModelStillProps> = ({model, view, tune, angle}) => (
  <Case3D src={model} scene="view" total={1} view={view} tune={tune} angle={angle} />
);

// Шаблоны фазы 1. Новый шаблон = новая Composition + функция в planner/templates.py.
export const Root: React.FC = () => (
  <>
    <Composition id="p-one-line" component={Video} width={1080} height={1920} fps={30} durationInFrames={90}
      defaultProps={demo} calculateMetadata={meta} />
    <Composition id="n-statement" component={Video} width={1080} height={1920} fps={30} durationInFrames={90}
      defaultProps={{...demo, template: 'n_statement', style: 'native'}} calculateMetadata={meta} />
    <Composition id="model-still" component={ModelStill} width={1080} height={1920} fps={30} durationInFrames={30}
      defaultProps={{model: 'models/black.glb', view: 'three_quarter' as View}} />
    <Composition id="cover" component={Cover} width={1080} height={1920} fps={30} durationInFrames={1}
      defaultProps={{template: 'statement', eyebrow: 'CONDOM CASE · ECO-LEATHER',
        headline: [[{t: 'Not in your '}], [{t: 'wallet', accent: true}, {t: ' anymore.'}]],
        cutout: 'covers/demo.png', cutoutAspect: 0.95, callout: {num: '01', label: 'Holds 2'}} as CoverProps} />
    <Composition id="studio-film" component={Studio} width={1080} height={1920} fps={30} durationInFrames={360}
      defaultProps={{fps: 30, durationInFrames: 360, color: 'black', model: 'models/black.glb', model2: 'models/cognac.glb',
        segs: [{kind: 'cgi', shot: 0, from: 0, dur: 75}, {kind: 'cgi', shot: 1, from: 75, dur: 45},
          {kind: 'cgi', shot: 2, from: 120, dur: 45}, {kind: 'cgi', shot: 3, from: 165, dur: 45},
          {kind: 'cgi', shot: 4, from: 210, dur: 60}, {kind: 'cgi', shot: 5, from: 270, dur: 90}], tagline: 'The condom case, redesigned.'} as StudioProps}
      calculateMetadata={({props}) => ({durationInFrames: props.durationInFrames, fps: props.fps})} />
  </>
);
