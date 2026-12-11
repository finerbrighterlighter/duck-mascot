<p align="center">
  <img src="out/svg/duck.svg" width="160" alt="The master duck: a yellow low-poly isometric duck">
</p>

<h1 align="center">duck-mascot</h1>

<p align="center">A yellow low-poly isometric duck, kept as a 3D box model, with a generator for 184 variants.</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <a href="LICENSE"><img src="https://img.shields.io/badge/code-MIT-00205b" alt="Code licence: MIT"></a>
  <a href="LICENSE-ART"><img src="https://img.shields.io/badge/art-CC%20BY%204.0-00205b" alt="Artwork licence: CC BY 4.0"></a>
  <img src="https://img.shields.io/badge/output-SVG%20%C2%B7%20PNG%20%C2%B7%203D-FFB13B?logo=svg&logoColor=black" alt="Output: SVG, PNG, 3D">
  <a href="https://duck.htunteza.com"><img src="https://img.shields.io/badge/live-duck%20builder-ffdc00" alt="Live: duck builder"></a>
  <a href="https://github.com/finerbrighterlighter/duck-mascot/commits"><img src="https://img.shields.io/github/last-commit/finerbrighterlighter/duck-mascot" alt="Last commit"></a>
  <img src="https://img.shields.io/github/repo-size/finerbrighterlighter/duck-mascot" alt="Repository size">
</p>

A yellow low-poly isometric duck, kept as a 3D box model. A small generator turns the model into the master duck and 184 variants: SVG, PNG, ICO, a favicon set, scroll-animation SVGs, 3D models (OBJ, STL, print STL, GLB), front/side/top views and a contact sheet.

**Build your own duck:** [duck.htunteza.com](https://duck.htunteza.com) is a web page that puts a duck together from the kit's parts: colour, face, hat, outfit, things to hold and more. It runs in your browser and downloads SVG or PNG. See [Duck builder](#duck-builder).

![Every duck in the kit](out/contact-sheet.png)

## Quick start

```bash
conda create -n duck_mascot -c conda-forge python=3.12 pytest pillow   # once
conda activate duck_mascot
python -m duckgen build      # writes out/
pytest -q                    # runs the tests
```

The generator uses only the Python standard library. Raster output (PNG, ICO, the tests) also needs `rsvg-convert` from librsvg. The built files are in `out/`, so you can use them without a build.

## How it works

```mermaid
flowchart LR
  M["model/duck.json<br/>boxes, flats, anchors"] --> G["duckgen"]
  P["model/palettes.json"] --> G
  L["model/parts_lib.json<br/>swaps, props"] --> G
  V["model/variants.json"] --> G
  G --> S["out/svg"]
  G --> R["out/png, out/ico, out/favicon"]
  G --> A["out/anim"]
  G --> C["out/index.html"]
```

1. The duck is a set of named parts. Each part holds boxes on a true 30° isometric grid, or flat shapes on a box face.
2. A variant applies operations to the model: palette, recolour, swap a part, add a prop, scale, mirror, explode, hide, split.
3. The renderer projects the boxes and splits each visible face along one diagonal into two triangles with two tones. This gives the low-poly look.
4. A depth sort by projected overlap draws the boxes back to front. Same-colour 0.75 px strokes close the seams between triangles.

The master `duck.svg` is about 4 KB (budget 4.5 KB), 512 × 512, with a `viewBox` and a transparent background. It matches the reference PNG in `reference/`: silhouette IoU 0.98, colour match 97 %.

## Outputs

| Path | Content |
|---|---|
| `out/svg/<variant>.svg` | One SVG per variant, 512 × 512 |
| `out/svg/blueprint/<variant>.svg`, `out/svg/blueprint-yellow/<variant>.svg` | Blueprint line drawing of every filled variant: navy `#00205b` or site yellow `#ffdc00` lines |
| `out/manifest.json` | Every variant with its group, role, tags, file paths and `hash` (see [Change detection](#change-detection)) |
| `out/png/<variant>-<size>.png` | 16, 32, 180 and 512 px |
| `out/ico/<variant>.ico` | One ICO per variant: 16, 32, 48 and 256 px |
| `out/favicon/` | `favicon.ico`, `favicon-16x16.png`, `favicon-32x32.png`, `apple-touch-icon.png`, `android-chrome-192x192.png`, `android-chrome-512x512.png`, all from the master |
| `out/anim/<variant>-scroll.svg` + `.json` | Scroll-animation SVG per animatable variant (see below) |
| `out/3d/<variant>.obj` + `.mtl`, `.stl`, `.glb`, `-print.stl` | 3D model per filled, unexploded variant: coloured OBJ and GLB, solid STL, one-piece print STL (see "3D and views") |
| `out/views/<variant>-{front,side,top}.svg` | Orthographic views per filled, unexploded variant, at one shared scale |
| `out/index.html` | Contact sheet: every variant on white, grey, navy and black |
| `out/contact-sheet.png` | Every variant in one grid, 96 px each (the picture at the top of this README). The build makes it |
| `out/stamp.json` | Stamp in format `stamp/1` (see `tools/STAMP.md`): one item per duck and one, `quack-files`, for `out/quack/` |

## Variants and use cases

| Group | Variant | Use case |
|---|---|---|
| Master | `duck` | The mark: favicons, site header, avatar |
| Colour | `station` | The duck in a yellow `#FFDC00` and navy brand palette |
| | `navy` | On yellow backgrounds, where a yellow duck disappears |
| | `red` | Errors and outages |
| | `ink` | Greyscale: print, e-ink screens, disabled states |
| | `night` | Dark backgrounds |
| | `pastel` | Soft, personal pages |
| | `white` | A white farm duck |
| | `mallard` | A mallard: green head, white neck ring, grey-brown body |
| | `gold` | Awards, trophies |
| | `mint`, `invert` | Playful colour swaps |
| | `between`, `between-navy` | Two voices: the left half in colour, the right half greyscale or navy (`split`) |
| | `tv-bars` | Test card: the seven 75% TV colour bars (`split` bands) |
| | `green`, `purple`, `pink`, `brown` | More colours for yellow backgrounds; the holiday ducks use them |
| Deconstruction | `exploded` | "How it is made": colophon, credits |
| | `blueprint`, `-white`, `-yellow`, `-red`, `-ink` | Line drawings: docs, plans, under-construction pages. Pick a line colour that contrasts with the background |
| | `name-tile`, `name-tile-navy` | Faint line duck on a yellow or navy square, as in the duck-station hero (navy or yellow lines at 40 %): avatars, previews |
| | `parts-sheet` | Labelled parts, for documentation |
| Expressions | `blink` | Idle frame |
| | `quack` | 404 pages, easter eggs |
| | `sleep` | Offline, maintenance, empty states |
| | `wink`, `happy`, `love` | Thanks, success, favourites |
| | `surprised`, `thinking` | New things, loading, questions |
| | `dizzy`, `sad`, `angry` | Errors, failed actions, warnings |
| Props | `headphones` | Music, "now playing" |
| | `book` | Reading |
| | `suitcase` | Travel, "next stop" |
| | `grad-cap` | Papers, academic work |
| | `party-hat` | Celebrations, launches |
| | `sunglasses`, `coffee`, `laptop` | Holidays, breaks, work |
| | `beanie`, `scarf`, `winter`, `crown` | Cold weather, winners |
| | `home` | A small house beside the duck |
| | `next-stop` | Suitcase and a flip board that reads NXT: travel, the next stop |
| | `gate` | A flip board that reads A01: a plain departure board |
| | `cancelled` | Sad eyes, flip board with red flaps that read CNL: 404 pages |
| | `delayed` | Dizzy eyes, coffee, flip board with orange flaps that read DLY: slow loads |
| | `maintenance` | White hard hat, traffic cone, flip board with amber flaps that read MNT: planned downtime |
| | `boarding` | Happy eyes and a boarding pass: loading, new things |
| | `moving` | Tired eyes and a stack of taped cartons: moving house |
| | `vinyl` | Happy eyes and a turntable: listening to music |
| | `rain`, `snow` | Umbrella hat and rain drops; snow on the head and snowflakes |
| | `arrived`, `no-results` | Flip board with green flaps that read ARR: success; binoculars and sad eyes: empty search |
| | `on-time`, `departed` | Sunglasses and green flaps that read OK: running fine; a wink and white flaps that read DEP: sent, shipped |
| | `signal-go`, `signal-stop` | Rail signal with the green lamp lit: all clear, status OK; red lamp lit and wide eyes: stop, error |
| | `train-spotter` | Green beanie, binoculars and a passing steam locomotive: hobbies, watching |
| | `bike`, `motorcycle`, `manga`, `gamer` | A bike and a red motorcycle with goggles (flat side views); a manga volume; a game controller and focused eyes |
| | `storm`, `haze`, `fog`, `sleet`, `windy`, `icy` | Cloud with a lightning bolt; face mask and smog; grey fog bands over the lower body; grey beanie, sleet and slush; umbrella hat blown inside out; ice patch and dizzy eyes |
| | `sunny`, `partly-cloudy`, `cloudy`, `clear-night` | Sun and sunglasses; a cloud with the sun peeking out; a grey cloud; a crescent moon, stars and sleepy eyes |
| | `hot`, `heat`, `cold` | Sweat drops and a red thermometer near the top; heat of 35° and up: dizzy eyes, heat waves and a melting ice cream; icicles under the beak and a blue thermometer near the bottom |
| Work | `data-engineer` | Hard hat and a database stack |
| | `data-janitor` | Cap, mop and database, tired eyes: data cleaning |
| | `janitor` | Cap, mop and bucket, tired eyes |
| | `phd-student` | Tired eyes, a pile of papers with a coffee on top |
| | `phd-defended` | Graduation cap and diploma |
| | `epidemiologist` | Face mask and an epidemic curve |
| | `doctor` | Stethoscope |
| | `dentist` | Head mirror, face mask, toothbrush, molar |
| | `researcher` | Glasses and a bell curve |
| | `lab` | Lab coat, goggles, a flask |
| | `reviewer-2` | Angry eyes, glasses, red pen |
| | `deadline` | Dizzy eyes, laptop, coffee |
| | `blood-donor` | Plaster, blood drop, happy eyes |
| | `photographer` | Camera: photos |
| | `popcorn` | Popcorn bucket, wide eyes: watching films and series |
| | `writer` | Notebook and pencil: writing, posts |
| | `imputation` | Missing parts (tail, beak, a foot) filled in as blueprint lines |
| | `speaker` | Lectern with a microphone: talks, journal clubs |
| | `conference` | Lanyard and name badge |
| | `datathon` | Headband, laptop, energy drink |
| | `published` | Holding the journal, happy eyes |
| | `librarian` | Glasses and a book cart |
| | `web-builder` | Laptop with `</>` on the screen |
| | `usage-meter` | Wide eyes and a panel with rising green, yellow and orange bars: usage limits, quotas |
| | `archivist` | Glasses and an open archive box with files: archives, old versions |
| | `station-master`, `station-master-dark` | Conductor cap and a flip departure board that reads DUX: the duck-station site. The dark one has a lighter cap and board frame for dark backgrounds |
| | `ticket-inspector` | Conductor cap and a ticket punch: checks, admin |
| | `train-driver` | Striped train driver cap and a red steam locomotive: trains, travel |
| | `porter` | Conductor cap and happy eyes, no cargo: a base porter |
| | `porter-luggage`, `porter-papers`, `porter-trolley` | Porter with a pile of luggage; with a trolley of paper stacks (documents, data in transit); with a luggage trolley (travel, big moves) |
| | `porter-old-data`, `porter-new-data` | Conductor cap with cargo. Old: a wooden crate with a floppy disk and printouts, tired eyes. New: white parcels with blue tape and a scan code. Use the pair for migrations, before and after |
| | `porter-sealed`, `porter-sealed-old`, `porter-sealed-new` | Conductor cap and sealed cargo: a steel crate with a padlock (private data); the old-data crate with a wax seal and an iron padlock; the new-data parcels with cross tape and an e-lock |
| | `migraine` | An ice pack on the head, eyes shut: migraine research |
| | `privacy`, `survival`, `grant` | A padlock on a database; a Kaplan-Meier curve on a clipboard; papers and a money bag |
| Places | `burmese` | Myanmar: gaung baung headwrap and thanaka on the cheeks |
| | `burmese-longyi` | Myanmar, full outfit with a longyi |
| | `myanmar-flag` | Myanmar: the current flag (yellow, green and red, white star) |
| | `myanmar-flag-old` | Myanmar: the 1974–2010 flag (red, blue canton, cogwheel and 14 stars) |
| | `thai` | Thailand: jasmine garland (phuang malai) |
| | `thai-flag` | Thailand: the Thai flag |
| | `norway` | Norway: the Norwegian flag |
| | `norway-winter` | Norway in winter: hat, scarf and flag |
| | `viking` | Norway, for fun |
| | `lusekofte`, `brunost`, `polar-night`, `midnight-sun` | Norway: knit sweater; brown cheese and slicer; navy duck with a lantern; low sun on the horizon |
| | `mohinga`, `chinlone`, `mango-sticky-rice` | Myanmar: fish noodle soup; cane ball. Thailand: mango with sticky rice |
| | `ghana-visit` | Ghana: the Ghana flag (study visit) |
| Seasons | `thingyan` | Myanmar water festival: padauk flowers and water |
| | `songkran` | Thai water festival: water gun and sunglasses |
| | `syttende-mai` | Norway's Constitution Day: flag and rosette |
| | `santa`, `halloween` | Year-end holidays, Halloween |
| | `thadingyut`, `tazaungdaing` | Myanmar festivals of light: paper lantern and oil lamps; fire balloon |
| | `htamane`, `mont-lone-yay-baw` | Myanmar food festivals: sticky rice pot; sticky rice balls |
| | `nisse`, `paaske`, `sankthans` | Norwegian Christmas (cap and porridge), Easter at the cabin (skis, orange), midsummer bonfire |
| | `russ`, `aurora` | Norwegian school-leaver cap; northern lights |
| | `new-year`, `lunar-new-year` | Party hat and sparkler; red envelope and red lantern |
| | `valentine`, `womens-day`, `mothers-day`, `fathers-day` | Heart balloon; mimosa; flowers; necktie and mug |
| | `earth-day`, `easter`, `thanksgiving`, `birthday`, `summer` | Globe; bunny ears and eggs; pilgrim hat and pie; cake; swim ring and beach ball |
| | `pride` | Pride Month: the six rainbow flag stripes (`split` bands) |

Every Seasons duck uses a non-yellow palette, so it stays visible on a yellow tile.
| Poses | `left` | Faces left, for a placement at the right edge (the light stays on the right) |
| | `sitting` | Resting on the ground, feet tucked under |
| | `chonk` | Fun filler |
| | `bust` | Head only: avatars and 16 px icons, where the full duck is too small |
| | `tall`, `pancake` | Stretched and squashed, for fun |
| | `swimming` | Water: the duck on the pond |
| | `flying` | Sky: wings spread, feet tucked |
| | `sceptic` | Sceptical questions: magnifying glass, one eye narrowed |
| | `counterfactual` | Causality: the duck and its grey counterfactual twin |
| | `family` | A duck with two ducklings: family, teams, groups |

As a 16 px browser-tab icon, the master and the colour variants read well. Props and expressions need 32 px or more. The deconstruction variants suit large sizes only.

## Scroll duck

`out/anim/<variant>-scroll.svg` exists for the base ducks only: filled variants with no props and no explode (one duck, no props, no copies; the master, the colours, the expressions and the single-duck poses). Each one is made to be inlined in a page.

![Scroll frames: assembled, half, exploded, then blueprint lines](out/anim-frames.png)

| Item | Detail |
|---|---|
| Root | `<svg viewBox="...">`. No `width`, `height`, `<style>`, scripts, filters or gradients |
| Groups | `<g id="dk-<part>" class="dk-part" style="--dx:..;--dy:..">` per part: head, beak, eye_l, eye_r, body, tail, foot_l, foot_r, shadow, and props (for example `dk-grad_cap`) |
| Wrapped props | A prop that wraps round a part has two groups with one offset (`dk-headphones`, `dk-headphones-2`) |
| Offsets | `--dx`, `--dy` move a part from the assembled duck to the exploded duck, in viewBox units |
| Faces | `<path class="dk-face">` with fill colours |
| Lines | `<path class="dk-line">`: blueprint outlines, `stroke="currentColor"`, `vector-effect="non-scaling-stroke"`, `opacity="0"` |
| viewBox | Covers the assembled and the exploded positions, so no part is clipped |
| Side file | `<variant>-scroll.json`: offsets per group, the viewBox, the line colour of each blueprint variant |
| Size | 1.7 KB gzip or less per file |

Example CSS, with `--p` from 0 (assembled) to 1 (exploded):

```css
.duck .dk-part {
  transform: translate(calc(var(--dx) * var(--p) * 1px), calc(var(--dy) * var(--p) * 1px));
}
.duck .dk-face { opacity: calc(1 - var(--p)); }
.duck .dk-line { opacity: var(--p); color: #00205b; }
```

On SVG elements, CSS `px` in a transform are viewBox units, so the offsets are correct at any drawn size.

## Change detection

The build writes `out/stamp.json` in the shared format `stamp/1` (`tools/STAMP.md`, `tools/stamp.py`). A site that copies ducks keeps a copy of the stamp as a lock and runs `stamp.py check` on it.

| Field | Changes when |
|---|---|
| `hash` | A duck is added, removed or replaced, gets a new role, tags or group, or the quack files change |
| `items.<duck>` | That duck's role, tags, group or SVG/JSON files change. It equals `variants.<duck>.hash` in `out/manifest.json` |
| `items.quack-files` | A file in `out/quack/` changes |

The hashes cover SVG and JSON files only. PNG and ICO files follow from the SVG, and their bytes depend on the rasterizer version. The build is deterministic, so the same model gives the same hashes.

## Model files

| File | Content |
|---|---|
| `model/duck.json` | Parts, boxes, flats, anchors (prop attach points) and explode vectors |
| `model/palettes.json` | Palettes: one base colour and a shading rule per role |
| `model/parts_lib.json` | Swap parts (closed eyes, open beak) and props |
| `model/variants.json` | One entry per output variant |
| `model/roles.json` | Role text and tags per variant (`country:<iso2>`, `job:<name>`, `season`, `event`). No dates |

| Term | Meaning |
|---|---|
| Role | The colour job of a box: `plumage`, `bill`, `feet`, `shadow`, `eye`, `glint`, `prop_dark`, `prop_light`, `prop_accent` |
| Tone | One of six shades per role (`top0`, `top1`, `left0`, `left1`, `right0`, `right1`). The generator makes them from one base colour. The light comes from the right |
| Face spec | How a box face splits into two triangles (`a` or `b`) and which tone each triangle gets |
| Anchor | A named point where a prop attaches, for example `head.top` |

## Variant operations

| Key | Effect |
|---|---|
| `palette` | Use a named palette (default `classic`) |
| `recolour` | Set the base colour of roles: `{"bill": "#00ff00"}` |
| `swap` | Replace a part with a swap part from `parts_lib.json` |
| `add` | Attach a prop at an anchor: `[{"prop": "party_hat", "at": "head.top"}]`. A prop moves with its anchor part when the duck explodes |
| `scale` | Stretch one part or the whole duck (`"*"`) along `x`, `y` or `z`. The factor must be > 0. A factor above 1 also makes the explode distances longer by the same factor, so the parts of a bigger duck still clear each other |
| `copies` | Add copies of the whole duck: `[{"offset": [x, y, z], "scale": 0.5, "palette": "ink"}]`. Each copy clones the duck as it is after `swap` and `add`, never an earlier copy. Its part ids end in `~1`, `~2` |
| `move` | Move parts: `[{"parts": ["body", "head"], "by": [x, y, z]}]` |
| `lines` | Draw the listed parts as blueprint lines inside the filled duck: `["tail", "beak"]` |
| `mirror` | Face left. The light stays on the right |
| `explode` | Move each part along its explode vector, times this number |
| `hide`, `only` | Remove parts, or keep only the listed parts |
| `style` | `fill` (default), `outline` (blueprint lines) or `labels` (parts sheet) |
| `split` | Cut the duck into vertical bands across its width. `{"palette": "ink"}`: two halves, the variant palette on the left and `ink` on the right. `{"bands": ["#e40303", "navy", ...]}`: equal bands, left to right; an entry is a palette name or a colour that tints the duck (plumage that colour, bill and feet a darker shade). Add `"across": "body"` to size the bands on the duck without its beak, so the last band is not a thin strip on the beak tip. Props follow each band. Band 1 and up prefix their group ids with `s1~`, `s2~`. Fill style only; no scroll SVG |
| `tile` | Put the duck on a solid square: `"#ffdc00"`. The duck shrinks to 75 % in the centre, so the tile shows a margin. A tile duck is not a line colour for the scroll SVG |

A variant that leaves the 512 px canvas shrinks to fit. The master keeps its size. Bad variant data stops the build with a message that names the variant.

## Add a palette

1. Copy the `classic` entry in `model/palettes.json` and give it a new name.
2. Change the `base` colour of each role. Keep the `rule` values.
3. Add a variant to `model/variants.json`: `"mint": {"palette": "mint"}`.
4. Run the build and open `out/index.html`.

## Add a prop

1. Add an entry under `props` in `model/parts_lib.json`.
2. Give the coordinates relative to the anchor point. The anchor is (0, 0, 0).
3. Use the roles `prop_dark`, `prop_light` and `prop_accent`, so palettes can colour the prop.
4. Add a variant: `"scarf": {"add": [{"prop": "scarf", "at": "head.side"}]}`.
5. Run the tests. A prop must touch its anchor part, but must not cut into a duck part: an overlap gives the depth sort two answers. A prop that wraps a part on purpose goes on the `CUTS_IN` list in `tests/test_all_variants.py`, with its reason.

For a flip departure board with other text, run `python3 tools/flap_board.py ABC [prop_name]`. It writes three flap cards with a 5-row block font. The glyph list is in the script.


## Tests

| Command | What runs | Time |
|---|---|---|
| `pytest -q` | Unit tests, two full builds, and the duck checks for new and changed ducks | about 40 s |
| `pytest -q -m "not build"` | The same without the full builds: the quick loop while you work on a duck | about 10 s |
| `DUCKS=all pytest -q` | Everything, with the duck checks for every duck. Run it before a push | about 50 s |

The duck checks are canvas and size budget, prop anchor, no prop cutting into the duck, silhouette, blueprint, 3D print and scroll SVG. A normal run gives them only to the ducks whose SVG differs from git `HEAD`. An unchanged duck passed them when it was committed. An engine change alters the SVG of each affected duck, so those ducks get the checks too. The header line `duck checks: …` names the ducks in the run.

`test_out_svg_is_up_to_date` fails when `out/svg` is older than the model. Run `python -m duckgen build` before each commit, and commit `out/` with the model change.

Other checks:

- The master matches the reference PNG (silhouette and colour).
- No seams on dark backgrounds, no hairline gaps between parts.
- Depth order, mirror, explode and prop combinations sort without a cycle.
- Every palette keeps the light on the right.
- The OBJ, STL and GLB files are closed solids with outward normals, Y up.
- The build is deterministic: the same model gives byte-identical SVG files.

## Layout

```
duck-mascot/
├── duckgen/      generator: model, geometry, colour, sort, render, ops, anim, views, export3d, raster, sheet
├── model/        duck, palettes, parts library, variants (JSON)
├── reference/    the reference PNG the master is fitted to
├── tests/        pytest
├── tools/        fidelity.py, fit_tones.py, preview.py (model work)
└── out/          built files
```

## Credits

The generator is plain Python. It builds on these:

| Work | Used for |
|---|---|
| [librsvg](https://gitlab.gnome.org/GNOME/librsvg) (`rsvg-convert`) | SVG to PNG and ICO rasters, and the tests |
| [Atkinson Hyperlegible Next](https://www.brailleinstitute.org/freefont/), Braille Institute, SIL OFL | The duck builder page font (`duckgen/builder_web/fonts/`) |
| [glTF 2.0](https://www.khronos.org/gltf/), Khronos Group | The GLB 3D format |
| [`<model-viewer>`](https://modelviewer.dev/), Google | Suggested viewer for the GLB on a web page |
| [Cloudflare Workers](https://developers.cloudflare.com/workers/) static assets | Hosting of the duck builder |
| [gifenc](https://github.com/mattdesl/gifenc), Matt DesLauriers, MIT (`duckgen/builder_web/vendor/`) | GIF encoding in the duck builder |
| [mp4-muxer](https://github.com/Vanilagy/mp4-muxer), Vanilagy, MIT (`duckgen/builder_web/vendor/`) | MP4 files for the quack video in the duck builder |
| "Duck Quack" by Freesound Community, from [Pixabay](https://pixabay.com/sound-effects/nature-075176-duck-quack-40345/), Pixabay Content License (`duckgen/builder_web/sounds/quack.mp3`, `out/quack/quack.mp3`; 0.17 s, 3.5 KB) | The quack in the duck builder, its video download and the quack kit |

## Licence

| Part | Licence |
|---|---|
| Code: `duckgen/`, `tests/`, `tools/` | MIT, see `LICENSE` |
| Artwork: `model/`, `reference/`, `out/` | CC BY 4.0, see `LICENSE-ART` |

You can reuse the duck and make new variants. For the artwork, give credit: "Duck mascot by Htun Teza, CC BY 4.0", with a link to this repository.

## 3D and views

`out/3d/` holds a 3D model of every variant with style `fill` and no `explode`: the master, the colours, the expressions, the props, the places and the poses (52 variants). The scroll animation uses its own, shorter list.

| File | Format | Content | Use |
|---|---|---|---|
| `<variant>.obj` + `.mtl` | Wavefront OBJ | Low-poly faces, one material per tone. Y up, 1 unit = 1 mm | Blender, other 3D tools |
| `<variant>.glb` | Binary glTF 2.0 | One mesh, flat normals, one colour per vertex (`COLOR_0`). Y up, 1 unit = 1 m. The duck stands on y = 0 and the beak points along +Z | Web pages, three.js, Blender |
| `<variant>.stl` | Binary STL | Closed boxes only, 1 unit = 1 mm. Some parts float | Inspection |
| `<variant>-print.stl` | Binary STL | One connected piece for a 3D printer, 1 unit = 1 mm | Printing |

The master is about 41 mm tall. Thin painted details (eyes, flags, thanaka) are flats. The OBJ and the GLB keep them; the two STL files drop them.

### Print STL

Some parts float on purpose: the tail above the body, the sunglasses in front of the head. Some props stand apart on the ground: the suitcase, the flags, the pumpkin. The generator joins each loose group of boxes to the main body:

1. It drops the shadow and the flats.
2. It finds the groups of boxes that touch or overlap.
3. It joins each loose group to the main body with a thin support, 1.2 mm wide. A part above the body gets a vertical pillar. Other parts get a short bar to the nearest box.

A test checks that each print STL is one piece. Your slicer can still add its own supports for overhangs.

### View a GLB on a web page

Load the `<model-viewer>` script once, then point the element at the file:

```html
<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/4.0.0/model-viewer.min.js"></script>
<model-viewer src="duck.glb" alt="Low-poly duck" camera-controls auto-rotate></model-viewer>
```

In three.js, load the file with `GLTFLoader`. In Blender, use File > Import > glTF 2.0.

### Views

`out/views/` shows each 3D variant from the front (the beak side), the side and the top, at one scale per variant. Put the three next to the isometric duck for a character sheet.

## Blueprint style and manifest

Every filled variant also comes as a blueprint line drawing, props included. The drawing has the same canvas and the same fit as the variant's own SVG, so a page can swap the two files with no layout shift.

| Folder | Lines | Use on |
|---|---|---|
| `out/svg/blueprint/` | navy `#00205b` | yellow, white and grey backgrounds |
| `out/svg/blueprint-yellow/` | site yellow `#ffdc00` | navy backgrounds |

The lines follow the blueprint variants: 2 px face outlines, 1 px dashed face diagonals (faces under 900 px² get none), 1.5 px outlines for flat details. The background is transparent. Each file is at most about 5.5 KB (6 KB for scenes with several ducks: `family`, `counterfactual`). The master touches the top and bottom of the canvas, so half a line width falls outside there.

`out/manifest.json` lists every variant:

```json
"santa": {
  "group": "Seasons", "role": "Year-end holidays", "tags": ["season", "event"],
  "files": {"svg": "svg/santa.svg", "blueprint": "svg/blueprint/santa.svg",
            "blueprint-yellow": "svg/blueprint-yellow/santa.svg", "png": {"16": "..."}, "ico": "...",
            "glb": "3d/santa.glb", "views": {"front": "..."}}
}
```

Paths are relative to `out/`. `scroll` and `scrollJson` appear for the base ducks only. The kit holds no dates: the site decides which duck shows when.

## Quack duck

`out/quack/` holds the master duck with a beak that a page can open with CSS (for a "Quack" button). Inline the SVG, then toggle one class.

| File | Look |
|---|---|
| `quack.svg` | Master colours |
| `quack-station.svg`, `quack-navy.svg` | Station and navy palettes (navy for yellow tiles) |
| `quack-blueprint.svg`, `quack-blueprint-white.svg` | Navy lines (yellow tiles), white lines (dark tiles) |

Every file has the same groups. The closed beak is split at mid height; at rest the file looks like the master duck.

| Group | Role |
|---|---|
| `#beak-upper` | Upper half of the beak; does not move |
| `#beak-lower` | Lower half; its `transform-origin` attribute (not an inline style, so a strict CSP allows it) is the beak hinge, so `rotate(18deg)` opens it |
| `#beak-mouth` | Dark wedge in the gap, `opacity="0"`; fade it in with the rotation |
| `#sound` | Sound lines at the beak tip, `opacity="0"` |

```css
#beak-lower { transition: transform .08s linear }
#beak-mouth, #sound { transition: opacity .08s linear }
.quacking #beak-lower { transform: rotate(18deg) }
.quacking #beak-mouth, .quacking #sound { opacity: 1 }
```

One quack, the same in the kit, the duck builder and its video download:

| Step | Time |
|---|---|
| Add `.quacking` and start `quack.mp3`, in the same frame | 0 ms |
| Beak fully open (sound peaks at 35 ms) | 80 ms |
| Remove `.quacking` (sound ends at 160 ms) | 200 ms |
| Beak closed | 280 ms |

`out/quack/quack.mp3` is the same sound as the builder's (0.17 s). Under reduced motion, play the sound and skip the class.

`out/manifest.json` has the same facts under `quack`: the files, group ids, hinge point, open angle, `viewBox`, this CSS, the `timing` (ms) and the `sound` file. Each file is about 1.2 KB gzipped, with no raster, script or SMIL. `duckgen/quack.py` builds them; `tests/test_quack.py` checks the contract.

## Duck builder

**Live: [duck.htunteza.com](https://duck.htunteza.com)**

The duck builder is a one-page web app: pick a starting duck, change its colour, face and items, then download the duck as SVG or PNG, or share it. Everything that builds a duck runs in the visitor's browser. The server hands out static files, plus the chat-card tags of the share view (below); there is no account, no upload and no tracking.

### Build and run it

1. Build the kit and the page: `python -m duckgen build`. The page lands in `out/builder/`.
2. Try it locally: `python -m http.server -d out/builder 8000`, then open `http://localhost:8000`.
3. Host it anywhere that serves static files. The live copy is a Cloudflare Worker with static assets, plus the small Worker in `worker/` for the share view. The deploy script is kept outside this repository, because it holds account settings.

The page sends `noindex` (header and meta tag), so search engines do not list it.

### Quack

The Quack! button opens the beak of the current duck and plays a quack (three overlapping voices, so fast presses stack). Under reduced motion the sound plays and the beak stays still. The button is off while an item sits on the whole beak (face mask, magnifier). An item that hangs under the lower beak (icicles) turns with it: `JAW_RIDERS` in `duckgen/builder.py` lists those, and the catalog names their layers in `quack.riders`.

The quacking duck downloads as a GIF or a video (main row, next to PNG), or as an animated SVG (More → "Vector (SVG)", next to the still SVG). All show a double quack on a 1.6 s loop:

| Download | Made how | Sound | For |
|---|---|---|---|
| GIF, 512 px | Frames drawn in the browser, encoded with gifenc. Transparent (on/off alpha) unless "Put the background in downloads" is on | No (GIF has no sound) | Chats and messages |
| Video, 720 px, 30 fps, 3.2 s | Encoded offline with WebCodecs (H.264, then VP9; AAC, then Opus) and written by mp4-muxer as a normal MP4 with the length in its header. Two loops on the stage background. Browsers without WebCodecs record in real time with MediaRecorder instead | Yes | Messages and posts that need the quack |
| Animated SVG | SMIL (`animateTransform`, `animate`); plays on its own, also as `<img>` | No | Web pages |

In the video, each quack sound starts at the time where the beak starts to open: 0 ms and 360 ms in each 1.6 s loop (`TIMING` in `duckgen/quack.py`). The sound peaks at 35 ms, while the beak opens, and ends at 160 ms, while the beak is still open. The encoder places every frame and every sound by timestamp, so the picture and the sound cannot drift.

The quack beak comes from `duckgen/quack.py`, the same geometry as `out/quack/`. `compose_quack()` in `duckgen/builder.py` and `quackFrame()` in `builder.js` build the same SVG; a Node test checks that.

### Share view

Share (main row) opens the sharer's page, `/share`. The link it sends opens the stage, `/q`: what a friend sees.

```
builder ──[ Share ]──▶ /share?c=red&hat=santa_hat          (the sharer)
                        Background: white, grey, yellow, navy (none for GIF)
                        Send as: Link (ready at once), Video file with sound, GIF file
                        preview of exactly that → Share; Back to the builder; See the duck's page
friend ──── link ────▶ /q?c=red&hat=santa_hat               (the receiver: the stage)
                        a full screen in the duck's colour; the duck builds itself and quacks once;
                        each tap: the duck jumps and quacks (sound, "Quack!" bubble) and one line appears
                        (Colour, Face, Hat, Eyes, …); after the last line: Make your own duck
```

| Part | How |
|---|---|
| Background | Each colour has a default with the most contrast to the body (`bg` per palette in `catalog.json`). A background picked in the builder or the share view goes into the link (`bg=`) |
| Preview | Link is ready at once. A video or GIF is made when the sharer picks it, shown, then Share is enabled |
| Share | The phone's share sheet with the file (`navigator.share`); else Download, or Copy link |
| Chat card | `worker/` answers `/q` with the page plus Open Graph tags. The card teases and the stage reveals: the picture is a static file made by the build, `previews/<colour>-<background>.png` (16 colours x 4 backgrounds, 1200 x 630, the plain duck mid-quack with a "Quack!" bubble), the title is "Someone sent you a duck", and the line only counts what the stage will show ("It has 2 things to show you"). The Worker draws nothing, so it stays far inside the free plan's CPU limit. The image address carries the catalog version, so a new kit gives new images. The sharer's Link preview shows the same card |

`quack_preview_svg()` in `duckgen/builder.py` makes the same SVG as the page's `quackSvg()` (tested in Node). The Worker reads the link with the page's `readSel()` and `duckTitle()`. Old links (`/?…`) still open the builder.

### How it works

`out/builder/` is a static page that builds a duck from parts. The duck stays on screen; the parts sit in tabs: Start (every kit duck the builder can express), Colour, Face (expression, open beak, face left), Hat, Eyes, Neck, Outfit, Holding, Ground, Flag and Extras. Each tile shows the option on your current duck. Undo and redo (Ctrl+Z, Ctrl+Shift+Z), Random and Remove items help you try things. Downloads give SVG or PNG (transparent, or with the stage background). More gives a share link and "Save as a kit variant", a line for `model/variants.json`.

| File | Content |
|---|---|
| `catalog.json` | Every layer on one shared canvas, with its draw order (`z`, `r`), box and explode offset; the groups; the Start ducks and the variants left out |
| `index.html`, `builder.js`, `builder.css`, `fonts/` | The page (no framework; Atkinson Hyperlegible Next, OFL). `compose()` in `builder.js` matches `duckgen/builder.py` |
| `_headers` | Strict content security policy for static hosting |

`model/builder.json` holds the groups, their order and the option labels. A new prop needs a label and a group there, or the build stops and names it. Hat, Eyes, Neck, Holding and Flag take one item; Outfit, Ground and Extras take several. The stack never depends on the order of taps.

Tests check that every Start duck rebuilds its own variant, that a layered duck matches the kit's render of its spec, and that the page and the kit compose the same SVG.
