#!/usr/bin/env python3
"""gate.py - the last check before anything goes to YouTube. Python 3 stdlib + ffprobe/ffmpeg.

    python3 gate.py <run folder>            # PASS/FAIL table, exit 0 only if every hard check passes
    python3 gate.py <run folder> --json     # the same as JSON (for state.json)
    python3 gate.py <run folder> --record   # also write the result into <run>/state.json

A run folder is what /yt-autopilot builds:

    <run>/state.json           stage, settings, and the checks each skill recorded (below)
    <run>/package/metadata.json the upload metadata (yt-upload format)

Two kinds of checks:

  MEASURED here, from the files themselves:
    video       exists, H.264/HEVC/VP9/AV1, >= 720p, has audio, duration known
    loudness    integrated -14 LUFS +/- 1.5 and true peak <= -1 dBTP (YouTube normalises to -14)
    thumbnail   PNG/JPEG, <= 2 MB, 16:9, >= 1280 wide
    captions    every caption file present, SRT cues in order, last cue inside the video
    metadata    upload.py's validator: title/description limits, < >, tags, placeholders,
                chapters (first 0:00, >= 3, each >= 10 s), madeForKids stated
    chapters    the last chapter starts before the video ends

  RECORDED by the step that ran the tool, in state.json "checks" (gate fails if missing):
    hook        yt-script / virality hookscore.py verdict not WEAK
    humanized   humanizer pass done on script and description
    asr         Whisper check (lemo core/tts/asr_check.py, or edit/captions.py) passed on every line
    readcheck   on-screen text readable (lemo core/render/readcheck.mjs), for code-made films
    title_lint  yt-package title.py: no HARD failure on the title + thumbnail pairing
    facts       every number and claim in the script has a source in research/sources.md

A recorded check looks like {"pass": true, "detail": "..."} or {"skip": "reason"} (e.g. readcheck
for a talking-head edit). A skip is allowed only for checks listed as skippable below.
"""
import argparse, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-upload"))
try:
    import upload as U  # validator + image_size, one implementation
except ImportError:
    U = None

RECORDED = ["hook", "humanized", "asr", "readcheck", "title_lint", "facts"]
SKIPPABLE = {"readcheck", "asr"}          # talking-head edits have no code-made text; silent films no voice


def ff(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(args, 99, "", str(e))


def probe(path):
    r = ff(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path])
    if r.returncode:
        return None
    return json.loads(r.stdout)


def loudness(path):
    r = ff(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af",
            "ebur128=peak=true", "-f", "null", "-"])
    txt = r.stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", txt)
    tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", txt)
    if not i:
        return None, None
    peak = float(tp[-1]) if tp and tp[-1] != "-inf" else None
    return float(i[-1]), peak


def srt_cues(path):
    t = open(path, encoding="utf-8-sig", errors="replace").read()
    out = []
    for a, b in re.findall(r"(\d+:\d\d:\d\d[,.]\d+)\s*-->\s*(\d+:\d\d:\d\d[,.]\d+)", t):
        conv = lambda s: sum(float(x) * 60 ** i for i, x in enumerate(reversed(s.replace(",", ".").split(":"))))
        out.append((conv(a), conv(b)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args()

    run = os.path.abspath(a.run)
    state_p = os.path.join(run, "state.json")
    state = json.load(open(state_p, encoding="utf-8")) if os.path.isfile(state_p) else {}
    meta_p = os.path.join(run, "package", "metadata.json")
    res = []                                   # (name, ok, detail, hard)

    def add(name, ok, detail, hard=True):
        res.append({"check": name, "pass": bool(ok), "detail": detail, "hard": hard})

    have_ff = shutil.which("ffprobe") and shutil.which("ffmpeg")
    meta = None
    if not os.path.isfile(meta_p):
        add("metadata", False, f"missing {meta_p}")
    elif U is None:
        add("metadata", False, "yt-upload/upload.py not found next to this skill")
    else:
        meta = U.load_meta(meta_p)
        err, warn = U.validate(meta)
        add("metadata", not err, "; ".join(err) or ("ok" + (f" ({len(warn)} warning: " + "; ".join(warn) + ")" if warn else "")))
        if meta.get("privacyStatus", "private") == "public" and not meta.get("publishAt") \
                and not state.get("settings", {}).get("autopublish"):
            add("privacy", False, "privacyStatus is public but autopublish is off in settings: use private or a publishAt")

    dur = None
    if meta and meta.get("video"):
        vp = U.resolve(meta, meta["video"])
        if not os.path.isfile(vp):
            add("video", False, f"missing {vp}")
        elif not have_ff:
            add("video", False, "ffprobe/ffmpeg not installed: cannot measure", hard=True)
        else:
            info = probe(vp)
            if not info:
                add("video", False, "ffprobe could not read the file")
            else:
                vs = [s for s in info["streams"] if s.get("codec_type") == "video"]
                aus = [s for s in info["streams"] if s.get("codec_type") == "audio"]
                dur = float(info["format"].get("duration", 0) or 0)
                problems = []
                if not vs:
                    problems.append("no video stream")
                else:
                    v = vs[0]
                    if v.get("codec_name") not in ("h264", "hevc", "vp9", "av1"):
                        problems.append(f"codec {v.get('codec_name')}")
                    if min(int(v.get("width", 0)), int(v.get("height", 0))) < 720:
                        problems.append(f"{v.get('width')}x{v.get('height')} below 720p")
                if not aus:
                    problems.append("no audio stream")
                if dur <= 0:
                    problems.append("duration unknown")
                add("video", not problems, "; ".join(problems) or
                    f"{vs[0]['codec_name']} {vs[0]['width']}x{vs[0]['height']}, {dur:.1f}s")
                if aus:
                    li, tp = loudness(vp)
                    if li is None:
                        add("loudness", False, "could not measure")
                    else:
                        ok = abs(li + 14) <= 1.5 and (tp is None or tp <= -1.0)
                        add("loudness", ok, f"{li:.1f} LUFS, true peak {tp if tp is not None else '-inf'} dBTP"
                            + ("" if ok else " (target -14 LUFS, <= -1 dBTP: run lemo core/render/mux.sh or edit's finish step)"))

    if meta and meta.get("thumbnail"):
        tp_ = U.resolve(meta, meta["thumbnail"])
        if os.path.isfile(tp_):
            sz = U.image_size(tp_)
            ok = bool(sz) and sz[0] >= 1280 and abs(sz[0] / sz[1] - 16 / 9) <= 0.02 and os.path.getsize(tp_) <= 2 << 20
            add("thumbnail", ok, f"{sz[0]}x{sz[1]}, {os.path.getsize(tp_) / 1024:.0f} KB" if sz else "unreadable")
    elif meta:
        add("thumbnail", False, "no thumbnail: custom thumbnails are most of the click surface")

    for c in (meta or {}).get("captions", []):
        cp = U.resolve(meta, c.get("file", ""))
        if os.path.isfile(cp) and cp.lower().endswith(".srt"):
            cues = srt_cues(cp)
            order = all(a0 <= b0 for (a0, _), (b0, _) in zip(cues, cues[1:])) and all(x < y for x, y in cues)
            inside = not dur or not cues or cues[-1][1] <= dur + 0.5
            add(f"captions:{c.get('language')}", bool(cues) and order and inside,
                f"{len(cues)} cues" + ("" if order else ", out of order") + ("" if inside else ", runs past the video"))

    if meta and dur:
        stamps = re.findall(r"^\s*((?:\d+:)?\d{1,2}:\d\d)\s+\S", meta.get("description", ""), re.M)
        if stamps:
            last = sum(int(v) * 60 ** i for i, v in enumerate(reversed(stamps[-1].split(":"))))
            add("chapters", last <= dur - 10, f"last chapter at {stamps[-1]}, video {dur:.0f}s")

    checks = state.get("checks", {})
    for name in RECORDED:
        c = checks.get(name)
        if c is None:
            add(name, False, "not recorded in state.json: run the step's tool and record the result")
        elif "skip" in c:
            add(name, name in SKIPPABLE, f"skipped: {c['skip']}" + ("" if name in SKIPPABLE else " (not skippable)"))
        else:
            add(name, c.get("pass") is True, c.get("detail", ""))

    ok = all(r["pass"] for r in res if r["hard"])
    out = {"pass": ok, "results": res}
    if a.record:
        state.setdefault("checks", {})["gate"] = {"pass": ok, "detail": f"{sum(r['pass'] for r in res)}/{len(res)} checks"}
        state["gate_results"] = res
        with open(state_p, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1, ensure_ascii=False)
    if a.json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
    else:
        w = max(len(r["check"]) for r in res)
        for r in res:
            print(f"{'PASS' if r['pass'] else 'FAIL'}  {r['check']:<{w}}  {r['detail']}")
        print(f"\nGATE {'PASS: ready to upload' if ok else 'FAIL: fix the lines above, then run the gate again'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
