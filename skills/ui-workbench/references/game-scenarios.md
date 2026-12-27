# Game scenarios

Pick rows matching the game's mechanics. Fix the starting save or synthetic state before comparing options, and state the observable outcome before activating a control.

| Surface | Player task | Interruption or edge case | Observable result |
| --- | --- | --- | --- |
| Quick slots, wheel or physical kit | Discover how to select, equip, use and put away a tool. Compare selection, pending change, held item and empty hands. | Reverse mid-switch, cancel, lose focus or open another menu while holding the selector. Release there. | Camera and gameplay input stay with the intended layer. No delayed equip. Prompts, slots and hands agree after return. Reopen storage and retrieve a previously stored item. Check that switching equipment preserved its identity and any associated records. |
| Start and continue | Save away from spawn at a different hour. Cold start, continue and move. Compare with a fresh start. | Back out, skip, then continue. Repeat with an item equipped. | Record the last menu frame, first world frame and first accepted input. Check location, light, ambient sound, facing and item state. Avoid a flash of the starting room, camera travel through walls or accidental activation by the confirm key. |
| HUD | Spot a threat, read direction, and react while moving | Low health, bright flash or sky, simultaneous pickup | Threat and reticle stay visible. Critical cues survive routine notices and stay distinct without hue alone. |
| Inventory | Find a stack, split it, equip or consume one, and return | Full bag, last item, cancel mid-drag | Counts change once on success. Cancel preserves counts. Focus moves to a valid slot after removal. |
| Map | Pan, zoom, place a waypoint, recenter, and navigate | Dense overlapping pins, map edge, wrong floor | Target stays under zoom anchor. Waypoint matches world and compass when play resumes. |
| In-game phone | Open a message, read a thread, reply, and back out | Call interrupts draft, long sender name, no signal | Draft and scroll follow game policy. Back unwinds one layer. Typing never fires world actions. |
| Shop | Check price, change quantity, confirm, and reopen | Insufficient funds, full bag, double confirm, cancel | Valid purchase debits displayed total once and grants items. Rejection preserves balances and offers recovery. Test currency only. |
| Dialogue | Advance subtitle, reveal choices, pick, and exit | Held advance key, timed default, long translation | Revealing choices never selects one accidentally. Next line and flags reflect the choice. |
| Quests | Track objective, progress it, and claim reward | Completing tracked quest while details are open | Journal, map, and HUD agree. Claiming twice never duplicates a reward. |
| Character status | Preview loadout and compare modified stats | Buff expires mid-preview or requirement fails | Base, current, and proposed values stay distinct. Cancel restores live state including changes during preview. |

## Inputs

Verify the same outcome across each supported input, recording action and focus counts separately from travel time.

- **Mouse or touch.** Hit edges of small targets, release a drag off-target then retry, and provide a tap path for hover-only info.
- **Keyboard.** Start without the mouse. Enter, verify initial focus, navigate both directions, confirm, back out one layer at a time, restore focus, and test slot numbers while editing text.
- **Gamepad.** Use actual bindings. Test D-pad and stick across ragged grids, disabled slots, and scroll edges. Test hold and repeat, disconnect mid-confirm, and device switching. Prompts follow the last intentional input while ignoring drift, and confirming never fires a world action.

In browser prototypes, keep one enabled button per shortcut in the active layer, set `inert` on covered layers, and move focus on open and close:

```html
<button data-act="heal" data-key="Digit1" data-pad="0">Use bandage</button>
```

- Check preconditions inside `ACTIONS.<name>` before mutating state. On rejection, set a visible error and **return `false`** to skip `data-set`, `data-toggle`, `data-busy`, and `data-toast`. A bare return counts as success. On success, update `state` synchronously.
- `data-key` uses `KeyboardEvent.code`. Enter and Space activate a focused native button first. Test both on Cancel when Buy has a shortcut, then test the shortcut unfocused. Text fields and selects keep their keys including Escape.
- In slider mode with Separate clicks, Tab both directions at 0%, 50%, and 100% to verify covered buttons are skipped and become usable again when revealed.
- In One at a time, declared number keys take priority over design switching even after toolbar use. `data-pad` takes a [standard gamepad button index](https://www.w3.org/TR/gamepad/#remapping) and fires once per press. Add explicit buttons for directional actions. Because the harness does not model sticks, haptics, repeat timing, or engine remapping, report simulated input separately from hardware tests.

## In-game checks

On the narrowest supported screen, cross a digit boundary such as 99 → 100 and confirm nearby targets stay put. Drag through empty HUD space to steer, then open a modal and verify the same gesture cannot reach gameplay. Cancel a pointer mid-drag and resume with no held action.

1. Load the same checkpoint and camera in a local build. Repeat success, cancel, interruption, and re-entry with real bindings. After closing the overlay, verify gameplay state, cursor capture, camera movement, pause, audio, and time progression match project rules.
2. Inspect the busiest scene in motion at supported aspect ratios, UI scales, and safe areas against bright and dark backgrounds, including long localized lines and subtitles. Check for occlusion, clipping, unstable world markers, and prompts disappearing too fast to act.
3. Capture a matched before/after pair plus a short sequence for timing-sensitive transitions. Record build, viewport, scale, device, action sequence, and observed result. Check frame budget if the UI updates during play, and list missing engine, device, or player evidence explicitly.
