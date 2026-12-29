# Studio v2: Blender sets, objects, and teaching surfaces

This extends the existing v2 renderer. Remotion remains the film timeline.
Blender exports reusable transparent objects and layered environment plates.
The renderer places approved SVG diagrams and Nunito text on top at measured
speech cues. One worker continues to render one episode at a time.

## What changes

1. **Art direction and asset identity.** Define a small material kit: warm
   ivory display surface, forest and navy structure, restrained copper accent,
   soft contact shadows, one camera height per set. Record each Blender source,
   exported layer, dimensions, version, hash and approved use in the existing
   asset registry. Text and logos stay out of artwork.
2. **Three reusable sets.** Build an engineering workbench for physical
   mechanisms, a document and phone workspace for software examples, and a
   neutral presentation set for openings and conclusions. Each has a clean
   centre, a foreground grounding layer and controlled lighting. Select a set
   from the storyboard's concept and composition, never a literal topic-name
   match. Keep one set through a continuous demonstration.
3. **Teaching surfaces and props.** Export a shallow display frame, grounded
   desk/podium, phone body, paper sheet, and mechanism platform. Diagram and
   UI content stays sharp and editable in Remotion. The surface has a defined
   content rectangle so captions, Bit and display content do not collide.
4. **Physical motion library.** Build short deterministic sequences only where
   depth helps explain the mechanism: drone tilt/recovery, phone rotation,
   document transfer. Bit's gaze and point timing use the same measured cues.
   Static 3D props remain static if motion adds no teaching value.
5. **Studio integration.** Add `setId`, `surfaceId` and `propId` to the typed
   visual plan and a versioned asset manifest. For every new v2 run the visual
   director chooses the set and placement before preview render. A saved plan
   names exact asset versions. Historical plans continue to render as recorded.

## First vertical slice

Create one Blender workbench set and one shallow display surface. Export a
portrait background, foreground occlusion, contact-shadow layer and a mask for
the display opening. Compose them with one existing drone shot, one RAG shot
and one on-device AI shot. The three shots use their current spoken clock and
existing diagrams; this isolates visual quality from narration changes.
Render 360 px previews first, then full resolution if readable. Only after
that slice passes should the document workspace and presentation set ship.

## Acceptance and rollout

- A muted viewer can identify the subject, action and result without reading
  the subtitle box. An object or label does not appear before its spoken cue.
- A 360 px phone preview keeps critical numbers, controls and labels readable.
  Bit, captions and the teaching surface have separate zones.
- Three sets share perspective, material palette and light direction, while
  the subject and foreground props vary. No repeated generic wall of cards.
- Contact sheets cover opening, pre-action, result, reading hold and closing.
  Full MP4 review checks motion, speech sync, title promise and QR legibility.
- The independent reviewer can reject an asset or a cut. A rejected revision
  stays a draft; the last approved cut stays playable.
- Blender generation runs offline once per asset revision. The 2-vCPU VPS
  keeps one active render job. Reuse cached layers across episodes.

## Self-review of the plan

The first transparent Blender prototype rendered as a generic empty monitor.
The follow-up source-sheet prototype rendered correctly after correcting its
camera scale and page orientation, but still reads as a plain clipboard. Both
are rejected for production: they add a border or blank sheet without making
the teaching object, setting or action more specific. Neither is in the asset
registry or live video. The next artwork revision therefore used a subject-aware
physical prop and a stronger foreground/background relationship: an industrial
quadrotor with visible arm structure, motors, copper leads, standoffs and sensor.
Its side and top views passed an independent motion review at phone size. The
approved source, `.blend`, two transparent WebP views and hash manifest are now
versioned. Remotion still controls the physical motion and spoken cues.
The risk is that 3D framing consumes screen space and makes diagrams smaller.
The first slice must preserve a larger content rectangle than the current v2
diagram area; otherwise the set is only decoration and should be revised.
Another risk is visual repetition. Shared materials and perspective should
provide identity, while set type, prop and shot distance follow the story.
Blender stills cannot prove full episode quality; the three complete pilot
videos and independent review remain the release gate. The on-device pilot
exposed a mismatch between its broad opening question and narrow example
payoff; the narration repair now targets the final teaching line first.
