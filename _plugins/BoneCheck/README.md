# BoneCheck

Warns when your active Customize+ templates change bones your character's skeleton doesn't have right now, so that
part of the template silently does nothing. Typical case: a template scales `iv_...` (IVCS) bones, but a non-IVCS body
mod is winning the body files in Penumbra.

## What it shows
- For every switched-on template in the Customize+ profile that is active on you: how many bones it changes, and which
  of those are missing from your skeleton, grouped with a plain hint (IVCS, hair, extra/accessory, face, weapon, tail).
- For IVCS bones: which mod your body files/skeleton come from right now, which IVCS mods exist and whether they are on,
  with their priorities, and what to change in Penumbra.
- A warning for bones that are present but scaled to 0, negative, or more than 10x.
- "Ignore this template" per template (undoable).

## Where
- `/bonecheck` opens the window (also the plugin's main/settings button).
- PocketPhone app "BoneCheck" (bone icon). Badge = templates with missing bones. One banner per new problem (it must show
  in two checks in a row, so a redraw doesn't trigger it). Without the phone, a chat line can stand in (setting).

## How it works
- Every 5 seconds, and 1.5 s after a Customize+ change or a Penumbra redraw of you, on the game's framework thread:
  reads the bone names of every partial skeleton of your character (FFXIVClientStructs), the active profile and its
  templates via Customize+ IPC, and (only when something is wrong, at most every 20 s, or after a redraw / "Check now")
  where your body files come from via Penumbra IPC. Read-only: it changes nothing in Penumbra, Customize+ or the game.
- Skipped while zoning or in cutscenes.

## IPC used
- `CustomizePlus.Profile.GetActiveProfileIdOnCharacter`, `CustomizePlus.Profile.GetList`, `CustomizePlus.Profile.GetTemplates`,
  `CustomizePlus.Profile.OnUpdate` (event)
- Penumbra.Api 5.19.2: `GetModDirectory`, `GetModList`, `GetGameObjectResourcePaths`, `GetCollectionForObject`,
  `GetCurrentModSettingsWithTemp`, `GameObjectRedrawn` (event)
- PocketPhone (via PocketPhoneIpc.cs, app id `bonecheck`)

## Install (dev)
Dalamud Settings > Experimental > Dev Plugin Locations: add
`E:\custom14mods\_plugins\BoneCheck\BoneCheck\bin\Release\BoneCheck.dll`, then enable BoneCheck in the Dev Tools plugin list.
