import datetime, email, hashlib, mimetypes, os, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
import boto3
from botocore.config import Config

USER = os.environ.get("SCORPION_USER", "scorpion")
PASS = os.environ.get("SCORPION_PASS", "2468")
TOKEN = hashlib.sha256(f"sc26:{USER}:{PASS}".encode()).hexdigest()
BUCKET = os.environ.get("B2_BUCKET", "").strip()
ENDPOINT = os.environ.get("B2_ENDPOINT", "").strip()
KEY_ID = os.environ.get("B2_KEY_ID", "").strip()
APP_KEY = os.environ.get("B2_APP_KEY", "").strip()
PORT = int(os.environ.get("PORT", "10000"))

def get_s3():
    ep = ENDPOINT if ENDPOINT.startswith("http") else f"https://{ENDPOINT}"
    return boto3.client("s3", endpoint_url=ep, aws_access_key_id=KEY_ID, aws_secret_access_key=APP_KEY, config=Config(signature_version="s3v4"))

def fmt(b):
    b = float(b or 0)
    for u in ["B", "KB", "MB", "GB"]:
        if b < 1024: return f"{b:.1f} {u}" if u != "B" else f"{int(b)} B"
        b /= 1024
    return f"{b:.1f} TB"

def authed(h):
    return f"sc_session={TOKEN}" in h.get("Cookie", "")

def page_login(err=""):
    e = f"<div style='background:#7f1d1d;color:#fecaca;padding:10px;border-radius:8px;margin-bottom:12px'>{err}</div>" if err else ""
    return f"<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Scorpion Cloud</title></head><body style='margin:0;font-family:sans-serif;background:#0f172a;color:#fff;display:flex;align-items:center;justify-content:center;min-height:100vh;padding:16px'><form method=POST action=/login style='background:#1e293b;padding:24px;border-radius:14px;width:100%;max-width:340px'><h2 style='margin:0 0 16px;text-align:center'>Scorpion Ombori</h2>{e}<input name=u placeholder=Login required style='width:100%;padding:12px;margin-bottom:12px;border-radius:8px;border:1px solid #334155;background:#0f172a;color:#fff;box-sizing:border-box'><input type=password name=p placeholder=Parol required style='width:100%;padding:12px;margin-bottom:14px;border-radius:8px;border:1px solid #334155;background:#0f172a;color:#fff;box-sizing:border-box'><button style='width:100%;padding:12px;border:none;border-radius:8px;background:#3b82f6;color:#fff;font-weight:700;font-size:16px'>Kirish</button></form></body></html>"

class App(BaseHTTPRequestHandler):
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        if p.path == "/logout":
            self.send_response(302); self.send_header("Set-Cookie", "sc_session=; Path=/; Max-Age=0"); self.send_header("Location", "/"); self.end_headers(); return
        if not authed(self.headers):
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(page_login().encode()); return
        if p.path == "/":
            try:
                objs = [o for o in get_s3().list_objects_v2(Bucket=BUCKET).get("Contents", []) if o["Key"].startswith("uploads/")]
                objs.sort(key=lambda x: x["LastModified"], reverse=True)
                tot = sum(o.get("Size", 0) for o in objs)
                cards = []
                for o in objs:
                    name = o["Key"][8:]; q = urllib.parse.quote(name); ext = os.path.splitext(name)[1].lower()
                    prev = f"<img src='/file/{q}' style='width:100%;height:150px;object-fit:cover;background:#000'>" if ext in [".jpg",".jpeg",".png",".gif",".webp"] else (f"<video src='/file/{q}' controls preload=metadata style='width:100%;height:150px;background:#000'></video>" if ext in [".mp4",".webm",".mov"] else f"<div style='height:150px;display:flex;align-items:center;justify-content:center;background:#020617;color:#38bdf8;font-weight:700'>{ext.upper().lstrip('.') or 'FAYL'}</div>")
                    cards.append(f"<div style='background:#1e293b;border-radius:10px;overflow:hidden;border:1px solid #334155'>{prev}<div style='padding:10px'><div style='font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis'>{name}</div><div style='font-size:12px;color:#94a3b8;margin:4px 0 8px'>{fmt(o.get('Size',0))}</div><div style='display:flex;gap:6px;flex-wrap:wrap'><a href='/file/{q}' target=_blank style='font-size:12px;background:#334155;color:#fff;padding:5px 8px;border-radius:5px;text-decoration:none'>Ko'rish</a><a href='/file/{q}?dl=1' style='font-size:12px;background:#334155;color:#fff;padding:5px 8px;border-radius:5px;text-decoration:none'>Yuklab olish</a><a href='/del/{q}' onclick=\"return confirm('O\\'chirilsinmi?')\" style='font-size:12px;background:#7f1d1d;color:#fecaca;padding:5px 8px;border-radius:5px;text-decoration:none'>O'chirish</a></div></div></div>")
                info, err = f"{len(objs)} ta fayl • {fmt(tot)} / 10 GB tekin", ""
                grid = "".join(cards) or "<p style='color:#94a3b8'>Hozircha fayl yo'q.</p>"
            except Exception as ex:
                info, grid, err = "Ulanish xatosi", "", f"<div style='background:#7f1d1d;color:#fecaca;padding:12px;border-radius:8px;margin-bottom:14px'>Xato: {ex}</div>"
            html = f"<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Scorpion Cloud</title></head><body style='margin:0;font-family:sans-serif;background:#0f172a;color:#fff;padding:16px'><div style='max-width:860px;margin:0 auto'><div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:8px'><h2 style='margin:0'>Scorpion Ombori</h2><a href=/logout style='color:#cbd5e1;border:1px solid #334155;padding:6px 12px;border-radius:8px;text-decoration:none;font-size:13px'>Chiqish</a></div><div style='font-size:13px;color:#94a3b8;margin-bottom:14px'>{info}</div>{err}<form method=POST action=/upload enctype='multipart/form-data' style='background:#1e293b;padding:16px;border-radius:12px;margin-bottom:18px;border:1px dashed #475569'><input type=file name=files multiple required style='width:100%;margin-bottom:10px'><button style='width:100%;padding:12px;border:none;border-radius:8px;background:#22c55e;color:#052e16;font-weight:700;font-size:15px'>Bulutga yuklash</button></form><div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px'>{grid}</div></div></body></html>"
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(html.encode())
        elif p.path.startswith("/file/"):
            name = os.path.basename(urllib.parse.unquote(p.path[6:]))
            try:
                obj = get_s3().get_object(Bucket=BUCKET, Key=f"uploads/{name}")
                body = obj["Body"].read()
                self.send_response(200); self.send_header("Content-Type", mimetypes.guess_type(name)[0] or "application/octet-stream"); self.send_header("Content-Length", str(len(body))); self.send_header("Content-Disposition", f"{'attachment' if 'dl=1' in p.query else 'inline'}; filename=\"{name}\""); self.end_headers(); self.wfile.write(body)
            except Exception:
                self.send_response(404); self.end_headers()
        elif p.path.startswith("/del/"):
            name = os.path.basename(urllib.parse.unquote(p.path[5:]))
            try: get_s3().delete_object(Bucket=BUCKET, Key=f"uploads/{name}")
            except Exception: pass
            self.send_response(302); self.send_header("Location", "/"); self.end_headers()
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        if self.path == "/login":
            d = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8", "ignore"))
            if d.get("u", [""])[0].strip() == USER and d.get("p", [""])[0].strip() == PASS:
                self.send_response(302); self.send_header("Set-Cookie", f"sc_session={TOKEN}; Path=/; HttpOnly; Max-Age=2592000"); self.send_header("Location", "/"); self.end_headers()
            else:
                self.send_response(401); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(page_login("Login yoki parol xato!").encode())
        elif self.path == "/upload" and authed(self.headers):
            ct = self.headers.get("Content-Type", "")
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if "multipart/form-data" in ct and raw:
                msg = email.message_from_bytes(f"Content-Type: {ct}\r\n\r\n".encode() + raw)
                s3 = get_s3()
                for part in msg.walk():
                    fn, data = part.get_filename(), part.get_payload(decode=True)
                    if fn and data:
                        sn = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_") + os.path.basename(fn).replace(" ", "_")
                        s3.put_object(Bucket=BUCKET, Key=f"uploads/{sn}", Body=data, ContentType=mimetypes.guess_type(sn)[0] or "application/octet-stream")
            self.send_response(302); self.send_header("Location", "/"); self.end_headers()
        else:
            self.send_response(403); self.end_headers()

if __name__ == "__main__":
    print(f"Server {PORT}-portda ishga tushdi", flush=True)
    HTTPServer(("0.0.0.0", PORT), App).serve_forever()

