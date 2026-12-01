"""Render one Content Desk post to media files with the same canvas code the app uses.
Usage: python3 renderer/render.py job.json OUTDIR
job.json: {"postId": "...", "format": "image|carousel|reel", "spec": {"frames": [...]},
           "brand": {"name","ticker","footer","art":[{"name","file"}]}}
Prints one output path per line. Needs: pip install playwright; a Chrome/Chromium (CHROME env or /usr/bin/google-chrome)."""
import asyncio, base64, json, os, shutil, subprocess, sys, threading, http.server, functools
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]

async def main(job_path, outdir):
    job = json.load(open(job_path))
    brand = dict(job["brand"])
    brand["art"] = [{"name": a["name"], "id": "../" + a["file"], "desc": a.get("desc", "")} for a in brand.get("art", [])]
    for a, src in zip(brand["art"], job["brand"].get("art", [])):
        if src.get("kind"): a["kind"] = src["kind"]
    if brand.get("logoFile"): brand["logoId"] = "../" + brand["logoFile"]
    port = serve()
    os.makedirs(outdir, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = await b.new_page()
        await pg.goto(f"http://127.0.0.1:{port}/renderer/render.html")
        out = await pg.evaluate("([s,b,f])=>renderPost(s,b,f)", [job["spec"], brand, job["format"]])
        await b.close()
    paths = []
    for i, o in enumerate(out):
        name = f"{job['postId']}{'-' + str(i + 1) if len(out) > 1 else ''}.{o['ext']}"
        path = os.path.join(outdir, name)
        open(path, "wb").write(base64.b64decode(o["data"]))
        if o["ext"] in ("mp4", "webm") and shutil.which("ffmpeg"):
            # Instagram-safe: constant 30 fps H.264, silent AAC track, moov atom first
            fixed = os.path.splitext(path)[0] + ".mp4"
            tmp = fixed + ".tmp.mp4"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                            "-shortest", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-r", "30",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", tmp], check=True)
            os.replace(tmp, fixed)
            if fixed != path: os.remove(path)
            path = fixed
        paths.append(path)
    print("\n".join(paths))

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2]))
