# From a sound source to a playable mix

For advice or diagnosis use existing evidence only. For production work on the requested cues in one repeatable stretch of play. Respect the project's budget, recording permissions, runtime and delivery formats. A request for assets alone ends at the audition and export.

## Decide what the player should hear

Record the starting build, listener path, output device and mix settings. Capture the actual game output with picture and a time reference. Pick a comparable location, action or performance to study. Describe the audible difference in terms of material, distance, rhythm, room and what the player must recognize. Keep reference audio separate from shippable files.

For each cue identify its source, start, changes, stop or interruption, and what should remain audible under it. Include intentional silence. For example, a washer winding down exposes room tone before the end bell. Cutting the entire room or playing the bell while the motor is at full speed changes what the player infers.

## Make and audition the sources

Search existing assets and rights first. Fill gaps with original recordings, Foley, synthesis, permitted generators or licensed material. Keep the original and editable layers. In the project's asset record keep the cue ID, creator, source, terms, attribution, edits and separate permissions for game distribution and raw file sharing. Verify voice usage and consent for the intended performance. Keep restricted masters outside distributable folders. Use an authorized substitute or mark unresolved rights before shipping.

| Source | Production and listening test |
| --- | --- |
| Impacts, footsteps, mechanisms | Match surface, force and perspective. Separate attack, body and release where they vary independently. Align the audible attack to contact, accounting for leading silence. Record distinct takes for frequent events and audition repeated triggers at walking and running speeds. Avoid immediate repeats when variants allow. |
| Rooms and equipment | Separate the background bed from local emitters and occasional details. Preserve direction when the listener turns. Match loop boundaries or crossfade, audition several wraps after import, then test start, steady operation, shutdown and restart. Listen for periodic clicks, rhythmic repetition and doubled sources. |
| Speech | Give each speaker a performance reference, pronunciation notes and the preceding line. Compare takes in context, keep identifiers stable across locales, and time subtitles and mouth movement to the final edit. Follow [encounter checks](audio-dialogue.md#in-game-checks) for branching, ducking and interruption. |
| Interface | Separate physical button contact from acceptance, rejection and cancellation. Fire success from the committed state. A held key, failed action or redraw must not replay confirmation. Keep critical information perceivable with audio muted. |
| Music, when requested | Use original or cleared material. Define entry, exit and transition points against play states. Audition rapid reversals and speech over the busiest passage. Preserve the player's volume settings on resume. |

For recording or generation, isolate one layer per take. Specify the object, material, motion, intensity, microphone perspective, duration and decay. Leave room for the tail and capture clean room tone separately. For procedural sources audition the actual parameter extremes and transitions. Regenerate or recut the failing layer if the action sounds wrong in isolation.

Trim unintended silence and clicks without erasing attacks or tails. Match perceived levels for comparing takes, then set relative levels in context. Compare suitable alternatives on the same action, solo and in the full mix. Select by recognition, plausibility and fatigue over repeated use. Follow project review rules for open decisions. Keep placeholders identified until replaced.

## Connect the cue to play

Tie one-shots to committed event IDs. Delay a frame across the commit, cancel just before it, pause just after it, then seek and restart. Expect one confirmation for a real commit, none for cancellation or scrubbing, and one active loop on return. Check mute across all groups.

Bind the cue to its owning event or object. Choose listener-relative or world-space playback deliberately. Tune distance falloff, occlusion, room transitions and reverb on the listener path. Check near, far, behind a barrier and facing away. Limit simultaneous voices and set priorities so repeated low-value sounds cannot steal a critical cue. Test stopping, destroying and reloading the source.

Route through existing volume controls. Set the most important cue first, bring up competing layers and mute them individually to locate masking. Adjust timing, spectrum or ducking at the offending source and check recovery. Test the busiest allowed combination, then listen quietly and in mono where supported. Compare the imported or streamed asset with the master for codec delay, clipped tails, loop seams and first-use latency. Check actual playback on the target platform, including audio unlock and resume where relevant.

## Prove the change

For a reference comparison, identify which layers were kept, replaced or deliberately omitted. Pair each claimed layer with a player action or reachable environment and a timestamp in the recorded output. At peak overlap, check that the action the player needs to recognize is still audible. A file in the bank does not establish playback.

Replay the baseline path at the same gain. Include a quiet interval, the busiest overlap, an interruption and re-entry when applicable. Compare input, contact, audible onset and visible result on one timeline. Check what a listener can identify without the picture and what a player still understands muted. Fix the responsible source, event, spatial setting or mix and replay the failed portion with its neighbors.

When available, use FFmpeg on the actual output capture to localize defects. Select the intended track. The first command reports sample peaks and RMS per channel. The second reports integrated loudness and true peak for a representative passage.

```bash
ffmpeg -hide_banner -nostats -i "$CAPTURE" -map 0:a:0 -af astats=reset=0 -f null -
ffmpeg -hide_banner -nostats -i "$CAPTURE" -map 0:a:0 -af ebur128=peak=true -f null -
```

Check unexpected silence, overload and channel imbalance against the project mix and playback chain. Short one-shots can fall below the loudness gate. Inspect their waveform and listen in context. Meters alone cannot establish timing, intelligibility or quality.

Hand off the changed cue IDs and sources, matched clips with timestamps, listening observations, measured issues and fixes. Distinguish file checks, engine playback and target-device listening. If the track is absent or nobody could hear it, report listening as unverified. A trigger log or a silent test asset proves wiring only.

The [sound design demonstration](https://www.youtube.com/watch?v=-0jN9buYPJE&t=584s) illustrates combining different sources. Use the project's permitted tools.
