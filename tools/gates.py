#!/usr/bin/env python3
"""The machine's self-approval (owner, Dec 30, 2026: "Yes, set it up"). Every machine-made video passes three gates before it may post,
with no person in the loop; one that fails leaves its slot empty (content/rulebook.md, rule 1: an empty slot beats a weak post).

1. Script: the scored review against the rulebook (tools/claude_steps.py: BP_CHECK, review_ok), by a different Claude model than the
   writer. A bank blueprint passed it when it was written (its saved 'review'); a scheduled episode is reviewed here.
2. Render: tools/episode.py's checks on the finished file (rate, sync, weight, dead air, length, loudness, peak, clipping, empty frames,
   the listening check where its model downloads). A render that fails never reaches the cache, so it can't be approved.
3. Frames: Claude looks at a grid of frames, one per scene, against the rulebook's visual rules (faces covered, expressions that don't
   match, card-like scenes, overlapping text, empty frames).

Without Claude (no token, usage spent), gate 1 stands only on a review saved earlier, and gate 3 is recorded as not run: the render
checks still apply, and an episode that was never script-reviewed is not approved.
Approvals and every gate result live in private machine state 'approvals' (keyed by the video's render key), read by the posting runs.
"""
import json, os, subprocess, sys, tempfile, time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

FRAMES_PROMPT = ("You review one DrawSight Reel (an Express Entry explainer, animated, 1080x1920) from a grid of frames, one per scene, "
                 "against its rulebook's visual rules. Read the file grid.png. It fails if any frame shows: a caption or label covering a "
                 "character's face; text overlapping other text; a face whose expression contradicts the moment (anger or a scream where "
                 "the line is joyful); a card-like or mostly empty frame (a box of text on a flat background with nothing animated); text "
                 "cut off at the frame edge; a time shown in UTC. Answer only with JSON: {\"pass\": true or false, \"problems\": [\"frame "
                 "number: what\"]}.")


def store(data=None):
    import machine_state
    if not machine_state.available(): return {} if data is None else data
    try: return machine_state.state('approvals', data) or {}
    except Exception as e: print('Approvals store unreachable:', e); return {} if data is None else data


def approved(key, saved=None):
    """Whether the video with this render key passed every gate (the posting runs ask before they post)."""
    rec = (store() if saved is None else saved).get(key) or {}
    return rec.get('approved') is True


def frames_grid(mp4, scenes, out):
    """A grid of frames, one from each scene (60% in), numbered, for the frame review."""
    from PIL import Image, ImageDraw
    ts = [v['start'] + (v['end'] - v['start']) * 0.6 for v in scenes.values()][:12]
    ims = []
    with tempfile.TemporaryDirectory() as d:
        for i, t in enumerate(ts):
            f = Path(d) / f'{i}.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', str(mp4), '-frames:v', '1', str(f)], check=True)
            im = Image.open(f).convert('RGB').resize((270, 480)); ImageDraw.Draw(im).text((8, 8), str(i + 1), fill=(255, 0, 0)); ims.append(im)
    cols = 6; g = Image.new('RGB', (270 * cols, 480 * ((len(ims) + cols - 1) // cols)))
    for i, im in enumerate(ims): g.paste(im, ((i % cols) * 270, (i // cols) * 480))
    g.save(out)


def ask_frames(grid):
    """Claude's frame review of grid.png (Claude Code headless, Read only, in an empty folder holding just the grid)."""
    import writer
    if not os.environ.get('CLAUDE_CODE_OAUTH_TOKEN'): raise writer.Skip('no CLAUDE_CODE_OAUTH_TOKEN')
    with tempfile.TemporaryDirectory() as cwd:
        Path(cwd, 'grid.png').write_bytes(Path(grid).read_bytes())
        cmd = [writer.CLAUDE, '-p', '--model', os.environ.get('CLAUDE_CHECKER_MODEL') or 'default', '--output-format', 'json',
               '--system-prompt', FRAMES_PROMPT, '--tools', 'Read', '--allowedTools', 'Read', '--strict-mcp-config', '--disable-slash-commands',
               '--permission-mode', 'dontAsk', '--max-turns', '3', '--no-session-persistence', '--settings', '{"disableAllHooks": true}']
        env = {k: v for k, v in os.environ.items() if k not in ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN')}
        try: r = subprocess.run(cmd, input='Review grid.png.', capture_output=True, text=True, timeout=300, cwd=cwd, env=env)
        except (subprocess.TimeoutExpired, OSError) as e: raise writer.Skip(f'frame review did not run: {type(e).__name__}') from None
    try: out = json.loads(r.stdout)
    except ValueError: raise writer.Skip('frame review gave no readable answer') from None
    if not isinstance(out, dict) or out.get('is_error') or r.returncode: raise writer.Skip(f"frame review: {str(out)[:200]}")
    return writer.parse_json(out.get('result') or '')


def ask_script(spec):
    """The scored script review of a scheduled episode (its spoken lines, caption, legal lines and the verified facts it rests on)."""
    import writer
    from claude_steps import BP_CHECK
    import blueprint
    facts = json.loads((Path(__file__).resolve().parent.parent / 'content/facts.json').read_text())
    msg = json.dumps({'blueprint': spec, 'verified facts': {k: v['says'] for k, v in facts.items()}, 'rulebook': blueprint.STANDARD}, ensure_ascii=False)
    return writer.parse_json(writer.ask(os.environ.get('CLAUDE_CHECKER_MODEL') or writer.CHECKER_MODEL, BP_CHECK, msg))


def review(key, mp4, props, spec=None, saved_review=None, title=''):
    """Run the gates on a finished, render-checked video (gate 2 passed when this is called) and record the verdict. Never raises."""
    import writer
    from claude_steps import review_ok
    log = {'title': title, 'at': datetime.now().astimezone().isoformat(timespec='minutes'), 'render': props.get('qa') or 'passed'}
    claude = True
    try:   # gate 1
        if saved_review and saved_review.get('template'):   # a template family Ian approved (content/approvals.json), quoted
            log['script'] = {'template': saved_review}; ok1 = True
        else:
            verdict = {'pass': True, 'scores': saved_review} if saved_review else ask_script(spec)
            log['script'] = verdict; ok1 = review_ok(verdict)
    except writer.Skip as e:
        log['script'] = f'not run: {e}'; ok1, claude = False, False
    except Exception as e:
        log['script'] = f'error: {type(e).__name__}: {str(e)[:160]}'; ok1 = False
    ok3 = False
    try:   # gate 3
        with tempfile.TemporaryDirectory() as d:
            g = Path(d) / 'grid.png'; frames_grid(mp4, props['scenes'], g)
            v = ask_frames(g); log['frames'] = v; ok3 = isinstance(v, dict) and v.get('pass') is True
    except writer.Skip as e:
        log['frames'] = f'not run: {e}'; claude = False
        ok3 = bool(saved_review)   # no Claude: a bank script reviewed earlier still posts on its render checks (owner's rule via the coordinator)
    except Exception as e:
        log['frames'] = f'error: {type(e).__name__}: {str(e)[:160]}'
    log['approved'] = bool(ok1 and ok3)
    saved = store(); saved[key] = log
    store(dict(sorted(saved.items(), key=lambda kv: kv[1].get('at', ''))[-300:]))
    print('Gates', key, title, json.dumps({k: (v if k != 'render' else '…') for k, v in log.items()})[:900])
    return log['approved']


def gate(key, out, props, title, spec=None, saved_review=None):
    """For a video maker: the recorded verdict if there is one, else the gates now. ValueError unless it's approved."""
    rec = store().get(key)
    if rec is None:
        if not out.is_file(): raise ValueError(f'{title}: not rendered')
        ok = review(key, out, props or json.loads(out.with_suffix('.props.json').read_text()), spec, saved_review, title)
    else:
        ok = rec.get('approved') is True
    if not ok: raise ValueError(f'{title}: not approved by the gates (slot stays empty)')
