# From a gameplay capture to a working interface

## Make matched concepts

1. Identify the decision the player must make, how much time they have and what must stay visible. Capture the current UI and a clean frame of the same build, checkpoint, camera, FOV, viewport, UI scale and exposure. Keep a second demanding background for verification. For a full-screen menu use the real display bounds and game art direction. For a physical display keep the device, hands and viewing angle in frame.
2. Give the permitted image tool the clean gameplay frame, allowed style references, the game's setting and the actual content. Specify the live values, localized strings, input hints, safe area, protected landmarks and editable UI region. Ask for a finished player view at the original aspect ratio. Keep the surrounding scene and gameplay facts fixed. For missing permission or tools, compose editable mockups locally over the permitted frame. If no frame is available, label the stand-in and defer claims about fit in play.
3. Follow the project's exploration count and review process. Vary how options communicate priority or support an action. Keep one identity per candidate from concept to playable trial. Compare framing and landmarks against the clean capture. Reject changes to the scene, hands or perspective, invented affordances and missing critical states. Correct drift before adopting a target. Replace unreliable generated lettering with real text for the legibility trial.

**Concepts only.** For blind review, send the same-frame images with corrected type, randomized codes, task and criteria. Strip identifying filenames and metadata. Collect visibility, hierarchy and occlusion scores before revealing the mapping. Deliver the concepts and assumptions. Leave movement, timing and interaction unverified.

**Playable comparison.** Translate each direction into editable type, spacing, iconography, materials and behavior. Use the same data and scenario in every [playable option](../SKILL.md#build-the-comparison). Keep generated previews and private labels out of the playable blind package. A candidate must survive a change of value, focus and feedback before it can win an interaction trial. Keep mappings private until [review](../SKILL.md#blind-review) ends.

Before scoring an interactive map prototype, switch destinations, reselect the active destination and check the empty state. Repeat in the game after integration. Check every meaningful mark, including circles baked into map artwork. Remove stale markings from the background and draw them from the active state.

## Rebuild and compare in engine

Keep the approved interaction and art direction. For a narrow fix, check the affected state and nearest regression. For a new screen map each visible element to its data source, allowed actions, focus owner and update event. Use the game's fonts and bindings. Keep reusable art separate from runtime text, values and hit regions. Verify permission to ship any extracted artwork. A flattened screenshot cannot serve as a working screen.

| Surface | Decisive trial |
| --- | --- |
| HUD | Trigger a critical change during a routine notice while moving. Track which cue wins, whether it obscures the target and whether it clears on recovery. Check minimum, maximum and rapidly changing values without relying on hue alone. |
| Inventory or journal | Change the highlighted item while the panel is open. Verify the preview, quantity, description and available actions follow the same item. For 3D inspection, rotate the live model, switch items and return to the prior selection without rotating the player camera. |
| Phone, terminal or other physical display | Measure usable pixels at the actual reading pose and FOV. Compare the four projected screen corners, text bounds and input positions through motion. Check perspective, glare, clipping, hand occlusion and contact with the intended key. Verify the visible result follows the accepted input exactly once. Retest outdoors and indoors where applicable. |

Capture the selected target and matching live state at native scale. Alternate or overlay aligned frames. Compare anchors, type size, contrast, icon silhouettes, spacing and occlusion. For different backgrounds compare the UI regions and protected landmarks separately. Correct the largest meaningful discrepancy at its source and repeat. Preserve deliberate deviations needed for readability, accessibility or input and explain them.

Repeat on the withheld background with long localized content, a rejected input, cancellation and reopening. For shared sound and animation, compare contact, committed state, cue and visible change in a synchronized capture. Run the [gameplay checks](game-scenarios.md#in-game-checks) on the same pass. Show the target, actual before/after and a changing state in play. Identify any evidence limited to a mockup, browser or editor.

The [HUD and inventory demonstration](https://www.youtube.com/watch?v=-0jN9buYPJE&t=646s) shows the transition from screenshot concepts to live values and inspectable items.
