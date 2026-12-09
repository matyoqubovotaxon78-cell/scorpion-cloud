import os
import json
import html
import hashlib
from email.parser import BytesParser
from email.policy import default
import boto3
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, unquote

# Environment o'zgaruvchilari
B2_KEY_ID = os.environ.get("B2_KEY_ID", "").strip()
B2_APP_KEY = os.environ.get("B2_APP_KEY", "").strip()
B2_BUCKET = os.environ.get("B2_BUCKET", "").strip()
B2_ENDPOINT = os.environ.get("B2_ENDPOINT", "").strip()
DEFAULT_USER = os.environ.get("SCORPION_USER", "scorpion").strip()
DEFAULT_PASS = os.environ.get("SCORPION_PASS", "2468").strip()

AVATAR_PREFIX = "_scorpion_profile_avatar"
CREDS_KEY = "_scorpion_credentials.json"

if B2_ENDPOINT and not B2_ENDPOINT.startswith("http"):
    B2_ENDPOINT = "https://" + B2_ENDPOINT


def get_s3():
    return boto3.client(
        "s3",
        endpoint_url=B2_ENDPOINT,
        aws_access_key_id=B2_KEY_ID,
        aws_secret_access_key=B2_APP_KEY,
    )


def get_credentials(s3=None):
    client = s3 or get_s3()
    try:
        obj = client.get_object(Bucket=B2_BUCKET, Key=CREDS_KEY)
        data = json.loads(obj["Body"].read().decode("utf-8"))
        user = str(data.get("username", DEFAULT_USER)).strip() or DEFAULT_USER
        pwd = str(data.get("password", DEFAULT_PASS)).strip() or DEFAULT_PASS
        return user, pwd
    except Exception:
        return DEFAULT_USER, DEFAULT_PASS


def save_credentials(s3, new_user, new_pass):
    payload = json.dumps({"username": new_user, "password": new_pass}).encode("utf-8")
    s3.put_object(Bucket=B2_BUCKET, Key=CREDS_KEY, Body=payload, ContentType="application/json")


def session_token(user, pwd):
    return hashlib.sha256(f"scorpion_vault:{user}:{pwd}".encode("utf-8")).hexdigest()


def parse_multipart_files(headers, body_bytes, field_name):
    content_type = headers.get("Content-Type", "")
    if not content_type or "multipart/form-data" not in content_type:
        return []
    raw_msg = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body_bytes
    msg = BytesParser(policy=default).parsebytes(raw_msg)
    results = []
    for part in msg.iter_parts():
        if part.get_content_disposition() == "form-data":
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            if name == field_name and filename:
                payload = part.get_payload(decode=True) or b""
                results.append((os.path.basename(filename), payload))
    return results


def format_size(size):
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.1f} {unit}" if unit != "B" else f"{size} B"
        size /= 1024
    return f"{size:.2f} TB"


LOGIN_PAGE = """<!DOCTYPE html>
<html lang="uz">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SCORPION OMBORI • CYBER VAULT</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Orbitron:wght@600;800&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #020806;
    color: #00ff9d;
    font-family: 'Share Tech Mono', monospace;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    position: relative;
  }
  canvas#matrix {
    position: fixed;
    top: 0; left: 0;
    width: 100%; height: 100%;
    z-index: 0;
    opacity: 0.58;
  }
  .scanline {
    position: fixed;
    top: 0; left: 0; width: 100%; height: 100%;
    background: linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.38) 50%);
    background-size: 100% 4px;
    z-index: 1;
    pointer-events: none;
  }
  .vault-container {
    position: relative;
    z-index: 2;
    width: 92%;
    max-width: 420px;
    text-align: center;
    padding: 24px 16px;
  }
  .scorpion-logo {
    width: 84px;
    height: 84px;
    margin: 0 auto 10px;
    filter: drop-shadow(0 0 14px #a855f7) drop-shadow(0 0 25px rgba(0, 255, 157, 0.4));
    animation: pulseGlow 2.6s infinite alternate;
  }
  @keyframes pulseGlow {
    0% { transform: scale(1); filter: drop-shadow(0 0 10px #a855f7); }
    100% { transform: scale(1.05); filter: drop-shadow(0 0 22px #c084fc) drop-shadow(0 0 12px #00ff9d); }
  }
  h1 {
    font-family: 'Orbitron', sans-serif;
    font-size: 1.55rem;
    letter-spacing: 2px;
    color: #5eead4;
    text-shadow: 0 0 12px rgba(0, 255, 157, 0.8);
    margin-bottom: 4px;
  }
  .subtitle {
    font-size: 0.85rem;
    color: #a7f3d0;
    letter-spacing: 1.5px;
    margin-bottom: 12px;
  }
  .status-badge {
    display: inline-block;
    border: 1px solid #00ff9d;
    background: rgba(0, 255, 157, 0.08);
    padding: 4px 12px;
    font-size: 0.78rem;
    letter-spacing: 1.5px;
    color: #00ff9d;
    box-shadow: 0 0 10px rgba(0, 255, 157, 0.25);
    margin-bottom: 20px;
  }
  .terminal-box {
    background: rgba(4, 18, 15, 0.88);
    border: 1.5px solid #00ff9d;
    border-radius: 14px;
    padding: 22px 18px;
    box-shadow: 0 0 28px rgba(0, 255, 157, 0.2), inset 0 0 18px rgba(0, 255, 157, 0.08);
    backdrop-filter: blur(6px);
  }
  .terminal-header {
    font-size: 0.82rem;
    color: #5eead4;
    letter-spacing: 1.5px;
    padding-bottom: 12px;
    border-bottom: 1px solid rgba(0, 255, 157, 0.25);
    margin-bottom: 16px;
  }
  .lock-icon {
    width: 48px;
    height: 48px;
    margin: 0 auto 14px;
    color: #00ff9d;
    filter: drop-shadow(0 0 10px #00ff9d);
  }
  .field { text-align: left; margin-bottom: 14px; }
  label {
    display: block;
    font-size: 0.76rem;
    color: #6ee7b7;
    margin-bottom: 6px;
    letter-spacing: 1px;
  }
  .input-wrap { position: relative; display: flex; align-items: center; }
  input {
    width: 100%;
    background: rgba(0, 15, 12, 0.92);
    border: 1px solid #059669;
    border-radius: 8px;
    padding: 12px 40px 12px 14px;
    color: #ecfdf5;
    font-family: 'Share Tech Mono', monospace;
    font-size: 1rem;
    outline: none;
    transition: 0.25s;
  }
  input:focus {
    border-color: #00ff9d;
    box-shadow: 0 0 14px rgba(0, 255, 157, 0.45);
  }
  .toggle-pass {
    position: absolute;
    right: 12px;
    background: none;
    border: none;
    color: #6ee7b7;
    cursor: pointer;
    font-size: 1rem;
  }
  .btn-access {
    width: 100%;
    margin-top: 6px;
    padding: 13px;
    background: linear-gradient(90deg, #059669, #10b981, #059669);
    background-size: 200% auto;
    border: 1px solid #6ee7b7;
    border-radius: 10px;
    color: #022c22;
    font-family: 'Orbitron', sans-serif;
    font-weight: 800;
    font-size: 0.95rem;
    letter-spacing: 1.5px;
    cursor: pointer;
    box-shadow: 0 0 20px rgba(16, 185, 129, 0.55);
    transition: 0.3s;
  }
  .btn-access:hover {
    background-position: right center;
    box-shadow: 0 0 28px rgba(0, 255, 157, 0.85);
    transform: translateY(-1px);
  }
  .btn-access span {
    display: block;
    font-family: 'Share Tech Mono', monospace;
    font-size: 0.72rem;
    margin-top: 2px;
    color: #022c22;
  }
  .error-msg {
    background: rgba(220, 38, 38, 0.22);
    border: 1px solid #ef4444;
    color: #fca5a5;
    padding: 8px;
    border-radius: 6px;
    font-size: 0.82rem;
    margin-bottom: 12px;
  }
  .footer-trace {
    margin-top: 14px;
    font-size: 0.65rem;
    color: #34d399;
    opacity: 0.75;
    letter-spacing: 0.8px;
  }
</style>
</head>
<body>
<canvas id="matrix"></canvas>
<div class="scanline"></div>
<div class="vault-container">
  <svg class="scorpion-logo" viewBox="0 0 100 100" fill="none">
    <path d="M52 14 C68 12, 78 24, 72 38 C68 46, 58 46, 55 54 L55 72 M45 54 C35 48, 25 52, 22 42 C20 35, 28 30, 34 34 M65 54 C75 48, 85 52, 88 42 C90 35, 82 30, 76 34 M48 60 L34 66 M62 60 L76 66 M48 67 L32 75 M62 67 L78 75 M49 74 L36 84 M61 74 L74 84" stroke="#c084fc" stroke-width="3.5" stroke-linecap="round"/>
    <circle cx="52" cy="14" r="3.5" fill="#00ff9d"/>
  </svg>
  <h1>SCORPION OMBORI</h1>
  <div class="subtitle">SHAXSIY KIBER OMBOR</div>
  <div class="status-badge">[ SYSTEM: SECURED • LOCKED ]</div>
  <div class="terminal-box">
    <div class="terminal-header">AVTORIZATSIYA • ACCESS PROTOCOL</div>
    <svg class="lock-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
      <rect x="5" y="11" width="14" height="10" rx="2"/>
      <path d="M8 11V7a4 4 0 0 1 8 0v4"/>
      <circle cx="12" cy="16" r="1.5" fill="currentColor"/>
    </svg>
    __ERROR_BLOCK__
    <form method="POST" action="/login">
      <div class="field">
        <label>LOG IN / FOYDALANUVCHI</label>
        <div class="input-wrap">
          <input type="text" name="username" placeholder="scorpion" required autocomplete="off">
        </div>
      </div>
      <div class="field">
        <label>PASSWORD / PIN-KOD</label>
        <div class="input-wrap">
          <input type="password" id="pwd" name="password" placeholder="••••" required>
          <button type="button" class="toggle-pass" onclick="togglePwd()">👁</button>
        </div>
      </div>
      <button type="submit" class="btn-access">
        KIRISH • GRANT ACCESS
        <span>&gt;&gt; ACCESS &lt;&lt;</span>
      </button>
    </form>
    <div class="footer-trace">STATUS: PRIVATE VAULT • AUTHENTICATION REQUIRED • ENCRYPTED</div>
  </div>
</div>
<script>
  function togglePwd() {
    const p = document.getElementById('pwd');
    p.type = p.type === 'password' ? 'text' : 'password';
  }
  const canvas = document.getElementById('matrix');
  const ctx = canvas.getContext('2d');
  let width = canvas.width = window.innerWidth;
  let height = canvas.height = window.innerHeight;
  window.addEventListener('resize', () => {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
    initDrops();
  });
  const chars = '01010110010198234765ABCDEF01';
  const fontSize = 15;
  let columns = Math.floor(width / fontSize);
  let drops = [];
  function initDrops() {
    columns = Math.floor(width / fontSize);
    drops = Array(columns).fill(1).map(() => Math.floor(Math.random() * -40));
  }
  initDrops();
  function drawMatrix() {
    ctx.fillStyle = 'rgba(2, 8, 6, 0.08)';
    ctx.fillRect(0, 0, width, height);
    ctx.font = fontSize + 'px Share Tech Mono, monospace';
    for (let i = 0; i < drops.length; i++) {
      const text = chars[Math.floor(Math.random() * chars.length)];
      ctx.fillStyle = Math.random() > 0.92 ? '#a7f3d0' : '#00ff9d';
      ctx.fillText(text, i * fontSize, drops[i] * fontSize);
      if (drops[i] * fontSize > height && Math.random() > 0.975) {
        drops[i] = 0;
      }
      drops[i]++;
    }
  }
  setInterval(drawMatrix, 42);
</script>
</body>
</html>"""


def render_dashboard(error_text="", info_text=""):
    s3 = get_s3()
    active_user, active_pass = get_credentials(s3)
    files = []
    total_size = 0
    avatar_url = ""

    if not error_text:
        try:
            resp = s3.list_objects_v2(Bucket=B2_BUCKET)
            for obj in resp.get("Contents", []):
                key = obj["Key"]
                size = obj["Size"]
                if key == CREDS_KEY:
                    continue
                if key.startswith(AVATAR_PREFIX):
                    avatar_url = s3.generate_presigned_url(
                        "get_object",
                        Params={"Bucket": B2_BUCKET, "Key": key},
                        ExpiresIn=3600,
                    )
                    continue
                total_size += size
                url = s3.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": B2_BUCKET, "Key": key},
                    ExpiresIn=3600,
                )
                files.append((key, size, url))
        except Exception as e:
            error_text = f"[ SYSTEM ERROR ] {html.escape(str(e))}"

    err_html = f'<div class="err">{error_text}</div>' if error_text else ""
    info_html = f'<div class="ok">{html.escape(info_text)}</div>' if info_text else ""

    if avatar_url:
        avatar_block = f'<img class="avatar-img" src="{avatar_url}" alt="Scorpion Avatar">'
    else:
        avatar_block = """
        <div class="avatar-placeholder">
          <svg viewBox="0 0 100 100" fill="none">
            <path d="M52 14 C68 12, 78 24, 72 38 C68 46, 58 46, 55 54 L55 72 M45 54 C35 48, 25 52, 22 42 C20 35, 28 30, 34 34 M65 54 C75 48, 85 52, 88 42 C90 35, 82 30, 76 34 M48 60 L34 66 M62 60 L76 66 M48 67 L32 75 M62 67 L78 75 M49 74 L36 84 M61 74 L74 84" stroke="#ef4444" stroke-width="4" stroke-linecap="round"/>
            <circle cx="52" cy="14" r="4" fill="#ff2a55"/>
          </svg>
        </div>
        """

    cards = ""
    for key, size, url in files:
        safe_key = html.escape(key)
        lower = key.lower()
        if lower.endswith((".mp4", ".webm", ".mov")):
            preview = f'<video controls preload="metadata" src="{url}"></video>'
        elif lower.endswith((".mp3", ".wav", ".ogg", ".m4a")):
            preview = f'<div class="audio-box"><span>AUDIO STREAM // MP3</span><audio controls src="{url}"></audio></div>'
        elif lower.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
            preview = f'<img src="{url}" alt="{safe_key}">'
        else:
            preview = '<div class="file-badge">ENCRYPTED DATA FILE</div>'

        cards += f"""
        <div class="card">
          <div class="preview">{preview}</div>
          <div class="meta">
            <div class="fname">{safe_key}</div>
            <div class="fsize">{format_size(size)}</div>
            <div class="actions">
              <a class="btn" href="{url}" target="_blank">KO'RISH</a>
              <a class="btn" href="{url}" download="{safe_key}">YUKLASH</a>
              <form method="POST" action="/delete" style="display:inline;">
                <input type="hidden" name="key" value="{safe_key}">
                <button class="btn del" type="submit">O'CHIRISH</button>
              </form>
            </div>
          </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="uz">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SCORPION OMBORI • ROOT VAULT</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Orbitron:wght@600;800&display=swap');
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: #020406;
    color: #e2e8f0;
    font-family: 'Share Tech Mono', monospace;
    min-height: 100vh;
    padding: 16px;
    position: relative;
    overflow-x: hidden;
  }}
  canvas#matrix-bg {{
    position: fixed;
    top: 0; left: 0;
    width: 100%; height: 100%;
    z-index: 0;
    opacity: 0.52;
    pointer-events: none;
  }}
  .scanlines {{
    position: fixed;
    top: 0; left: 0;
    width: 100%; height: 100%;
    background: linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.45) 50%);
    background-size: 100% 4px;
    z-index: 1;
    pointer-events: none;
  }}
  .red-vignette {{
    position: fixed;
    inset: 0;
    box-shadow: inset 0 0 90px rgba(185, 28, 28, 0.28), inset 0 0 35px rgba(0, 0, 0, 0.85);
    z-index: 1;
    pointer-events: none;
  }}
  .wrap {{
    position: relative;
    z-index: 2;
    max-width: 720px;
    margin: 0 auto;
  }}
  .top-bar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    background: rgba(8, 10, 16, 0.88);
    border: 1px solid rgba(239, 68, 68, 0.55);
    border-radius: 12px;
    padding: 12px 14px;
    margin-bottom: 14px;
    box-shadow: 0 0 24px rgba(220, 38, 38, 0.18);
  }}
  .brand-title {{
    font-family: 'Orbitron', sans-serif;
    font-size: 1.15rem;
    font-weight: 800;
    color: #ff2a55;
    text-shadow: 0 0 12px rgba(255, 42, 85, 0.65);
    letter-spacing: 1.2px;
  }}
  .brand-sub {{
    font-size: 0.75rem;
    color: #94a3b8;
    margin-top: 3px;
  }}
  .nav-actions {{
    display: flex;
    gap: 8px;
  }}
  .btn-top {{
    background: rgba(30, 41, 59, 0.8);
    color: #e2e8f0;
    border: 1px solid #475569;
    padding: 7px 12px;
    border-radius: 8px;
    text-decoration: none;
    font-family: 'Share Tech Mono', monospace;
    font-size: 0.78rem;
    cursor: pointer;
    letter-spacing: 0.5px;
    transition: 0.2s;
    white-space: nowrap;
  }}
  .btn-top:hover {{
    border-color: #00ff9d;
    color: #00ff9d;
    box-shadow: 0 0 10px rgba(0, 255, 157, 0.3);
  }}
  .btn-top.logout {{
    background: rgba(127, 29, 29, 0.35);
    color: #fca5a5;
    border: 1px solid #ef4444;
  }}
  .btn-top.logout:hover {{
    background: #dc2626;
    color: #fff;
    box-shadow: 0 0 12px rgba(239, 68, 68, 0.6);
  }}
  .profile-panel {{
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    background: rgba(10, 8, 16, 0.9);
    border: 1px solid rgba(168, 85, 247, 0.55);
    border-radius: 14px;
    padding: 12px 14px;
    margin-bottom: 14px;
    box-shadow: 0 0 25px rgba(168, 85, 247, 0.16);
  }}
  .avatar-img, .avatar-placeholder {{
    width: 64px;
    height: 64px;
    border-radius: 50%;
    object-fit: cover;
    border: 2px solid #ff2a55;
    box-shadow: 0 0 18px rgba(255, 42, 85, 0.6), 0 0 26px rgba(168, 85, 247, 0.35);
    background: #07090f;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .avatar-placeholder svg {{
    width: 38px;
    height: 38px;
  }}
  .profile-info {{
    flex: 1;
    min-width: 200px;
  }}
  .profile-tag {{
    display: inline-block;
    font-size: 0.68rem;
    color: #ff2a55;
    border: 1px solid rgba(255, 42, 85, 0.5);
    background: rgba(255, 42, 85, 0.08);
    padding: 1px 6px;
    border-radius: 4px;
    margin-bottom: 3px;
    letter-spacing: 1px;
  }}
  .profile-name {{
    font-family: 'Orbitron', sans-serif;
    font-size: 0.95rem;
    color: #f8fafc;
    letter-spacing: 1px;
  }}
  .avatar-form {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-top: 6px;
  }}
  .avatar-input {{
    font-size: 0.72rem;
    color: #cbd5e1;
    max-width: 170px;
  }}
  .btn-avatar {{
    background: linear-gradient(90deg, #9333ea, #dc2626);
    color: #fff;
    border: none;
    padding: 6px 10px;
    border-radius: 6px;
    font-family: 'Share Tech Mono', monospace;
    font-size: 0.75rem;
    cursor: pointer;
    box-shadow: 0 0 10px rgba(220, 38, 38, 0.4);
  }}
  .security-overlay {{
    display: none;
    background: rgba(4, 12, 10, 0.95);
    border: 1.5px solid #00ff9d;
    border-radius: 14px;
    padding: 16px;
    margin-bottom: 14px;
    box-shadow: 0 0 30px rgba(0, 255, 157, 0.35);
  }}
  .security-overlay.open {{
    display: block;
  }}
  .sec-header {{
    font-family: 'Orbitron', sans-serif;
    font-size: 0.85rem;
    color: #00ff9d;
    letter-spacing: 1px;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(0, 255, 157, 0.25);
    margin-bottom: 12px;
  }}
  .sec-field {{
    margin-bottom: 12px;
  }}
  .sec-label {{
    display: block;
    font-size: 0.72rem;
    color: #94a3b8;
    margin-bottom: 4px;
  }}
  .input-with-eye {{
    position: relative;
    display: flex;
    align-items: center;
  }}
  .sec-input {{
    width: 100%;
    background: rgba(1, 6, 4, 0.9);
    border: 1px solid #059669;
    border-radius: 8px;
    padding: 10px 40px 10px 12px;
    color: #f8fafc;
    font-family: 'Share Tech Mono', monospace;
    font-size: 0.9rem;
    outline: none;
  }}
  .sec-input:focus {{
    border-color: #00ff9d;
    box-shadow: 0 0 10px rgba(0, 255, 157, 0.3);
  }}
  .eye-btn {{
    position: absolute;
    right: 12px;
    background: none;
    border: none;
    color: #00ff9d;
    cursor: pointer;
    font-size: 1rem;
    display: flex;
    align-items: center;
  }}
  .btn-save-sec {{
    width: 100%;
    background: linear-gradient(90deg, #059669, #10b981);
    color: #022c22;
    border: none;
    padding: 11px;
    border-radius: 8px;
    font-family: 'Orbitron', sans-serif;
    font-weight: 800;
    font-size: 0.8rem;
    cursor: pointer;
    letter-spacing: 0.8px;
    box-shadow: 0 0 14px rgba(16, 185, 129, 0.4);
  }}
  .err {{
    background: rgba(127, 29, 29, 0.65);
    border: 1px solid #ef4444;
    color: #fecaca;
    padding: 12px;
    border-radius: 10px;
    margin-bottom: 14px;
    font-size: 0.85rem;
  }}
  .ok {{
    background: rgba(6, 78, 59, 0.65);
    border: 1px solid #10b981;
    color: #a7f3d0;
    padding: 10px 12px;
    border-radius: 10px;
    margin-bottom: 14px;
    font-size: 0.85rem;
  }}
  .upload-box {{
    background: rgba(7, 13, 18, 0.9);
    border: 1px dashed rgba(0, 255, 157, 0.55);
    border-radius: 14px;
    padding: 16px;
    margin-bottom: 16px;
    box-shadow: inset 0 0 20px rgba(0, 255, 157, 0.05);
  }}
  .upload-title {{
    font-size: 0.8rem;
    color: #00ff9d;
    letter-spacing: 1.2px;
    margin-bottom: 10px;
  }}
  .file-picker {{
    width: 100%;
    color: #cbd5e1;
    font-size: 0.85rem;
  }}
  .upload-btn {{
    width: 100%;
    margin-top: 12px;
    background: linear-gradient(90deg, #b91c1c, #ef4444);
    color: #fff;
    font-family: 'Orbitron', sans-serif;
    font-weight: 700;
    border: 1px solid #fca5a5;
    padding: 12px;
    border-radius: 10px;
    font-size: 0.9rem;
    letter-spacing: 1.2px;
    cursor: pointer;
    box-shadow: 0 0 18px rgba(239, 68, 68, 0.45);
    transition: 0.25s;
  }}
  .upload-btn:hover {{
    box-shadow: 0 0 26px rgba(255, 42, 85, 0.8);
    transform: translateY(-1px);
  }}
  .search-wrap {{
    margin-bottom: 14px;
  }}
  .search-input {{
    width: 100%;
    background: rgba(8, 12, 18, 0.9);
    border: 1px solid rgba(148, 163, 184, 0.35);
    border-radius: 10px;
    padding: 10px 14px;
    color: #f8fafc;
    font-family: 'Share Tech Mono', monospace;
    font-size: 0.9rem;
    outline: none;
  }}
  .search-input:focus {{
    border-color: #ff2a55;
    box-shadow: 0 0 12px rgba(255, 42, 85, 0.35);
  }}
  .card {{
    background: rgba(9, 12, 20, 0.9);
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 14px;
    overflow: hidden;
    margin-bottom: 14px;
    transition: 0.25s;
  }}
  .card:hover {{
    border-color: rgba(255, 42, 85, 0.65);
    box-shadow: 0 0 20px rgba(255, 42, 85, 0.16);
  }}
  .preview video, .preview img {{
    width: 100%;
    max-height: 270px;
    object-fit: contain;
    background: #000;
    display: block;
  }}
  .audio-box, .file-badge {{
    padding: 24px 14px;
    text-align: center;
    background: #05080f;
    color: #ff2a55;
    font-weight: 700;
    letter-spacing: 1px;
  }}
  .audio-box audio {{
    width: 100%;
    margin-top: 10px;
  }}
  .meta {{
    padding: 12px 14px;
  }}
  .fname {{
    font-weight: 700;
    color: #f1f5f9;
    word-break: break-all;
    font-size: 0.92rem;
  }}
  .fsize {{
    color: #94a3b8;
    font-size: 0.8rem;
    margin: 5px 0 10px;
  }}
  .actions {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .btn {{
    background: rgba(30, 41, 59, 0.9);
    color: #e2e8f0;
    border: 1px solid #475569;
    padding: 7px 12px;
    border-radius: 8px;
    text-decoration: none;
    font-family: 'Share Tech Mono', monospace;
    font-size: 0.8rem;
    cursor: pointer;
    transition: 0.2s;
  }}
  .btn:hover {{
    border-color: #00ff9d;
    color: #00ff9d;
  }}
  .btn.del {{
    background: rgba(127, 29, 29, 0.65);
    border-color: #ef4444;
    color: #fecaca;
  }}
  .btn.del:hover {{
    background: #dc2626;
    color: #fff;
  }}
</style>
</head>
<body>
<canvas id="matrix-bg"></canvas>
<div class="scanlines"></div>
<div class="red-vignette"></div>

<div class="wrap">
  <div class="top-bar">
    <div>
      <div class="brand-title">SCORPION OMBORI</div>
      <div class="brand-sub">{len(files)} ta obyekt • {format_size(total_size)} / 10 GB • ROOT VAULT</div>
    </div>
    <div class="nav-actions">
      <button class="btn-top" onclick="toggleSecurity()">⚙ SOZLAMALAR</button>
      <a class="btn-top logout" href="/logout">CHIQISH</a>
    </div>
  </div>

  <div class="security-overlay" id="secOverlay">
    <div class="sec-header">SOZLAMALAR • ACCESS KEYS [HIDDEN]</div>
    <form method="POST" action="/credentials">
      <div class="sec-field">
        <label class="sec-label">LOGIN / USERNAME</label>
        <div class="input-with-eye">
          <input class="sec-input" type="password" id="secUser" name="new_username" value="{html.escape(active_user)}" required>
          <button type="button" class="eye-btn" onclick="toggleVisibility('secUser', this)">👁</button>
        </div>
      </div>
      <div class="sec-field">
        <label class="sec-label">PAROL / ACCESS KEY</label>
        <div class="input-with-eye">
          <input class="sec-input" type="password" id="secPass" name="new_password" value="{html.escape(active_pass)}" required>
          <button type="button" class="eye-btn" onclick="toggleVisibility('secPass', this)">👁</button>
        </div>
      </div>
      <button class="btn-save-sec" type="submit">SAQLASH • UPDATE KEYS</button>
    </form>
  </div>

  <div class="profile-panel">
    {avatar_block}
    <div class="profile-info">
      <div class="profile-tag">OWNER • SINGLE ACCESS</div>
      <div class="profile-name">{html.escape(active_user.upper())}</div>
      <form class="avatar-form" method="POST" action="/avatar" enctype="multipart/form-data">
        <input class="avatar-input" type="file" name="avatar" accept="image/*" required>
        <button class="btn-avatar" type="submit">Rasmni saqlash</button>
      </form>
    </div>
  </div>

  {err_html}
  {info_html}

  <form class="upload-box" method="POST" action="/upload" enctype="multipart/form-data">
    <div class="upload-title">&gt;&gt; BULUTGA YUKLASH PROTOKOLLI</div>
    <input class="file-picker" type="file" name="file" multiple required>
    <button class="upload-btn" type="submit">BULUTGA YUKLASH</button>
  </form>

  <div class="search-wrap">
    <input class="search-input" id="fileSearch" type="text" placeholder="Fayl nomini qidirish..." onkeyup="filterCards()">
  </div>

  <div id="cardsList">
    {cards}
  </div>
</div>

<script>
  function toggleSecurity() {{
    const overlay = document.getElementById('secOverlay');
    overlay.classList.toggle('open');
  }}

  function toggleVisibility(inputId, btn) {{
    const input = document.getElementById(inputId);
    if (input.type === 'password') {{
      input.type = 'text';
      btn.textContent = '🔒';
    }} else {{
      input.type = 'password';
      btn.textContent = '👁';
    }}
  }}

  function filterCards() {{
    const q = document.getElementById('fileSearch').value.toLowerCase();
    document.querySelectorAll('#cardsList .card').forEach(card => {{
      const name = card.querySelector('.fname').textContent.toLowerCase();
      card.style.display = name.includes(q) ? '' : 'none';
    }});
  }}

  const c = document.getElementById('matrix-bg');
  const ctx = c.getContext('2d');
  let w = c.width = window.innerWidth;
  let h = c.height = window.innerHeight;
  window.addEventListener('resize', () => {{
    w = c.width = window.innerWidth;
    h = c.height = window.innerHeight;
    initD();
  }});
  const glyphs = '0101019988776655X0X1#*$';
  const fs = 15;
  let cols = Math.floor(w / fs);
  let drops = [];
  function initD() {{
    cols = Math.floor(w / fs);
    drops = Array(cols).fill(1).map(() => Math.floor(Math.random() * -35));
  }}
  initD();
  function drawM() {{
    ctx.fillStyle = 'rgba(2, 4, 6, 0.1)';
    ctx.fillRect(0, 0, w, h);
    ctx.font = fs + 'px Share Tech Mono, monospace';
    for (let i = 0; i < drops.length; i++) {{
      const ch = glyphs[Math.floor(Math.random() * glyphs.length)];
      ctx.fillStyle = Math.random() > 0.88 ? '#ff2a55' : (Math.random() > 0.5 ? '#00ff9d' : '#a855f7');
      ctx.fillText(ch, i * fs, drops[i] * fs);
      if (drops[i] * fs > h && Math.random() > 0.97) {{
        drops[i] = 0;
      }}
      drops[i]++;
    }}
  }}
  setInterval(drawM, 45);
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def is_auth(self):
        cookie = self.headers.get("Cookie", "")
        cur_user, cur_pass = get_credentials()
        expected = session_token(cur_user, cur_pass)
        return f"scorpion_auth={expected}" in cookie

    def send_html(self, content, status=200, extra_headers=None):
        data = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location, extra_headers=None):
        self.send_response(303)
        self.send_header("Location", location)
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()

    def do_GET(self):
        if self.path == "/logout":
            self.redirect("/", {"Set-Cookie": "scorpion_auth=; Path=/; Max-Age=0"})
            return
        if not self.is_auth():
            page = LOGIN_PAGE.replace("__ERROR_BLOCK__", "")
            self.send_html(page)
            return
        self.send_html(render_dashboard())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body_bytes = self.rfile.read(length) if length > 0 else b""

        if self.path == "/login":
            body = body_bytes.decode("utf-8", errors="ignore")
            params = parse_qs(body)
            user = params.get("username", [""])[0].strip()
            pwd = params.get("password", [""])[0].strip()
            cur_user, cur_pass = get_credentials()
            if user == cur_user and pwd == cur_pass:
                tok = session_token(cur_user, cur_pass)
                self.redirect(
                    "/",
                    {"Set-Cookie": f"scorpion_auth={tok}; Path=/; HttpOnly"},
                )
            else:
                err = '<div class="error-msg">[ ACCESS DENIED ] Login yoki parol noto\'g\'ri!</div>'
                self.send_html(LOGIN_PAGE.replace("__ERROR_BLOCK__", err), status=401)
            return

        if not self.is_auth():
            self.redirect("/")
            return

        if self.path == "/credentials":
            body = body_bytes.decode("utf-8", errors="ignore")
            params = parse_qs(body)
            new_user = params.get("new_username", [""])[0].strip()
            new_pass = params.get("new_password", [""])[0].strip()
            if not new_user or len(new_pass) < 3:
                self.send_html(render_dashboard(error_text="Login bo'sh bo'lmasligi va parol kamida 3 belgidan iborat bo'lishi kerak."))
                return
            try:
                s3 = get_s3()
                save_credentials(s3, new_user, new_pass)
                tok = session_token(new_user, new_pass)
                self.send_html(
                    render_dashboard(info_text=f"Yangi login ({new_user}) va parol saqlandi!"),
                    extra_headers={"Set-Cookie": f"scorpion_auth={tok}; Path=/; HttpOnly"},
                )
            except Exception as e:
                self.send_html(render_dashboard(error_text=f"Saqlashda xato: {html.escape(str(e))}"))
            return

        if self.path == "/avatar":
            try:
                items = parse_multipart_files(self.headers, body_bytes, "avatar")
                if items:
                    fname, file_bytes = items[0]
                    ext = os.path.splitext(fname)[1].lower()
                    if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
                        ext = ".jpg"
                    s3 = get_s3()
                    resp = s3.list_objects_v2(Bucket=B2_BUCKET, Prefix=AVATAR_PREFIX)
                    for obj in resp.get("Contents", []):
                        s3.delete_object(Bucket=B2_BUCKET, Key=obj["Key"])
                    avatar_key = f"{AVATAR_PREFIX}{ext}"
                    s3.put_object(Bucket=B2_BUCKET, Key=avatar_key, Body=file_bytes)
                    self.send_html(render_dashboard(info_text="Profil rasmi muvaffaqiyatli yangilandi!"))
                else:
                    self.send_html(render_dashboard(error_text="Rasm tanlanmadi."))
            except Exception as e:
                self.send_html(render_dashboard(error_text=f"Rasm yuklash xatosi: {html.escape(str(e))}"))
            return

        if self.path == "/upload":
            try:
                items = parse_multipart_files(self.headers, body_bytes, "file")
                s3 = get_s3()
                for fname, file_bytes in items:
                    if fname:
                        if fname.startswith(AVATAR_PREFIX) or fname == CREDS_KEY:
                            fname = "file_" + fname
                        s3.put_object(Bucket=B2_BUCKET, Key=fname, Body=file_bytes)
                self.redirect("/")
            except Exception as e:
                self.send_html(render_dashboard(error_text=f"Yuklash xatosi: {html.escape(str(e))}"))
            return

        if self.path == "/delete":
            body = body_bytes.decode("utf-8", errors="ignore")
            params = parse_qs(body)
            key = unquote(params.get("key", [""])[0])
            try:
                if key and not key.startswith(AVATAR_PREFIX) and key != CREDS_KEY:
                    get_s3().delete_object(Bucket=B2_BUCKET, Key=key)
                self.redirect("/")
            except Exception as e:
                self.send_html(render_dashboard(error_text=f"O'chirish xatosi: {html.escape(str(e))}"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), Handler)
    print(f"Server {port}-portda ishga tushdi")
    server.serve_forever()
