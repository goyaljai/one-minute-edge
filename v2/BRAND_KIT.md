# Brand kit

The owner brand page includes a private ZIP download of the current Studio default logo and matching exports. It is a logo/graphics pack; genuine app screenshots, listing copy and release metadata still need owner review.

## Identity

The original production mark is a stepped J with a forward corner. It uses two editable SVG paths rather than a traced or embedded bitmap. Primary wordmark: **LevelUp with Jai**. Tagline: **Level up your career with Jai**. Forest `#173D35`, orange `#E66B35`, ivory `#FFFDF7`; Nunito 900/1000 with its SIL Open Font License.

`branding_assets/identity-v2/` contains the high-resolution masters, true SVG sources, light/inverse marks, horizontal light/dark logos, Google Play icon/feature graphic, social exports and Android launcher resources. The transparent light wordmark belongs on a light surface. The dark logo already has a forest background; the separate ivory mark is transparent for dark surfaces.

Image generation was used for early ribbon/J exploration. Its soft glow was unsuitable for small icons and was rejected. Production geometry and typesetting are authored SVG and reproducible local exports. `source/design-notes.md` distinguishes exploration from production sources.

Run `node branding_assets/build_identity.mjs` with the existing project dependencies to reproduce all design files. It uses bundled Nunito files and the existing isolated Chromium to typeset the PNGs; no paid API or extra dependency is used at runtime. Generation is an explicit design task, never a request-time action.

## Owner routes

- `GET /v2/owner/brand`: preview, upload, select refreshed identity and download.
- `GET /v2/owner/brand/logo.png`: currently selected logo.
- `GET /v2/owner/brand/designed.png`: reviewed bundled identity preview.
- `GET /v2/owner/brand/kit.zip`: ZIP of the current default.
- `POST /v2/owner/brand`: existing upload/reset/remove actions; `operation=designed` selects the bundled identity. Normal CSRF and optimistic version checks apply.

The same routes support the isolated `/v2` test prefix. Private review sessions cannot access brand routes. The kit uses a canonical private cache, fixed safe asset entries and per-file hashes. Existing cached ZIPs are revalidated before reuse; a damaged cache is rebuilt. No job directories, private configuration, URLs, access keys or account material are included.

A custom uploaded logo receives clearly labelled prepared raster sizes rather than falsely claiming new vector sources. Replacing a default creates a new kit version. Existing videos and jobs keep their pinned logos, unchanged.

## Adoption and deployment

Do not automatically replace a production logo on app startup. After visual review and merge, stage the owner snapshot with `deploy/owner.py`, then explicitly adopt the default under `logo.lock` using `branding.save_logo(config.data, brand_kit.preset_logo())`. Do not use the bulk pin helper: this task intentionally leaves all existing jobs unchanged. Deploy source includes `brand_kit.py` and the curated asset directory; owner staging copies them.

## Export checks

The Play listing icon is 512×512 RGBA, below 1 MB, full square without an external mask/shadow. The feature graphic is 1024×500 RGB without alpha. Launcher resources are separate. Social profile exports use a central mark with circular-crop margin; social dimensions are practical export choices, not promises about every platform's current rules.

Requirements checked against [Google Play preview assets](https://support.google.com/googleplay/android-developer/answer/9866151?hl=en) and [Google Play icon specifications](https://developer.android.com/distribute/google-play/resources/icon-design-specifications) on 31 December 2026.

Tests cover prefix/auth boundaries, explicit selection, old-job immutability, original vector sources, file hashes and dimensions, no runtime leakage, uploaded-logo cache invalidation, corrupted-cache recovery and symlink rejection. Local browser checks at 390 and 1366 pixels click and save the actual ZIP, verify authentication and check horizontal overflow.
