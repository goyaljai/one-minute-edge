# Bit 3D character

`bit_mascot.py` is the source for Bit's fixed camera, materials, lighting and independent head, face, arm and body rigs. `bit.blend` is the saved Blender source. `build.mjs` exports transparent 480 × 480 WebP frame sequences for idle, talk, greet, point right, point up and celebrate. Left variants mirror the corresponding right-side action. Talk alternates two restrained open-hand gestures, and all one-shot actions return to the same neutral pose.

From the repository root, run `node visual/blender/build.mjs --force` after changing the model or motion. The output manifest records the source and compiled frame hashes. `node visual/blender/build.mjs --manifest-only` checks that every expected frame exists and refreshes those hashes without rerendering. Keep the prior approved files when revising the character for a release.

`BlenderBit.jsx` selects a frame from Remotion's timeline. One-shot gestures return to the looping talk or idle action, so a long scene cannot freeze the character. The existing measured speech cues choose the mouth viseme; missing cues leave a closed mouth. There are no wall-clock animations or runtime 3D dependencies in the rendered film. The Blender export runs offline and the Remotion/FFmpeg worker still renders one video at a time on the VPS.

The Studio policy chooses the mascot for newly created plans. Existing plans retain their recorded mascot so a new Bit version can be reviewed against the same scene and soundtrack before rollout.

## Industrial quadrotor prop

`quad_mechanism.py` is the editable, text-free Blender source for the drone mechanism used by V2 flight scenes. The matching side and top renders are transparent, 768 × 768 WebP assets. Their rotor hubs align with the Remotion blade animation; motion and highlights remain frame-driven in `visual/graphics.jsx`. `quad_mechanism.blend` preserves the geometry and materials for art direction.

Run `node visual/blender/build-quad.mjs --manifest-only` to verify the checked-in asset dimensions, alpha channel, and hashes. Run `node visual/blender/build-quad.mjs --force` after editing the model to regenerate both views and their manifest. The current VPS Blender build has no OpenImageDenoise support; the approved assets use 48-sample Cycles rendering and were reviewed in motion at phone size.
