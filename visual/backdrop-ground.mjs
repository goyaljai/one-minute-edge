// Portrait background artwork is authored at 1080 × 1920. These are the
// ground contact lines for the fixed-camera 3D Bit, matched to each artwork.
export const bitGround=Object.freeze({
  airfield:1630,analysis:1530,archive:1550,hangar:1550,
  interview:1570,lab:1540,observatory:1660,operations:1530,
  reading:1570,stage:1690,studio:1650,terrace:1650,
  workbench:1550,workspace:1575,
});

// Authored presenter footprints are measured against the foreground props in
// each portrait plate. Keep Bit on an unobstructed part of the same surface.
// Other backdrops use the normal scene-directed placement.
export const bitLanding=Object.freeze({
  operations:Object.freeze({left:620,center:620,right:620}),
});
