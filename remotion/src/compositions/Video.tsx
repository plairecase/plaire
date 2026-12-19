import React from 'react';
import {AbsoluteFill, Sequence} from 'remotion';
import {Case3D, FlyBackdrop} from '../components/Case3D';
import {ClipLayer, MatteLayer} from '../components/ClipLayer';
import {EndFrame} from '../components/EndFrame';
import {Hook} from '../components/Hook';
import {NativeText} from '../components/NativeText';
import {ScriptText} from '../components/ScriptText';
import {StageLayer} from '../components/Stage';
import {SweepLayer} from '../components/Sweep';
import type {VideoProps} from '../types';

/** Общий рендер для шаблонов p_* и n_*: план монтажа приходит готовым из planner/. */
export const Video: React.FC<VideoProps> = (p) => (
  <AbsoluteFill style={{backgroundColor: '#000'}}>
    <ClipLayer clips={p.clips} />
    {(p.threeD ?? []).map((l, i) => l.type !== 'fly' ? null : (
      <Sequence key={`flyb${i}`} from={l.from} durationInFrames={l.durationInFrames} layout="none">
        <FlyBackdrop total={l.durationInFrames} />
      </Sequence>
    ))}
    {(p.threeD ?? []).map((l, i) => l.type === 'fly' ? null : (
      <Sequence key={`3d${i}`} from={l.from} durationInFrames={l.durationInFrames} layout="none">
        <Case3D src={l.model} scene={l.type} total={l.durationInFrames} src2={l.model2} tune={l.tune}
          tune2={l.tune2} bg={l.bg} bgImage={l.bgImage} light={l.light} grain={l.grain} fade={l.fade} ink={l.ink}
          size={l.size} bgImage2={l.bgImage2} bgSharp={l.bgSharp} poseA={l.poseA} poseB={l.poseB}
          labels={l.labels} set={l.set} />
      </Sequence>
    ))}
    {p.textMode === 'script' ? <ScriptText screens={p.screens} /> : p.style === 'premium' ? <Hook screens={p.screens} color={p.textColor} anim={p.textAnim}
      flies={(p.threeD ?? []).filter((l) => l.type === 'fly').map((l) => ({from: l.from, dur: l.durationInFrames}))} /> : <NativeText screens={p.screens} />}
    {p.clips.some((c) => c.matte) ? <MatteLayer clips={p.clips} /> : null}
    {p.stages?.length || p.flashes?.length ? <StageLayer stages={p.stages ?? []} flashes={p.flashes ?? []} /> : null}
    {p.sweeps?.length ? <SweepLayer sweeps={p.sweeps} /> : null}
    {(p.threeD ?? []).map((l, i) => l.type !== 'fly' ? null : (
      <Sequence key={`fly${i}`} from={l.from} durationInFrames={l.durationInFrames} layout="none">
        <Case3D src={l.model} scene={l.type} total={l.durationInFrames} tune={l.tune} />
      </Sequence>
    ))}
    {p.endFrame ? (
      <Sequence from={p.endFrame.from} durationInFrames={p.endFrame.durationInFrames} layout="none">
        <EndFrame spec={p.endFrame} />
      </Sequence>
    ) : null}
  </AbsoluteFill>
);
