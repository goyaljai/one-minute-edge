import React from 'react';
import {Composition,registerRoot} from 'remotion';
import {Film} from './Film';

const Root=()=><Composition id="StudioV2" width={1080} height={1920} fps={30}
  durationInFrames={30} component={Film}
  defaultProps={{version:1,frames:30,fps:30,scenes:[],appName:'',draft:true}}
  calculateMetadata={({props})=>({durationInFrames:props.frames})}/>;
registerRoot(Root);
