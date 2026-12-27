import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {AnimatedSubtitle} from './AnimatedSubtitle';
import {geometry, subtitleSettings} from './settings.mjs';

function Root() {
  return <Composition id="AnimatedSubtitle" component={AnimatedSubtitle}
    width={1080} height={1920} fps={30} durationInFrames={60}
    defaultProps={{cues: [], settings: {}, width: 1080, height: 1920, fps: 30, frames: 60}}
    calculateMetadata={({props}) => {
      const {width, height, fps, frames, band, settings} = props;
      return {
        width, fps, durationInFrames: frames,
        height: band ? geometry(width, height, {...subtitleSettings, ...settings}).bandHeight : height,
        props: {...props, canvasHeight: band ? height : undefined},
      };
    }} />;
}
registerRoot(Root);
