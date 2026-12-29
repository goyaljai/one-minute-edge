import React, {useEffect, useMemo, useState} from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame, useDelayRender, useVideoConfig} from 'remotion';
import '@fontsource/nunito/800.css';
import {subtitleSettings, geometry} from './settings.mjs';
import {layoutCues} from './layout.mjs';
import {currentWord, pageAtFrame} from './timing.mjs';

function useFont(settings, cues) {
  const {delayRender, continueRender, cancelRender} = useDelayRender();
  const [handle] = useState(() => delayRender('Loading the caption font'));
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const text = cues.map(cue => cue.text ?? cue.words.map(w => w.text).join(' ')).join(' ');
    const font = `${settings.fontWeight} 68px ${settings.fontFamily}`;
    document.fonts.load(font, text || 'Nunito').then(faces => {
      if (settings.fontFamily.startsWith('Nunito') && !faces.length) {
        throw new Error('Nunito is unavailable');
      }
      setReady(true);
      continueRender(handle);
    }).catch(cancelRender);
  }, [handle, cues, settings, continueRender, cancelRender]);
  return ready;
}

export function AnimatedSubtitle({cues, settings: overrides, canvasHeight}) {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const settings = useMemo(() => ({...subtitleSettings, ...overrides}), [overrides]);
  const ready = useFont(settings, cues);
  const fullHeight = canvasHeight ?? height;
  const {center, top, scale} = geometry(width, fullHeight, settings);
  const pages = useMemo(() => {
    if (!ready) return [];
    const context = document.createElement('canvas').getContext('2d');
    return layoutCues(cues, width, fullHeight, settings, context);
  }, [ready, cues, width, fullHeight, settings]);
  const seconds = frame / fps;
  const page = pageAtFrame(pages, frame, fps);
  if (!page) return null;
  const words = page.rows.flat();
  const active = settings.highlightWords===false ? -1 : currentWord(words, seconds);
  const {gap, padding, rowHeight, size} = page;
  const radius = settings.borderRadius * scale;
  const duration = Math.max(0, settings.highlightDuration);
  const progress = active < 0 || !duration ? 1 : interpolate(
    seconds - words[active].start, [0, duration], [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );
  const ease = 1 - (1 - progress) ** 3;
  const editorial = settings.editorial;
  const keyWord = word => editorial && settings.emphasis?.some(t => t >= word.start && t < word.end);
  const emphasized = active >= 0 && keyWord(words[active]);
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
      <div style={{
        position: 'absolute', top: center - (canvasHeight ? top : 0), transform: 'translateY(-50%)',
        left: settings.horizontalCenter ? settings.horizontalCenter * width : undefined,
        translate: settings.horizontalCenter ? '-50% 0' : undefined,
        padding, borderRadius: radius, background: settings.backgroundColor, color: settings.textColor,
        border: editorial ? '1px solid #ffffff2e' : undefined,
        opacity: editorial ? interpolate(seconds-page.start,[0,.1],[.9,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'}) : 1,
        fontFamily: settings.fontFamily, fontSize: size, fontWeight: settings.fontWeight,
        boxShadow: `0 ${4 * scale}px ${12 * scale}px rgba(7, 31, 27, 0.15)`,
      }}>
        {page.rows.map((row, index) => (
          <div key={index} style={{display: 'flex', justifyContent: 'center', gap, height: rowHeight}}>
            {row.map((word, i) => {
              const selected = word === words[active] &&
                (settings.emphasisOnly!==true || keyWord(word));
              const accent = selected && emphasized;
              const pop = accent && settings.emphasisOnly!==true ? 1 + .065 * Math.sin(Math.PI * progress) : 1;
              const slide = i && selected ? -Math.min(size * 0.12, gap + 2) * (1 - ease) : 0;
              return (
                <span key={i} style={{position: 'relative', width: word.width, display: 'grid', placeItems: 'center'}}>
                  {selected && <span style={{
                    position: 'absolute', inset: `${size * 0.04}px 0`, background: accent ? '#ffb45f' : settings.highlightColor,
                    borderRadius: radius * 0.62, opacity: 0.84 + ease * 0.16,
                    transform: `translateX(${slide}px) scale(${0.96 + ease * 0.04})`,
                  }} />}
                  <span style={{position: 'absolute', whiteSpace: 'pre', lineHeight: 1.2,
                    color: editorial && selected ? '#11202d' : undefined,
                    transform: `scale(${word.textScale * pop})`}}>{word.text}</span>
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
}
