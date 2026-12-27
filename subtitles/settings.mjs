export const subtitleSettings = {
  fontFamily: 'Nunito, Arial, sans-serif',
  fontSize: 68, // Design pixels at a 1080px short edge.
  fontWeight: 800,
  textColor: '#173D35',
  backgroundColor: '#FFFDF7',
  highlightColor: '#F5A77E',
  borderRadius: 30,
  verticalPosition: 0.80, // Fraction of the frame height, measured to the card center.
  highlightDuration: 0.09, // Seconds.
  maxWordsPerLine: 5,
  fallbackTiming: 'weighted',
};

export function geometry(width, height, settings) {
  const scale = Math.min(width, height) / 1080;
  const landscape = width > height;
  const margin = Math.round(width * (settings.safeMargin ?? (landscape ? 0.12 : 0.065)));
  const safeBottom = height * (width < height ? 0.88 : 0.93);
  const maxHeight = Math.min(height * 0.26, 260 * scale);
  const center = Math.min(safeBottom - maxHeight / 2,
    Math.max(height * 0.06 + maxHeight / 2, height * settings.verticalPosition));
  const top = Math.floor(center - maxHeight / 2 - 18 * scale);
  return {
    scale, maxHeight, center, top, margin,
    bandHeight: Math.ceil(maxHeight + 36 * scale),
    fontSize: settings.fontSize * scale * (landscape ? 0.94 : 1),
  };
}
