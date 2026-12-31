# Short code and a visible result

`CodeResult` is an optional scene presentation, not an interpreter. It accepts data from the existing director and the same source ledger used by the script. It does not execute code, generate React, or install language toolchains.

The director supplies nullable `code` on each instruction. A valid panel uses `language: "pseudocode"`, `illustrative: true`, 2–3 lines (at most 32 characters each), a short result label, 1–2 result lines, an exact script cue and source claim IDs. Use `...` for irrelevant context. Result values must be supported illustrative examples, never invented measurements. Kotlin is deliberately unsupported until there is separate verification evidence.

`code_panel.prepare_code` validates claims, bounds, control characters, the cue and at least 36 frames of reading time after its phrase. Unsupported or invalid panels leave the normal scene intact. Required-code jobs explicitly request a replacement through the existing bounded director retry. The renderer never shrinks code to make it fit. Browser overflow measurements remain mandatory. Panel typography is fixed at 40 design pixels (1080-pixel portrait output), using bundled Nunito; inputs are React text nodes.

`codeClock` uses the existing editorial caption-group clock, not measured speech timestamps. Lines enter before the result; the result appears at the nominated phrase. The panel is held in a locked, readable view with a build transition, without camera zooms or verdict stamps. Headline, captions and presenter stay on their existing independent layers. Missing code fields in saved scenes retain their original rendering.

The optional `[code-result-required]` direction preference requires at least one valid middle-beat panel. Visual repairs preserve that requirement and send corrected previews back to the independent reviewer. Other scenes retain the illustration and diagram library.

For a count of equally sized elements, the director may supply an item symbol, integer count, bit width and display unit. The compiler generates the exact byte conversion and result from those inputs. The public panel uses the same claim and cue checks as every other panel. For supplied arithmetic the verifier checks explicit numeric assignments, divisors, SI or binary units and the result before rendering. Unrelated examples can use ordinary pseudocode or no code.
