# Male Miqo'te idle test (0.1.0)

Game file replaced: `chara/human/c0701/animation/a0001/bt_common/resident/idle.pap` (the default standing idle only).

## Route A: ready-made file (try this first)
1. In Penumbra, import `Miqote M Idle Tailsway Test.pmp` and enable it.
2. Set its priority to 6 or higher. Graceful Tails Core Movements is on at priority 5 and replaces the same file.
3. Redraw your character, weapon away, and use `/cpose` until you are in the default standing pose.
4. If the game crashes or the pose is broken, disable the mod. Nothing else is changed.

The .pap was written by our own script, not by the game's tools. It reads back correctly outside the game. It has NOT been loaded in the game yet.

## Route B: VFXEditor 1.9.4.6 import (backup)
Labels marked [source] were read in the plugin's public 1.9.4.6 source code. Steps marked [unconfirmed] were not checked.
1. Open VFXEditor's Pap editor. Load Character > male Miqo'te > Idle, as the source file and as the file to replace. [unconfirmed layout; "Idle" entry is in source]
2. Animations tab > choose `cbnm_id0` (Havok index 1). Do NOT touch `cbna_add_dmg_f` (index 0). [source + checked in the file]
3. Motion tab: the skeleton should be `chara/human/c0701/skeleton/base/b0001/skl_c0701b0001.sklb`. Click Replace and pick `miqote_m_idle_tailsway.glb`. [source]
4. In "Animation Import": Animation to Import = `cbnm_id0`; tick "Skip Bones Unanimated in Original Motion"; leave "Compress Animation" off for the first try. [source]
5. TMB tab: the import does not change the timeline. Change its two length values from 54 to 180: the timeline header and the C009 entry. [values checked in the file; exact field labels unconfirmed]
6. Update / export from VFXEditor as usual. [unconfirmed]

VFXEditor samples at 30 fps and takes the length from the file (6 seconds, 181 frames). [source]
