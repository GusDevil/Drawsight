# DrawSight's rulebook

**Rule 1, in the owner's words (Dec 30, 2026): "No half baked low effort content that doesn't meet our high standards and expectations."**
An empty slot is always better than a weak post. Every check below exists to enforce this. When in doubt, don't post.

**Rule 2, in the owner's words (Dec 30, 2026): "We never just skim through information or topic we provide detailed structure information integrated and packaged with our in our content and stories by the best storyteller to live ever."**
No topic is ever skimmed. Detailed, structured information is woven into the story: the story carries the facts, it never replaces them.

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
- **Not every post is a story** (owner, Dec 30: "not all of them have to have story driven content but that doesn't mean we stop making
  them, let's not force thing where they aren't welcome"). A data explainer, forecast or how-to (blueprint "format": data, forecast or
  howto) needs no example person and no turn, but keeps the hook, the plain meaning of every number, what to do with it, and every
  other rule here. Use a story where it fits naturally, never forced.
- **Duration zones** (owner, Dec 30: "let's strive to stay in our duration zones"): each slot has a zone (content/playbook.json
  slot_seconds: 9 AM 35 s, 12 PM 45, 1 PM 35, 6 PM 35, 8 PM 45, 9 PM 60). A script fits its zone (at most 15% over) by keeping one idea
  per video. A topic too big for one zone becomes numbered parts, never a skim.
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

- **Script fails** the checks or the review (section 10): Claude rewrites it with the misses named, at most twice. If it still fails, it is dropped and logged.
- **Render fails:** re-render once. If it still fails, the slot stays empty and the failure is logged in the run. Never post something weak,
  and never fall back to the old card templates (retired Dec 30).
- **Self-approval** (owner, Dec 30: "Yes, set it up"): a video posts when it passes three gates with no person in the loop
  (tools/gates.py): the scored script review, the render checks, and Claude's frame review of a frame grid. The verdict and every gate
  result are logged in private machine state ("approvals"). A failed video never posts, and its slot stays empty. A person may also
  approve a version in content/schedule.json. Without Claude, only bank scripts already reviewed when written can pass, on their
  render checks; a script that was never reviewed is not approved.
- **Posting picks it up:** every posting run reads the approvals, so a video approved mid-day posts at its slot's next run.

## 8. Rhythm

- At least 2 days of videos stay rendered. When only 2 are left, the buffer makes 2 more.
- The bank holds 14 days of checked scripts. Under that, Claude is asked for a batch. Without Claude, rendering carries on from the bank, and
  it asks again on the next run (every 3 hours). Under 3 days, the owner gets an alert.
- Triggered posts (rounds, pool data, IRCC news, category changes, forecast updates) go out immediately from the template families in
  tools/triggered.py, which meet the same rules.

## 9. Information and storytelling craft (owner, Dec 30: "no surprises when you aren't there")

Write every script the way an expert explainer team would: a producer who knows the audience, a researcher who checks every number,
and a writer who makes it feel like a friend explaining it over coffee. The checks in the next section score it before it can render.

**Information**
- State the one teaching goal in a sentence before writing ("After this, a viewer knows a nomination adds 600 CRS points and why
  nominee cutoffs look so high"). Every scene serves that goal, and anything that doesn't is cut.
- Carry the facts a viewer needs to understand or act, each from a verified fact with its source and date. Say why each fact matters
  to them ("so start your police certificates while you're still in the pool").
- Numbers get context: compared to what, and when ("688, the lowest score invited in the Dec 7 nominee round"). Never a bare number.
- No vague claims ("things are changing", "lots of people"), no filler, no rhetorical padding. If a fact is an estimate, it says so.

**Explainers: chapters and a straight line** (owner, Dec 30: "detailed and well structured, not jumping all around")
- Any explainer is told in numbered chapters whose titles stay on screen while that chapter runs ("2. Fill the form").
- Time runs one way. A countdown only counts down; a story never jumps back. Anything the payoff needs is set up early, never
  through a flashback.
- No unexplained jumps: each scene follows from the one before, and the viewer always knows where they are (chapter, day, step).
- Every fact answers three things: what it is, why it matters, and what to do. A list item that only names a thing is not enough.
- A process is shown step by step, in the order a person does it, with each step getting its own beat. The video ends on a recap
  of the steps that a viewer can screenshot.

**Structure** (the beats, in this order; a scene that earns no beat is cut)
1. Hook, 0-2 s: the viewer's problem or stakes, in their words ("This email gives you 60 days").
2. Relatable moment: an example person living it (tagged Example), with a feeling the viewer recognises.
3. Tension: what could go wrong, or what's confusing.
4. Clarity: the facts, in a logical order, each building on the last.
5. Twist or reveal (14-34 s): the thing most people miss, or the number that changes the picture.
6. Relief or takeaway: what the viewer now knows and can do.
7. One action, then the engagement ask, then the follow line tied to value.

**Story and conversation**
- Characters behave like real people: tired after a shift, refreshing a page at 1 AM, happy when it works. Their faces match the
  beat: joy uses raised brows and a smile, worry uses brows up in the middle.
- Lines sound like speech, not a document: short phrases, contractions, one idea at a time. Read it aloud. If you'd never say it to a
  friend, rewrite it.
- The narrator talks to one person ("your score", "you'd get"), never "everyone" or "viewers".
- Emotion follows the facts: no excitement over a rule that hurts people, no gloom over good news.
- Every layer serves the same beat at the same moment: the picture shows what the voice says as it says it, the caption lands on the
  word, the music drops for a crisis and lifts for the win, and the sound effects mark the beat, never compete with it.

**Worked examples**
- Good, "The 60-day clock" (8 PM, Dec 30): the hook is the email itself (stakes in 2 s); Aminata's joy is a real moment; tension
  comes from the documents list; clarity is each document in order; the reset is the police certificates, "the one that sinks people";
  the twist is that she asked months ago (IRCC's own tip); relief is "submitted, three days to spare"; then the fork (expiry or
  decline). Each fact is IRCC's, said fully, and every scene earns its beat.
- Good, "The 600-point letter" (9 AM, Dec 30): the hook is a number with stakes (+600); Rosa is a tired cook, and the letter turns her
  evening; the gauge shows 119 becoming 719 as it's said; clarity is why nominee cutoffs look high, with the last 3 nominee rounds and
  their dates; the takeaway is that it's a nominee round, not the bar for everyone; the estimate is labelled DrawSight's estimate.
- Bad, the rejected Dec 30 card previews (Dec 29, 10:24 PM, rejected by the owner): a title card on a plain background, text read
  out line by line, empty frames, no person, no tension, no twist, bare numbers without dates or context, and the same layout for
  every topic. They taught nothing a viewer would remember. Never make that.

## 10. Script review before render (automatic)

An independent Claude checker scores every script 1 to 5 on each of the 11 lines below and explains any score under 4. A script renders only
if every score is 4 or more and the total is 44 or more of 55. Below that, the writer rewrites it with the low scores named, at most
twice; after 2 failed rewrites the script is dropped, never rendered. Every score is logged with the run.
1. Teaching goal: one clear goal, and every scene serves it.
2. Facts: every claim verified, sourced and dated; nothing stretched.
3. Weight: the most useful facts, said fully, with why they matter and numbers in context.
4. Hook: the viewer's problem or stakes in the first 2 seconds.
5. Structure: the 7 beats in order, each scene earning its place.
6. Twist: a real reveal or turn between 14 and 34 seconds.
7. Story: real people, real moments, faces and emotion matching the facts.
8. Speech: sounds like a person talking to one person; no document phrasing.
9. Layers: picture, caption, voice, music and sound effects serve the same beat at the same moment.
10. Ending: one action, one engagement ask, one follow line tied to value; legal lines only where they apply.
11. Comprehension: could someone new to Express Entry follow it on one watch, never lost about where they are or why a fact matters?

## Limits (read by the code)

```json
{"wpm_min": 150, "wpm_max": 170, "sync_ms": 150, "dead_air_s": 1.6, "lufs": -14, "true_peak_db": -1.0, "seconds_max": 180,
 "words_min": 80, "fact_phrases_min": 3, "empty_frame_share": 0.9, "hook_s": 2, "cast_by_s": 8, "turn_from_s": 14, "turn_to_s": 34,
 "review_min_each": 4, "review_min_total": 44, "review_rewrites": 2}
```
