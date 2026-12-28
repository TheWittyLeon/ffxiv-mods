# Ear and tail techniques (reference notes)

Full write-up with images: https://claude.ai/artifact/GnYknSKgBYFuTCc3rhyGuY
Earlier plan doc: https://claude.ai/artifact/XXQK8CUNNzYDe7Tre6ZPhf

## Ears (learned from Toshio's kitty ears, pack in _downloads\x3)
- Two thin sheets per ear (back + front, 2-3 mm apart); ragged fur edge comes from texture alpha.
- hair.shpk material, so it dyes with hair + highlight colour. Dawntrail hair layout:
  norm R/G = normal, norm B = highlight mask, norm A = alpha cut-out; mask R 255, G roughness, B 49, A strand shading.
- Rig: weight fades j_kao (base) -> j_ex_met_a / j_ex_met_b (tip): 8 / 32 / 43 / 69 / 94 % base to tip.
- Host: crown-style head item with j_ex_met_a/b (Tamamo Headband e5035, or our Bunny Crown e0239).
- Hide vanilla ears with the EQP crown change (already in build_catears_flux.py).

## Tails (learned from Furrine Tail by Catcraft!, F:\dpenumbra\Furrine Tail; work copy _work\furrine)
- Solid opaque core + ~20 cone-shaped alpha fur rings stacked like shingles: fluffy from every angle at ~4k tris.
- Separate materials: core (opaque) and rings (alpha). Shape variants = same rig/UVs, scaled.
- Rig: j_kosi -> n_sippo_a..e, up to 4 bones per vertex. Lalafell needs a tail-bone skeleton (IVCS FluxHD2) or a static waist-only fallback.
- Patterns change only the norm blue channel (highlight mask) -> ship as a Penumbra option group.
- Do better: BC7 textures (not uncompressed), own texture paths, tip colour as its own option.
- Toshio's tail (22k-tri tube on the headband) is the weaker approach.

## Our own version (plan)
Ears v2 on Lalafell first (thick shell + inner bowl + rim/inner fur cards, Fluffy/Sleek/Lynx options),
then Miqo'te, then tail. Generate fur textures in Blender from strand curves, pack to hair layout by script.

## Where things are
- Build/port scripts: _tools\scripts (build_catears_flux.py, ear_offsets_db.py, mtrl_paths.py, *_render.py)
- Analysis scripts: _tools\scripts\analysis (mesh stats, texture channel stats, breakdown renders)
- Work files: Cat Ears Flux\_work (toshio\, furrine\, crown\, options\)
- Pipeline: Blender -> FBX -> TexTools .db -> ConsoleTools /wrap ... /mats -> .pmp; check with /resave.
