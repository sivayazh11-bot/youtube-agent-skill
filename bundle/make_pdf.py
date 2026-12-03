#!/usr/bin/env python3
"""Build the YouTube Autopilot skillset guide PDF.  python3 bundle/make_pdf.py [out.pdf]  (needs reportlab)"""
import sys, os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table,
                                TableStyle, PageBreak, KeepTogether, Flowable, Preformatted)

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "dist",
                                                         "youtube-autopilot-skillset-guide.pdf")
DJ = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("Sans", DJ + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Bold", DJ + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Mono", DJ + "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold")

INK = colors.HexColor("#1b1d22"); MUTED = colors.HexColor("#5d6370"); RED = colors.HexColor("#d7261e")
LINE = colors.HexColor("#dfe2e7"); TINT = colors.HexColor("#f4f5f7"); NEW = colors.HexColor("#fff1ee")

S = {
    "h1": ParagraphStyle("h1", fontName="Sans-Bold", fontSize=26, leading=31, textColor=INK, spaceAfter=6),
    "sub": ParagraphStyle("sub", fontName="Sans", fontSize=12.5, leading=18, textColor=MUTED, spaceAfter=14),
    "h2": ParagraphStyle("h2", fontName="Sans-Bold", fontSize=15, leading=20, textColor=INK, spaceBefore=12, spaceAfter=6),
    "h3": ParagraphStyle("h3", fontName="Sans-Bold", fontSize=11, leading=15, textColor=INK, spaceBefore=8, spaceAfter=3),
    "p": ParagraphStyle("p", fontName="Sans", fontSize=9.5, leading=14, textColor=INK, spaceAfter=5),
    "cell": ParagraphStyle("cell", fontName="Sans", fontSize=8.3, leading=11.2, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="Sans-Bold", fontSize=8.3, leading=11.2, textColor=INK),
    "th": ParagraphStyle("th", fontName="Sans-Bold", fontSize=8.3, leading=11, textColor=colors.white),
    "li": ParagraphStyle("li", fontName="Sans", fontSize=9.5, leading=14, textColor=INK, leftIndent=12,
                         bulletIndent=2, spaceAfter=2),
    "code": ParagraphStyle("code", fontName="Mono", fontSize=7.8, leading=10.5, textColor=INK,
                           backColor=TINT, borderPadding=6, leftIndent=6, rightIndent=6, spaceBefore=4, spaceAfter=8),
}
P = lambda t, s="p": Paragraph(t, S[s])
def bullets(items): return [Paragraph(i, S["li"], bulletText="•") for i in items]
def code(t): return Preformatted(t.strip("\n"), S["code"])


def table(rows, widths, header=True, highlight=()):
    data = []
    for i, r in enumerate(rows):
        st = "th" if header and i == 0 else "cell"
        data.append([Paragraph(c, S["cellb"] if (j == 0 and st == "cell") else S[st]) for j, c in enumerate(r)])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), INK)]
    for i in highlight:
        style += [("BACKGROUND", (0, i), (-1, i), NEW)]
    t.setStyle(TableStyle(style))
    return t


class Flow(Flowable):
    """The pipeline as a row of connected stage boxes, two lines."""
    STAGES = [("Idea", "virality"), ("Research", "sources.md"), ("Script", "yt-script"),
              ("Humanize", "humanizer"), ("Voice", "Kokoro + Whisper"), ("Visuals", "lemo-opuscar"),
              ("Package", "yt-package/seo"), ("Gate", "gate.py"), ("Upload", "yt-upload"),
              ("After", "retention/shorts")]

    def __init__(self, width):
        super().__init__(); self.width = width; self.height = 118

    def draw(self):
        c = self.canv; per = 5; gap = 9
        bw = (self.width - gap * (per - 1)) / per; bh = 40
        for i, (name, tool) in enumerate(self.STAGES):
            row, col = divmod(i, per)
            x = col * (bw + gap); y = self.height - 10 - bh - row * (bh + 26)
            fill = RED if name in ("Gate", "Upload") else (colors.HexColor("#2b2f38") if name == "Visuals" else TINT)
            c.setFillColor(fill); c.setStrokeColor(LINE); c.roundRect(x, y, bw, bh, 5, fill=1, stroke=0)
            dark = fill != TINT
            c.setFillColor(colors.white if dark else MUTED); c.setFont("Sans", 6.8)
            c.drawString(x + 7, y + bh - 12, f"{i + 1:02d}")
            c.setFillColor(colors.white if dark else INK); c.setFont("Sans-Bold", 9.5)
            c.drawString(x + 7, y + 15, name)
            c.setFont("Sans", 6.9); c.setFillColor(colors.white if dark else MUTED)
            c.drawString(x + 7, y + 5.5, tool)
            if col < per - 1:
                c.setStrokeColor(MUTED); c.setLineWidth(0.8)
                c.line(x + bw + 1.5, y + bh / 2, x + bw + gap - 2, y + bh / 2)
        # wrap arrow from end of row 1 to start of row 2
        y1 = self.height - 10 - bh; y2 = y1 - 26
        c.setStrokeColor(MUTED); c.setDash(2, 2)
        c.line(self.width - bw / 2, y1 - 1, self.width - bw / 2, y1 - 13)
        c.line(self.width - bw / 2, y1 - 13, bw / 2, y1 - 13)
        c.line(bw / 2, y1 - 13, bw / 2, y2 + 1); c.setDash()


def on_page(c, doc):
    c.saveState()
    c.setFillColor(RED); c.rect(0, A4[1] - 5, A4[0], 5, fill=1, stroke=0)
    c.setFont("Sans", 7.5); c.setFillColor(MUTED)
    c.drawString(18 * mm, 11 * mm, "YouTube Autopilot skillset · guide")
    c.drawRightString(A4[0] - 18 * mm, 11 * mm, str(doc.page))
    c.restoreState()


def build():
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
                          bottomMargin=18 * mm, title="YouTube Autopilot skillset",
                          author="YouTube Autopilot skillset", subject="Idea to YouTube upload with Claude skills")
    W = A4[0] - 36 * mm
    doc.addPageTemplates([PageTemplate(frames=[Frame(18 * mm, 18 * mm, W, A4[1] - 36 * mm, id="f")], onPage=on_page)])
    st = []

    st += [Spacer(1, 6), P("YouTube Autopilot skillset", "h1"),
           P("From an idea to a video uploaded on your channel, with one command: <b>/yt-autopilot</b>. "
             "About 50 skills across seven repositories were reviewed; the best one for each stage was kept. "
             "17 skills, three of them new.", "sub"),
           Flow(W), Spacer(1, 8),
           P("The run never stops between stages. It stops when a check fails three times or a setting is "
             "missing. Nothing uploads until the gate passes, and uploads are private or scheduled unless you "
             "switch on autopublish.")]

    st += [P("The best skill in each stage", "h2")]
    rows = [["Stage", "Skill (source)", "Why it was picked"],
            ["Orchestration", "<b>yt-autopilot</b> (new)", "Runs every stage in order, keeps state.json so a crashed run resumes, records every check, blocks upload behind gate.py."],
            ["Idea", "<b>virality</b> (master-skills)", "Ranks posts by how far each beat its creator's own median, not raw views. Superset of yt-viral, with a collector for pasted lists, CSV and yt-dlp JSON."],
            ["Calendar", "<b>yt-plan</b> (youtube-agent)", "A week that fits the hours you have: one anchor, one cheap one, three Shorts."],
            ["Script", "<b>yt-script</b> + virality hookscore.py", "Long-form retention beats. Hooks scored by the 26-formula panel calibrated on 74 real hooks (AUC 0.83 good vs bad)."],
            ["Humanize", "<b>humanizer</b> v4 + humanize.py", "The most complete AI-tell rewrite guide, plus a mechanical pass for invisible characters and em dashes."],
            ["Voice", "<b>lemo-opuscar</b> tts.py / tts_zh.py", "Kokoro offline or edge-tts; one file and one measured duration per line, so pictures time to the voice."],
            ["Voice check", "<b>Whisper</b> (lemo asr_check.py)", "Every line transcribed and compared word for word; numbers compared by value. Writes word timestamps for captions."],
            ["Visuals", "<b>lemo-opuscar</b>", "99 film styles made entirely in code. Treatment first, readability check on every on-screen text, master at -14 LUFS."],
            ["Edit (own footage)", "<b>edit</b> (master-skills)", "Cuts dead space, fillers and retakes at word boundaries; faster-whisper captions in the safe zone; audio finish."],
            ["Title + thumbnail", "<b>yt-package</b>", "Lints the title and thumbnail as one pairing: truncation at 40/60 chars, duplicated words, vagueness."],
            ["Description", "<b>yt-seo</b>", "The description, the tags worth having, and the three queries the video should win."],
            ["Chapters", "<b>yt-chapters</b>", "From the transcript, validated against YouTube's rules (0:00 first, 3+, each 10 s+)."],
            ["Quality gate", "<b>gate.py</b> (new)", "Measures the file itself and refuses upload on any failed check (below)."],
            ["Upload", "<b>yt-upload</b> (new)", "YouTube Data API v3 with your own OAuth: resumable upload, thumbnail, captions, playlist, scheduled publish."],
            ["Token saving", "<b>token-saver</b> (new)", "Sets up graphify: Claude queries a code graph instead of reading whole files. Measured 50-97% fewer tokens per question."],
            ["After publish", "<b>yt-retention, yt-shorts, yt-comment, yt-audit</b>", "Where viewers left and why, Shorts cut from the video, comment replies, one channel fix."]]
    st += [table(rows, [27 * mm, 45 * mm, W - 72 * mm], highlight=(1, 13, 14, 15))]
    st += [P("Rows tinted red are new in this pack. yt-edit ships too, only because yt-chapters uses its transcript parser.", "cell")]

    st += [P("The quality gate", "h2"),
           P("<b>gate.py</b> runs after packaging. Every line must pass before yt-upload runs. A failed check is fixed "
             "(rewrite, re-voice, re-render, re-mux), never waived.")]
    rows = [["Check", "How", "Pass when"],
            ["metadata", "measured", "Title 1-100 chars, description under 5000 bytes, no &lt; or &gt;, tags under 500 chars, no {{placeholder}}, madeForKids stated"],
            ["video", "ffprobe", "H.264, HEVC, VP9 or AV1; at least 720p; has an audio stream"],
            ["loudness", "ffmpeg ebur128", "-14 LUFS ±1.5, true peak at or under -1 dBTP"],
            ["thumbnail", "file header", "PNG or JPEG, at least 1280 wide, 16:9, under 2 MB"],
            ["captions", "SRT parse", "Cues in order and inside the video"],
            ["chapters", "measured", "0:00 first, 3 or more, each 10 s or longer, last one before the end"],
            ["hook", "recorded", "hookscore verdict is not WEAK"],
            ["humanized", "recorded", "humanizer pass done on script and description"],
            ["asr", "recorded", "Whisper heard every narration line as written"],
            ["readcheck", "recorded", "Every on-screen text stays long enough to read (skip for own footage)"],
            ["title_lint", "recorded", "No hard failure on the title and thumbnail pairing"],
            ["facts", "recorded", "Every number and claim has a source in research/sources.md"],
            ["privacy", "measured", "Not public-on-upload unless autopublish is on"]]
    st += [table(rows, [24 * mm, 26 * mm, W - 50 * mm])]
    st += [P("Tested: a synthetic run with quiet audio failed on loudness (-41.8 LUFS); after normalising it passed 12 of 12.", "cell")]

    st += [P("Install", "h2"),
           code("""
unzip youtube-autopilot-skillset.zip
cd youtube-autopilot-skillset
sh install.sh                 # ~/.claude/skills  (or: sh install.sh project)
"""),
           P("Needs Python 3, Node 22+, ffmpeg and git. On first use the Lemo-Opuscar skill downloads its style "
             "library; <b>setup.sh deps voice</b> adds Kokoro and faster-whisper (the Whisper check).")]

    st += [P("Set up once", "h2")]
    st += bullets([
        "<b>Voice:</b> fill <b>~/.claude/youtube/voice.md</b>, or give Claude three of your videos and say “write my voice.md”.",
        "<b>Channel settings:</b> fill <b>~/.claude/youtube/autopilot.json</b>: niche, audience, film style, voice, publish slots, autopublish.",
        "<b>YouTube sign-in</b> (about 10 minutes): Google Cloud Console → new project → enable YouTube Data API v3 → "
        "OAuth consent screen (add yourself as test user) → OAuth client ID, type Desktop app → save JSON to "
        "<b>~/.config/yt-upload/client_secret.json</b> → run <b>python3 upload.py auth</b>.",
    ])

    st += [P("Run it", "h2"),
           code("""
/yt-autopilot next video                         # picks the idea from your niche's outliers
/yt-autopilot make a video about fridge hum      # your topic
/loop 7d /yt-autopilot next video                # weekly, on your own machine
"""),
           P("Each run writes one folder you can open, resume or hand to someone:"),
           code("""
autopilot/2026-12-08-why-fridges-hum/
  state.json        stage, settings, every check, upload record
  idea/             candidates.json, outliers.md, pick.md (credits the winners studied)
  research/         notes.md, sources.md
  script/           script.md, hookscore.txt, narration.json
  film/             Lemo-Opuscar project: TREATMENT.md, voices/, out/final.mp4, .srt
  package/          metadata.json, thumb.jpg, title-lint.txt, upload.json
""")]

    st += [P("autopilot.json", "h3"), code("""
{ "niche": "home appliances explained", "audience": "renters 25-40, not handy",
  "language": "en", "format": "film", "style": "exploded-teardown",
  "voice": "af_bella", "length_s": [90, 240], "cadence": "weekly",
  "publish_slots": ["Tue 15:00 America/New_York"], "autopublish": false,
  "categoryId": "27", "madeForKids": false, "review_before_upload": false }
""")]
    st += bullets([
        "<b>format</b>: <b>film</b> (made in code, no camera, the default), <b>talking-head</b> (drop raw footage in the run folder), or <b>shorts</b> (9:16).",
        "<b>style</b>: any Lemo-Opuscar style slug. Styles marked ✦ need an image generator of your own.",
        "<b>review_before_upload: true</b> pauses once after the gate so you see title, thumbnail and the gate table.",
    ])

    st += [P("Limits worth knowing", "h2")]
    st += bullets([
        "Google locks uploads from an unaudited API project to <b>private</b>. Flip them public in YouTube Studio, or apply for the YouTube API audit.",
        "The default API quota (10,000 units a day) covers about six uploads.",
        "Custom thumbnails need a phone-verified channel.",
        "A film run takes roughly 30-90 minutes of machine time; Lemo renders need Node, ffmpeg and a headless browser on the machine running it.",
        "hookscore is a heuristic: it catches bad hooks well, and cannot tell your hits from your misses. No tool here predicts views.",
        "Scheduled runs need the YouTube token on the machine that runs them. Cloud sessions without it stop at the gate.",
    ])

    st += [P("Left out, and why", "h2")]
    rows = [["Skill", "Reason"],
            ["yt-viral", "Superseded by virality (same scoring, better collection)"],
            ["build, replica-* (11)", "Building apps and websites, not videos"],
            ["founder-* (11), whale sales skills (11)", "Business and sales testing; not part of making or shipping a video"]]
    st += [table(rows, [55 * mm, W - 55 * mm])]
    st += [Spacer(1, 6), P("Licences: youtube-agent-skill, master-skills, humanizer and the new skills are MIT. Lemo-Opuscar code "
                           "is MIT and its docs CC BY-NC 4.0; the skill fetches its library from its own repository.", "cell")]
    doc.build(st)
    print("✓", os.path.abspath(OUT))


if __name__ == "__main__":
    build()
