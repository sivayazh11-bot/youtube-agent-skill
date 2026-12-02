#!/usr/bin/env python3
"""upload.py - upload a finished video to YouTube with the Data API v3, your own OAuth client.

Python 3 standard library only. Nothing leaves your machine except the calls to Google.

    python3 upload.py auth   --client client_secret.json            # once: sign in, saves a token
    python3 upload.py check  metadata.json                          # validate metadata, no network
    python3 upload.py upload metadata.json [--dry-run]              # video + thumbnail + captions + playlist
    python3 upload.py status VIDEO_ID                               # processing / privacy state

metadata.json (paths are relative to the metadata file):

    {
      "video": "../film/out/final.mp4",
      "thumbnail": "thumb.jpg",                    # optional, JPEG/PNG, <= 2 MB, 1280x720 ideal
      "captions": [{"file": "../film/out/film.srt", "language": "en", "name": "English"}],
      "title": "...",                              # <= 100 chars, no < or >
      "description": "...",                        # <= 5000 bytes, no < or >
      "tags": ["...", "..."],                      # <= 500 chars in total
      "categoryId": "27",                          # 27 Education, 28 Science & Tech, 22 People & Blogs, 24 Entertainment
      "defaultLanguage": "en",
      "privacyStatus": "private",                  # private | unlisted | public
      "publishAt": "2026-12-05T15:00:00Z",         # optional; scheduled publish, forces privacyStatus=private until then
      "madeForKids": false,
      "containsSyntheticMedia": false,             # true when realistic altered/synthetic content must be disclosed
      "playlistId": "PL..."                        # optional
    }

Token: ~/.config/yt-upload/token.json (chmod 600), or --token. Client: --client or
~/.config/yt-upload/client_secret.json. Scopes: youtube.upload (video, thumbnail) and
youtube.force-ssl (captions, playlist).

Exit codes: 0 done; 1 API/network failure; 2 bad input (metadata, files); 3 not signed in.
"""
import argparse, base64, hashlib, http.server, json, os, re, secrets, socket, struct, sys, time
import urllib.error, urllib.parse, urllib.request, webbrowser

CONF = os.path.expanduser(os.environ.get("YT_UPLOAD_HOME", "~/.config/yt-upload"))
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3"
CHUNK = 8 * 1024 * 1024
RETRY_STATUS = {500, 502, 503, 504}
VIDEO_EXT = {".mp4": "video/mp4", ".mov": "video/quicktime", ".mkv": "video/x-matroska",
             ".webm": "video/webm", ".avi": "video/x-msvideo"}


def die(code, msg):
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------- metadata

def image_size(path):
    """(w, h) of a PNG or JPEG from its header, or None."""
    with open(path, "rb") as f:
        head = f.read(26)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", head[16:24])
        if head[:2] != b"\xff\xd8":
            return None
        f.seek(2)
        while True:
            b = f.read(1)
            while b and b != b"\xff":
                b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            if not b:
                return None
            marker = b[0]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                continue
            seg = f.read(2)
            if len(seg) < 2:
                return None
            ln = struct.unpack(">H", seg)[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                data = f.read(5)
                h, w = struct.unpack(">HH", data[1:5])
                return w, h
            f.seek(ln - 2, 1)


def load_meta(path):
    try:
        with open(path, encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        die(2, f"cannot read {path}: {e}")
    meta["_base"] = os.path.dirname(os.path.abspath(path))
    return meta


def resolve(meta, p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(meta["_base"], p))


def validate(meta):
    """Return (errors, warnings). Errors stop an upload."""
    err, warn = [], []
    title = meta.get("title", "")
    desc = meta.get("description", "")
    if not title.strip():
        err.append("title is empty")
    if len(title) > 100:
        err.append(f"title is {len(title)} chars (YouTube max 100)")
    elif len(title) > 60:
        warn.append(f"title is {len(title)} chars: truncated in desktop search after ~60")
    for name, val in (("title", title), ("description", desc)):
        if re.search(r"[<>]", val):
            err.append(f"{name} contains < or > (YouTube rejects them)")
    if len(desc.encode("utf-8")) > 5000:
        err.append(f"description is {len(desc.encode('utf-8'))} bytes (max 5000)")
    if re.search(r"\{\{.*?\}\}", title + desc):
        err.append("unfilled {{placeholder}} in title or description")
    tags = meta.get("tags", [])
    if not isinstance(tags, list):
        err.append("tags must be a list")
    else:
        total = sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)
        if total > 500:
            err.append(f"tags total {total} chars (max 500)")
    priv = meta.get("privacyStatus", "private")
    if priv not in ("private", "unlisted", "public"):
        err.append(f"privacyStatus '{priv}' is not private, unlisted or public")
    pa = meta.get("publishAt")
    if pa:
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)", pa):
            err.append(f"publishAt '{pa}' is not ISO 8601 with a time zone (e.g. 2026-12-05T15:00:00Z)")
        if priv != "private":
            warn.append("publishAt set: privacyStatus will be sent as private (YouTube requires it)")
    if "madeForKids" not in meta:
        err.append("madeForKids must be stated (true or false); YouTube requires the declaration")
    if not str(meta.get("categoryId", "")).isdigit():
        warn.append("categoryId missing: defaulting to 22 (People & Blogs)")
    # chapters in the description: first at 0:00, >= 3, each >= 10 s
    stamps = re.findall(r"^\s*((?:\d+:)?\d{1,2}:\d\d)\s+\S", desc, re.M)
    if stamps:
        secs = []
        for s in stamps:
            parts = [int(x) for x in s.split(":")]
            secs.append(sum(v * 60 ** i for i, v in enumerate(reversed(parts))))
        if secs[0] != 0:
            err.append("chapters: the first timestamp must be 0:00")
        if len(secs) < 3:
            err.append("chapters: need at least 3 timestamps")
        if any(b - a < 10 for a, b in zip(secs, secs[1:])):
            err.append("chapters: every chapter must be at least 10 seconds")
    # files
    v = meta.get("video")
    if not v:
        err.append("video path missing")
    else:
        vp = resolve(meta, v)
        if not os.path.isfile(vp):
            err.append(f"video not found: {vp}")
        elif os.path.splitext(vp)[1].lower() not in VIDEO_EXT:
            warn.append(f"unusual video extension: {vp}")
    t = meta.get("thumbnail")
    if t:
        tp = resolve(meta, t)
        if not os.path.isfile(tp):
            err.append(f"thumbnail not found: {tp}")
        else:
            if os.path.getsize(tp) > 2 * 1024 * 1024:
                err.append("thumbnail over 2 MB")
            sz = image_size(tp)
            if not sz:
                err.append("thumbnail is not a PNG or JPEG")
            elif sz[0] < 640 or abs(sz[0] / sz[1] - 16 / 9) > 0.02:
                warn.append(f"thumbnail is {sz[0]}x{sz[1]}: 1280x720 (16:9) recommended")
    for c in meta.get("captions", []):
        cp = resolve(meta, c.get("file", ""))
        if not os.path.isfile(cp):
            err.append(f"captions not found: {cp}")
        if not c.get("language"):
            err.append(f"captions {c.get('file')}: language missing")
    return err, warn


# ---------------------------------------------------------------- OAuth

def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def client_info(path):
    try:
        data = read_json(path)
    except OSError:
        die(3, f"no OAuth client at {path}. Create a Desktop OAuth client in Google Cloud Console "
               "(YouTube Data API v3 enabled) and pass --client client_secret.json")
    c = data.get("installed") or data.get("web") or data
    if "client_id" not in c:
        die(2, f"{path} has no client_id")
    return c["client_id"], c.get("client_secret", "")


def post_form(url, fields):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        die(3, f"token request failed ({e.code}): {e.read().decode(errors='replace')[:300]}")


def save_token(path, tok):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(tok, f, indent=1)


def cmd_auth(a):
    cid, csec = client_info(a.client)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    if a.headless:
        redirect = "http://127.0.0.1:1"
    else:
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        redirect = f"http://127.0.0.1:{port}"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})
    got = {}
    if a.headless:
        print("Open this URL in any browser, sign in, then paste the full address the browser "
              "ends on (it will fail to load; that is expected):\n\n" + url + "\n")
        back = input("redirected URL: ").strip()
        got = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(back).query))
    else:
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                got.update(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
                self.send_response(200); self.send_header("Content-Type", "text/plain"); self.end_headers()
                self.wfile.write(b"Signed in. You can close this tab.")
            def log_message(self, *_):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", port), H)
        print("Opening the Google sign-in page. If it does not open, visit:\n" + url)
        webbrowser.open(url)
        srv.timeout = 300
        while "code" not in got and "error" not in got:
            srv.handle_request()
        srv.server_close()
    if got.get("state") != state:
        die(3, "OAuth state mismatch; start again")
    if "code" not in got:
        die(3, f"sign-in failed: {got.get('error', 'no code returned')}")
    tok = post_form(TOKEN_URL, {"client_id": cid, "client_secret": csec, "code": got["code"],
                                "code_verifier": verifier, "grant_type": "authorization_code",
                                "redirect_uri": redirect})
    tok["obtained"] = int(time.time())
    tok["client_file"] = os.path.abspath(a.client)
    save_token(a.token, tok)
    print(f"✓ signed in; token saved to {a.token}")


def access_token(a):
    try:
        tok = read_json(a.token)
    except OSError:
        die(3, f"not signed in (no {a.token}). Run: python3 upload.py auth --client client_secret.json")
    if tok.get("obtained", 0) + tok.get("expires_in", 0) - 120 > time.time():
        return tok["access_token"]
    if "refresh_token" not in tok:
        die(3, "token expired and has no refresh_token; run auth again")
    cid, csec = client_info(tok.get("client_file") or a.client)
    new = post_form(TOKEN_URL, {"client_id": cid, "client_secret": csec,
                                "refresh_token": tok["refresh_token"], "grant_type": "refresh_token"})
    tok.update(new); tok["obtained"] = int(time.time())
    save_token(a.token, tok)
    return tok["access_token"]


# ---------------------------------------------------------------- HTTP

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):   # 308 "Resume Incomplete" is not a redirect here
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def call(method, url, token, body=None, headers=None, tries=5, fatal=True):
    """JSON/bytes request with retries on 5xx and network errors. Returns (status, headers, data).
    fatal=False returns (None, None, error) instead of exiting after the last try."""
    h = {"Authorization": f"Bearer {token}"}
    h.update(headers or {})
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode(); h.setdefault("Content-Type", "application/json; charset=UTF-8")
    for i in range(tries):
        req = urllib.request.Request(url, data=body, method=method, headers=h)
        try:
            with _OPENER.open(req, timeout=300) as r:
                raw = r.read()
                return r.status, r.headers, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
        except urllib.error.HTTPError as e:
            raw = e.read()
            if e.code == 308:
                return 308, e.headers, raw
            if e.code in RETRY_STATUS and i < tries - 1:
                time.sleep(2 ** i + secrets.randbelow(1000) / 1000); continue
            if not fatal and e.code in RETRY_STATUS:
                return None, None, e
            msg = raw.decode(errors="replace")[:600]
            hint = ""
            if e.code == 403 and "quota" in msg.lower():
                hint = " (daily API quota used up: an upload costs ~1600 units of the default 10000)"
            elif e.code == 403 and "forbidden" in msg.lower():
                hint = " (check the channel is verified for long videos / custom thumbnails)"
            die(1, f"{method} {url.split('?')[0]} -> HTTP {e.code}{hint}: {msg}")
        except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
            if i < tries - 1:
                time.sleep(2 ** i); continue
            if not fatal:
                return None, None, e
            die(1, f"network error: {e}")


def resumable_upload(token, path, meta_body):
    size = os.path.getsize(path)
    ctype = VIDEO_EXT.get(os.path.splitext(path)[1].lower(), "video/*")
    url = (f"{UPLOAD_API}/videos?uploadType=resumable&part=snippet,status"
           f"&notifySubscribers={'true' if meta_body.pop('_notify', True) else 'false'}")
    st, hd, _ = call("POST", url, token, meta_body,
                     {"X-Upload-Content-Length": str(size), "X-Upload-Content-Type": ctype})
    session = hd.get("Location")
    if not session:
        die(1, "YouTube did not return an upload session URL")
    sent, failures = 0, 0
    with open(path, "rb") as f:
        while True:
            f.seek(sent)
            chunk = f.read(CHUNK)
            end = sent + len(chunk) - 1
            st, hd, data = call("PUT", session, token, chunk,
                                {"Content-Type": ctype, "Content-Range": f"bytes {sent}-{end}/{size}"},
                                tries=1, fatal=False)
            if st is None:                      # interrupted: ask the session how much it has
                failures += 1
                if failures > 8:
                    die(1, f"upload kept failing: {data}")
                time.sleep(min(60, 2 ** failures))
                st, hd, data = call("PUT", session, token, b"", {"Content-Range": f"bytes */{size}"})
            if st in (200, 201):
                print(f"\r  uploaded {size / 1e6:.1f} MB / {size / 1e6:.1f} MB   ")
                return data
            rng = hd.get("Range")
            sent = int(rng.split("-")[1]) + 1 if rng else 0
            print(f"\r  uploaded {sent / 1e6:.1f} MB / {size / 1e6:.1f} MB", end="", flush=True)


def multipart(meta, payload, ctype):
    b = "yt" + secrets.token_hex(12)
    body = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
            f"--{b}\r\nContent-Type: {ctype}\r\n\r\n").encode() + payload + f"\r\n--{b}--\r\n".encode()
    return body, f"multipart/related; boundary={b}"


# ---------------------------------------------------------------- commands

def cmd_check(a):
    meta = load_meta(a.metadata)
    err, warn = validate(meta)
    for w in warn:
        print(f"! {w}")
    for e in err:
        print(f"✗ {e}")
    if err:
        sys.exit(2)
    print("✓ metadata OK")


def cmd_upload(a):
    meta = load_meta(a.metadata)
    err, warn = validate(meta)
    for w in warn:
        print(f"! {w}")
    if err:
        for e in err:
            print(f"✗ {e}")
        sys.exit(2)
    priv = "private" if meta.get("publishAt") else meta.get("privacyStatus", "private")
    body = {
        "snippet": {"title": meta["title"], "description": meta.get("description", ""),
                    "tags": meta.get("tags", []), "categoryId": str(meta.get("categoryId", "22")),
                    "defaultLanguage": meta.get("defaultLanguage", "en"),
                    "defaultAudioLanguage": meta.get("defaultAudioLanguage", meta.get("defaultLanguage", "en"))},
        "status": {"privacyStatus": priv, "selfDeclaredMadeForKids": bool(meta["madeForKids"]),
                   "containsSyntheticMedia": bool(meta.get("containsSyntheticMedia", False)),
                   "embeddable": True, "license": "youtube"},
        "_notify": meta.get("notifySubscribers", True),
    }
    if meta.get("publishAt"):
        body["status"]["publishAt"] = meta["publishAt"]
    video = resolve(meta, meta["video"])
    if a.dry_run:
        body.pop("_notify")
        print(json.dumps(body, indent=1, ensure_ascii=False))
        print(f"✓ dry run: would upload {video} ({os.path.getsize(video) / 1e6:.1f} MB)"
              + (f", thumbnail, {len(meta.get('captions', []))} caption track(s)" if meta.get('thumbnail') else ""))
        return
    token = access_token(a)
    print(f"↑ uploading {os.path.basename(video)} as {priv}"
          + (f", publishes {meta['publishAt']}" if meta.get("publishAt") else ""))
    res = resumable_upload(token, video, body)
    vid = res["id"]
    out = {"video_id": vid, "url": f"https://youtu.be/{vid}", "privacyStatus": priv,
           "publishAt": meta.get("publishAt"), "uploaded": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    print(f"✓ video {out['url']}")
    if meta.get("thumbnail"):
        tp = resolve(meta, meta["thumbnail"])
        ctype = "image/png" if tp.lower().endswith(".png") else "image/jpeg"
        with open(tp, "rb") as f:
            call("POST", f"{UPLOAD_API}/thumbnails/set?videoId={vid}&uploadType=media", token, f.read(),
                 {"Content-Type": ctype})
        print("✓ thumbnail set"); out["thumbnail"] = True
    for c in meta.get("captions", []):
        cp = resolve(meta, c["file"])
        with open(cp, "rb") as f:
            payload = f.read()
        body2, ctype = multipart({"snippet": {"videoId": vid, "language": c["language"],
                                              "name": c.get("name", ""), "isDraft": False}},
                                 payload, "application/octet-stream")
        call("POST", f"{UPLOAD_API}/captions?part=snippet&uploadType=multipart", token, body2,
             {"Content-Type": ctype})
        print(f"✓ captions {c['language']}")
        out.setdefault("captions", []).append(c["language"])
    if meta.get("playlistId"):
        call("POST", f"{API}/playlistItems?part=snippet", token,
             {"snippet": {"playlistId": meta["playlistId"], "resourceId": {"kind": "youtube#video", "videoId": vid}}})
        print("✓ added to playlist"); out["playlistId"] = meta["playlistId"]
    rec = a.record or os.path.join(meta["_base"], "upload.json")
    with open(rec, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"✓ record written to {rec}")


def cmd_status(a):
    token = access_token(a)
    _, _, data = call("GET", f"{API}/videos?part=status,processingDetails,snippet&id={a.video_id}", token)
    items = data.get("items", [])
    if not items:
        die(1, f"no video {a.video_id} on this account")
    v = items[0]
    print(json.dumps({"title": v["snippet"]["title"], "status": v["status"],
                      "processing": v.get("processingDetails", {})}, indent=1, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token", default=os.path.join(CONF, "token.json"))
    p.add_argument("--client", default=os.path.join(CONF, "client_secret.json"))
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("auth"); s.add_argument("--headless", action="store_true",
                                               help="print the URL and paste the redirect back (no local browser)")
    s.add_argument("--client", dest="client_override")
    s = sub.add_parser("check"); s.add_argument("metadata")
    s = sub.add_parser("upload"); s.add_argument("metadata"); s.add_argument("--dry-run", action="store_true")
    s.add_argument("--record", help="where to write the upload record (default: upload.json beside metadata)")
    s = sub.add_parser("status"); s.add_argument("video_id")
    a = p.parse_args()
    if getattr(a, "client_override", None):
        a.client = a.client_override
    {"auth": cmd_auth, "check": cmd_check, "upload": cmd_upload, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
