# DrawSight's rulebook

This is the machine's standard for every video it makes, written so it runs well with nobody watching. The owner set it on Dec 29-30, 2026.
Claude reads all of it when it writes or checks a script (tools/claude_steps.py: blueprints). The renderer reads the limits below and enforces
them on every render (tools/episode.py, tools/blueprint.py). A script or render that breaks a hard rule is refused. It is never posted "close enough".

The quality rule: **keep getting better and never slip backwards.** "The 60-day clock" (tools/episodes.py: clock) is the floor, not a mould.
Each video is fresh in its own packaging, better in some way and weaker in none: story, information, animation, voice, sound, captions,
legal line. Quality is never traded for volume. A slot with nothing good enough stays empty.

## 1. Script

- **Hook:** the first spoken words and the first picture make people curious or tense within 2 seconds. Use a person, a moment or a
  number with stakes. Never a greeting or a title card.
- **Story:** a relatable moment with an example person in the first 8 seconds, tagged "Example" on screen. A turn between 14 and 34 seconds
  (a twist, a crisis or a surprise). Then the payoff: what the viewer now knows that they didn't. A list read out is not a story.
- **Facts:** only from official sources (IRCC and canada.ca, provincial governments). Each fact cites a verified fact id (content/facts.json,
  or an approved queue item), in its meaning, never stretched. A number from the past carries its date. A forecast is called DrawSight's
  estimate every time it appears.
- **Weight:** every fact is the most useful thing to say at that point, said fully, correctly and as clearly as it can be. A number comes
  with what it means for the viewer, and a rule comes with who it applies to. Nothing is half-said, padded or rushed. A script that is thin
  for its length, skips the "so what", or leaves a viewer unsure what to do is refused and rewritten, not rendered.
- **One ask, one follow:** exactly one engagement question people want to answer (under 50 characters on screen), and one follow line
  tied to value ("Follow for next week's forecast"), not "follow for more".
- **Voice of Pin:** warm, calm, a bit of a nerd about official sources. Humour is aimed at paperwork and waiting, never at people. No advice
  to a person, no promises, no fear or false urgency. No links, handles or hashtags in anything spoken or shown.
- **Spoken text:** numbers spelled as said ("six hundred", "seven sixty-one"), acronyms as letters ("I R C C", "C R S"). The caption shows
  digits and IRCC. A raw digit in spoken text is refused.
- **Legal end lines:** only those that apply, mirrored in the caption footer.
  - Always: "Not immigration advice. Not affiliated with IRCC or the Government of Canada." and "Narration is AI-generated."
  - "Source: IRCC, canada.ca" when facts are cited.
  - "X is an example, not a real person" only when that person appears on screen.
  - "Forecasts are estimates, not guarantees" only when a forecast or chance appears.
  - "Check your situation on canada.ca or with a licensed consultant (RCIC) or lawyer" when it explains a process or rule someone might act on.
- **Length:** what the content needs, usually 35 to 90 seconds. Never padded, never cut short of what it must explain. Facebook Reels have no
  maximum, and Instagram Reels go to 3 minutes. Keep it under 3 minutes.

## 2. Visuals

- **Full frame:** every scene is full-frame and animated: a setting, characters acting, data that moves. No card on a plain background, and
  no frame that is mostly empty (the render check refuses one).
- **Safe zone:** keep text clear of the top 220 px and the bottom 340 px, and clear of the right edge's buttons.
- **No collisions:** no text over text, labels clear of captions, numbers clear of characters. Captions never cover a face.
- **Faces match the moment:** joy and surprise use raised, arched brows and a smile (face "joy"). Worry uses brows up in the middle.
  Never a brow slant that reads as anger unless the story is about anger.
- **Times and dates:** times are in Toronto time with "ET" ("Dec 7, 6:14 AM ET"), never UTC. Every past number carries its date.
- **Captions:** whole phrases of 8 words or fewer, starting on their spoken word. The domain shows only in the last 1.5 seconds.

## 3. Voice

- **Narrator:** Kokoro af_bella, the owner's pick (Dec 29). Always this voice.
- **Phrasing:** each line is spoken in its phrase groups, one take each. Breathe at commas, stop longer at sentence ends, and pause before
  a twist or reveal. Key facts are said a little slower and fuller, and connecting words lighter.
- **Rate:** 150 to 170 words a minute over the spoken stretch. Never faster than 1.06x to fit a length; the script gets shorter instead.
- **Pronunciation:** use the lexicon in tools/episode.py: IRCC, CRS, PNP, RCIC, NCLC, CLB, ECA, FSW, CEC and FST letter by letter, with a stressed
  "Eye". Add a word there the first time it is misread, so the fix sticks.
- **Sync:** captions within 150 ms of the voice, measured on every render.
- **Listening check:** an independent transcription (faster-whisper) checks that every number, acronym and name is heard as written.

## 4. Sound

- **Loudness:** -14 LUFS integrated, true peak at -1 dB or lower, and 0 clipped samples.
- **Mix:** effects sit 12 dB under the voice, and the music is ducked under the voice.
- **Music:** the music has a shape. It drops out for a crisis and swells on a win. Never one flat bed.

## 5. French

- Every video has native Canadian French for every spoken line: Facebook's French caption file and a French first comment on Instagram.
  The French uses IRCC's French names ("note" for score, "Entrée express"). A video without its French files is not complete.

## 6. Self-review on every render (automatic)

Before posting, the render must pass:
- the script checks (tools/blueprint.py: check);
- the voice checks: rate, sync, dead air of 1.6 seconds or less between lines, and weight;
- the listening check, where its model is available;
- the sound check: loudness, peak, clipping;
- the frame check: a frame sampled every 2 seconds, none of them mostly one flat colour (empty frames).

## 7. When a check fails

- **Script fails:** Claude rewrites it once with the misses named. If it still fails, it is dropped from the bank and logged.
- **Render fails:** re-render once. If it still fails, the slot stays empty and the failure is logged in the run. Never post something weak,
  and never fall back to the old card templates (retired Dec 30).
- **Not reviewed:** scheduled videos post only when marked approved in content/schedule.json.

## 8. Rhythm

- At least 2 days of videos stay rendered. When only 2 are left, the buffer makes 2 more.
- The bank holds 14 days of checked scripts. Under that, Claude is asked for a batch. Without Claude, rendering carries on from the bank, and
  it asks again on the next run (every 3 hours). Under 3 days, the owner gets an alert.
- Triggered posts (rounds, pool data, IRCC news, category changes, forecast updates) go out immediately from the template families in
  tools/triggered.py, which meet the same rules.

## Limits (read by the code)

```json
{"wpm_min": 150, "wpm_max": 170, "sync_ms": 150, "dead_air_s": 1.6, "lufs": -14, "true_peak_db": -1.0, "seconds_max": 180,
 "words_min": 80, "fact_phrases_min": 3, "empty_frame_share": 0.9, "hook_s": 2, "cast_by_s": 8, "turn_from_s": 14, "turn_to_s": 34}
```
