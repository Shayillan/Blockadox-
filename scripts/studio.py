"""BLOCKADOX Studio: local web UI (stdlib only, 127.0.0.1) to write a storyline, pick cast/environments and
generate preview/final episodes with progress + ETA.  Run: python scripts/studio.py  -> opens http://127.0.0.1:8765"""
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import series, production as prod
from blockadox.audio import studio as sound, local
from scripts.make_episode import voice_prepass
import uuid
audio_lock=threading.Lock()
def audition(req):
    if not audio_lock.acquire(False):raise ValueError("Audio preview in progress. Try again shortly.")
    try:
        if any(j["state"]=="running" for j in prod.jobs()):raise ValueError("Wait for the active render to finish.")
        key=uuid.uuid4().hex
        dest=tools.output_dir("cache","auditions")/(key+".wav")
        if req.get("actor"):
            who=req["actor"]
            if who not in local.CAST:raise ValueError("Choose a cast member")
            text=req.get("line","").strip()
            if not 1<=len(text)<=240:raise ValueError("Use 1 to 240 characters for an audition")
            ep=dict(characters={who:{}},audio=req["mixer"],scenes=[dict(beats=[dict(say=who,text=text)])])
            sound.validate(ep)
            line=voice_prepass(ep,cast(),req["engine"])[0][2]
            import shutil
            shutil.copyfile(line["audio"],dest)
            mode=line["engine"]
        else:
            name,ep=build_episode(req)
            jobs=voice_prepass(ep,cast(),ep.get("audio",{}).get("engine","kokoro"))
            prev=tools.OUTPUT_ROOT/"episodes"/name/"preview"/"timeline.json"
            tl=None
            if prev.is_file() and (EPISODES/(name+".json")).is_file():
                orig=series.read(EPISODES/(name+".json"))
                if req["story"].strip().startswith("{") and json.loads(req["story"])["scenes"]==orig["scenes"]:
                    try:tl=sound.schedule(ep,jobs,series.read(prev))
                    except ValueError:pass
            mode="Saved timing" if tl else "Estimated action timing"
            sound.master(tl or sound.schedule(ep,jobs),ep,dest)
        return dict(ok=True,url="/listen/"+key,mode=mode)
    finally:audio_lock.release()
from blockadox import tools, cinema  # noqa: E402
from blockadox.sequencing.story import STORY_HELP, StoryError, parse  # noqa: E402
from blockadox.validate.episode_check import SFX, check, env_names  # noqa: E402

ROOT, PORT = tools.ROOT, 8765
EPISODES = ROOT / "episodes"
def cast():
    return json.loads((ROOT / "assets" / "characters" / "cast.json").read_text(encoding="utf-8"))


def meta():
    envs = {}
    for f in sorted((ROOT / "assets" / "environments").glob("*.json")):
        marks, ids = env_names(f.stem)
        seats = sorted(i for i in ids if any(k in i for k in ("chair", "sofa", "bench", "stool", "bed", "student")))
        envs[f.stem] = {"marks": sorted(marks), "props": sorted(ids), "seats": seats}
    c = cast()
    chars = {n: {"color": v.get("subtitle_color", [1, 1, 1]),
                 "voice": local.CAST.get(n,"am_michael")}
             for n, v in c.items()}
    eps = sorted(p.stem for p in EPISODES.glob("*.json"))
    return {"tracks":sound.MUSIC,"rooms":sound.ROOMS,"sounds":sound.FX,"voices":local.VOICES,"styles":list(cinema.STYLES),"shots":list(cinema.SHOTS),"characters": chars, "environments": envs, "episodes": eps, "help": STORY_HELP, "sfx": sorted(SFX),
            "piper": tools.piper_ok()}


def build_episode(req):
    """story text or JSON -> (name, episode dict); raises ValueError with readable text."""
    name = re.sub(r"[^a-z0-9_]+", "_", req.get("name", "").strip().lower()).strip("_")
    if not name:
        raise ValueError("Give the episode a file name (letters, numbers, _).")
    src = req.get("story", "").strip()
    if src.startswith("{"):
        try:
            ep = json.loads(src)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON error line {e.lineno}: {e.msg}") from None
    else:
        ep = parse(src, [c.lower() for c in req.get("characters", [])] or None)
    if req.get("music") is not None:
        ep.setdefault("audio", {})["music"] = req["music"] or None
    if req.get("engine"):
        ep.setdefault("audio", {})["engine"] = req["engine"]
    if req.get("mixer"):
        ep.setdefault("audio",{}).update(req["mixer"])
    if req.get("cinema"):
        ep.setdefault("cinema",{}).update(req["cinema"])
    if req.get("series"):
        if ep.get("series") and ep["series"]!=req["series"]:
            raise ValueError("The script belongs to another series. Select it before continuing.")
        ep.update(series=req["series"],season=req["season"],episode=req["episode"],target_seconds=req.get("target",75))
        ep["social"]=req.get("social",ep.get("social",{}))
    if ep.get("series"):
        book=series.read(series.BOOKS/(series.slug(ep["series"])+".json"))
        if not book:raise ValueError("Create the series bible first.")
        series.structure(ep)
        series.bind(ep,book,cast())
    for name_,c in ep.get("characters",{}).items():
        series.slug(name_)
        if c.get("voice",c.get("preset",name_)) not in cast():raise ValueError("Unknown voice for "+name_)
    sound.validate(ep)
    for i,sc in enumerate(ep.get("scenes",[]),1):
        if not sc.get("cast") or not sc.get("beats"):raise ValueError(f"Scene {i} needs cast and beats.")
        for j,b in enumerate(sc["beats"],1):
            for field in ("pause","dur","delay"):
                if field in b and (type(b[field]) not in (float,int) or not 0<=b[field]<=90):
                    raise ValueError(f"Scene {i} beat {j}: check {field} in seconds.")
    problems = check(ep, cast())
    if problems:
        raise ValueError("\n".join(problems))
    return name, ep


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, obj, code=200, ctype="application/json"):
        body = obj.encode() if isinstance(obj, str) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/listen/"):
            parts=self.path.split("/")[2:]
            if len(parts)==1 and re.fullmatch("[a-f0-9]{32}",parts[0]):
                path=tools.OUTPUT_ROOT/"cache"/"auditions"/(parts[0]+".wav")
            elif len(parts)==2:
                try:path=sound.asset(*parts)
                except ValueError:return self.send_error(404)
            else:return self.send_error(404)
            if not path.is_file():return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type","audio/wav")
            self.send_header("Content-Length",str(path.stat().st_size))
            self.end_headers()
            try:self.wfile.write(path.read_bytes())
            except (BrokenPipeError,ConnectionResetError):pass
            return
        if self.path=="/api/dashboard":
            return self.send(dict(books=[series.read(p) for p in sorted(series.BOOKS.glob("*.json"))],
                powers=list(prod.powers.POWERS),animations=sorted(prod.ACTIONS),tones=sorted(prod.TONES),emotions=sorted(prod.EMOTIONS),
                root=str(prod.BASE),platforms=prod.PLATFORMS,episodes=[p.stem for p in sorted(EPISODES.glob("*.json"))]))
        if self.path.startswith("/media/"):
            try:v=Path(prod.find(self.path.split("/")[-1])["video"])
            except ValueError:return self.send_error(404)
            if not v.exists() or not any(x.resolve() in v.resolve().parents for x in (prod.BASE,ROOT/'Pilot')):return self.send_error(404)
            total=v.stat().st_size
            r=re.fullmatch(r"bytes=(\d+)-(\d*)",self.headers.get("Range",""))
            a=int(r[1]) if r else 0
            b=min(total-1,int(r[2])) if r and r[2] else total-1
            if b<a:return self.send_error(416)
            self.send_response(206 if r else 200)
            self.send_header("Content-Type","video/mp4")
            self.send_header("Accept-Ranges","bytes")
            if r:self.send_header("Content-Range",f"bytes {a}-{b}/{total}")
            self.send_header("Content-Length",str(b-a+1))
            self.end_headers()
            with v.open("rb") as f:
                f.seek(a)
                try:
                    while a<=b:
                        chunk=f.read(min(262144,b-a+1))
                        if not chunk:break
                        self.wfile.write(chunk)
                        a+=len(chunk)
                except (BrokenPipeError,ConnectionResetError):pass
            return
        if self.path == "/":
            return self.send((Path(__file__).with_name("studio.html")).read_text(encoding="utf-8"), ctype="text/html")
        if self.path == "/api/meta":
            return self.send(meta())
        if self.path == "/api/status":
            return self.send(prod.status())
        if self.path.startswith("/api/load?name="):
            n = re.sub(r"[^a-z0-9_]", "", self.path.split("=", 1)[1])
            story = EPISODES / f"{n}.story.txt"
            text = story.read_text(encoding="utf-8") if story.exists() and (not (EPISODES/f"{n}.json").exists() or story.stat().st_mtime_ns>=(EPISODES/f"{n}.json").stat().st_mtime_ns) else \
                (EPISODES / f"{n}.json").read_text(encoding="utf-8")
            saved=EPISODES / f"{n}.json"
            cfg=json.loads(saved.read_text(encoding="utf-8")).get("cinema",{}) if saved.exists() else {}
            return self.send({"name": n, "story": text,"cinema":cfg,"data":series.read(saved,{})})
        self.send({"error": "not found"}, 404)

    def do_POST(self):
        if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"):
            return self.send({"error": "forbidden"}, 403)
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if self.path=="/api/audio":return self.send(audition(req))
            if self.path=="/api/bible":
                with prod.lock:return self.send(dict(ok=True,book=series.save(req,cast())))
            if self.path=="/api/queue":
                prod.control(req["id"],req["op"])
                return self.send(dict(ok=True))
            if self.path=="/api/export":
                return self.send(dict(ok=True,path=prod.export(req)))
            if self.path=="/api/storage":
                which=req.get("folder","episodes")
                if which not in ("episodes","exports","cache","production"):raise ValueError("Unknown folder")
                folder=tools.output_dir(which)
                if req.get("open"):os.startfile(folder)
                else:return self.send(dict(ok=True,gb=round(sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())/1e9,3)))
                return self.send(dict(ok=True))
            if self.path == "/api/check":
                name, ep = build_episode(req)
                beats = sum(len(s["beats"]) for s in ep["scenes"])
                lines = sum(1 for s in ep["scenes"] for b in s["beats"] if "say" in b)
                return self.send({"ok": True, "data":ep, **series.plan(ep), "summary": f"{len(ep['scenes'])} scene(s), {beats} beats, "
                                                         f"{lines} lines, cast: {', '.join(ep['characters'])}"})
            if self.path in ("/api/generate","/api/save"):
                name,ep=build_episode(req)
                return self.send(dict(ok=True,id=prod.stage(name,ep,req,self.path.endswith("generate"))))
            if self.path == "/api/cancel":
                for j in prod.jobs():
                    if j["state"]=="running":prod.control(j["id"],"cancel")
                return self.send({"ok":True})
            if self.path == "/api/open":
                v = Path(prod.status().get("progress", {}).get("video", ""))
                if v.is_file() and tools.OUTPUT_ROOT in v.parents:
                    os.startfile(v)
                    return self.send({"ok": True})
                raise ValueError("No finished video yet.")
            if self.path == "/api/folder":
                os.startfile(tools.output_dir("completed"))
                return self.send({"ok": True})
        except (RuntimeError,KeyError,IndexError,AttributeError,TypeError,ValueError,StoryError,OSError,subprocess.SubprocessError) as e:
            return self.send({"ok": False, "error": ("Check the JSON fields near " if isinstance(e,(KeyError,TypeError,AttributeError,IndexError)) else "")+str(e)})
        self.send({"error": "not found"}, 404)


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0 if "--smoke" in sys.argv else PORT), H)
    if "--smoke" in sys.argv:
        from http.client import HTTPConnection
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        try:
            for endpoint in ("/","/api/meta","/api/dashboard","/api/status"):
                client=HTTPConnection("127.0.0.1",srv.server_port,timeout=20)
                client.request("GET",endpoint)
                reply=client.getresponse()
                assert reply.status==200 and reply.read()
                client.close()
            print("Studio startup OK")
        finally:
            srv.shutdown()
            srv.server_close()
        return
    prod.start()
    url = f"http://127.0.0.1:{PORT}"
    print(f"BLOCKADOX Studio running at {url}  (Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


if __name__ == "__main__":
    main()
