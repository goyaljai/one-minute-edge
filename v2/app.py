"""The private Studio v3 portal. All routes and cookies live under /v3."""
from contextlib import nullcontext
from datetime import timedelta
from hashlib import sha256
import hmac
import re
import secrets
from tempfile import SpooledTemporaryFile
from zipfile import ZipFile

from flask import (Blueprint, Flask, abort, jsonify, redirect, render_template,
                   request, send_file, session, url_for)
from itsdangerous import URLSafeTimedSerializer, BadData

from artwork import change_asset
from brand_kit import build as build_brand_kit, preset_logo
from branding import MAX_BYTES, current_logo, logo_id, logo_path, normalize_logo, save_logo
from config import Settings
from jobs import approve_stills, lock, lookup, read, render_fingerprint
from editor import edit_script, jobs_for_owner, rating, revise, scene_request, submit, version
from timeline import schedule
from critic import DIMENSIONS
from companions import timestamp
from pairing import ticket
from jobs import job_app, pending_owner_repair, require_writable, writable_job
from allowance import latest
from queue_view import activity, collections, repair_summary
from corrections import edition,edition_settings
from promotion import promoted_edition
from posters import preview

MATERIAL = {"recording_script.md":"Recording guide","captions.srt":"Captions",
            "sources.json":"Sources","post.txt":"Post copy"}
LINK_SECONDS=7*24*3600


def preview_signer(secret):
    return URLSafeTimedSerializer(secret, salt="v3-private-film-preview")


def create_app(config=None):
    config = config or Settings.load()
    config.prepare()
    app = Flask(__name__,static_folder=None)
    app.config.update(SECRET_KEY=config.secret, SESSION_COOKIE_NAME="edge_studio_v3",
                      SESSION_COOKIE_PATH=config.prefix, SESSION_COOKIE_SECURE=True,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                      PERMANENT_SESSION_LIFETIME=timedelta(days=7 if config.preview else 30), SESSION_REFRESH_EACH_REQUEST=False,
                      MAX_CONTENT_LENGTH=16384)
    app.jinja_env.globals["private_preview"]=bool(config.preview)
    app.jinja_env.globals["clock"]=timestamp
    if config.prefix=="/v3/owner":
        app.config["SESSION_COOKIE_NAME"]="edge_studio_v3_owner"
    web = Blueprint("studio",__name__,url_prefix=config.prefix,static_folder="static")

    @app.context_processor
    def weekly_usage():
        return dict(allowance=latest(config) if session.get("authenticated") and not config.preview else None)

    @app.after_request
    def security(response):
        response.headers.update({"Cache-Control":"private, no-store", "Referrer-Policy":"no-referrer",
                                 "X-Content-Type-Options":"nosniff",
                                 "Content-Security-Policy":"default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        if request.endpoint=="studio.poster" and response.status_code in {200,304}:
            response.headers["Cache-Control"]="private, max-age=3600"
        return response

    @web.url_defaults
    def edition_links(endpoint,values):
        if request.args.get("edition") in {"corrected","original"} and endpoint in {
                "studio.job_page","studio.video","studio.still","studio.material",
                "studio.download_all","studio.job_state","studio.job_asset","studio.poster"}:
            values.setdefault("edition",request.args["edition"])

    @web.before_request
    def authorize():
        if request.endpoint in {"studio.static","studio.health"}:
            return
        if request.endpoint=="studio.accept" and not config.preview and session.get("authenticated"):
            request.max_content_length=65536
        if request.endpoint=="studio.brand" and not config.preview and session.get("authenticated"):
            request.max_content_length=MAX_BYTES+16384
            request.max_form_parts=4
        if request.method=="POST":
            token=session.get("csrf")
            if not token or not hmac.compare_digest(request.form.get("csrf","").encode(), token.encode()):
                abort(403)
        if request.endpoint not in {"studio.home","studio.login","studio.motion_review"} and not session.get("authenticated"):
            abort(401)
        if config.preview:
            if request.method not in {"GET","HEAD"} and request.endpoint not in {"studio.login","studio.logout"}:
                abort(403)
            if request.endpoint not in {"studio.home","studio.login","studio.logout","studio.library",
                    "studio.thumbnail","studio.job_page","studio.video","studio.material","studio.still","studio.poster","studio.job_state",
                    "studio.motion_review","studio.motion_file"}:
                abort(404)

    @web.get("/health")
    def health():
        return jsonify(service="studio-v3")

    @web.get("/")
    def home():
        session.setdefault("csrf",secrets.token_hex(24))
        if not session.get("authenticated"):
            return render_template("studio.html",page="login")
        if config.preview:
            return redirect(url_for("studio.job_page",ident=config.preview),303)
        return render_template("studio.html",page="owner",params={},product=config.app,nonce=secrets.token_hex(16),
                               shelf=collections(config,jobs_for_owner(config)))

    @web.get("/guide")
    def guide():
        return render_template("studio.html",page="guide")

    @web.get("/api/allowance")
    def account_meter():
        return jsonify(latest(config))

    @web.get("/videos")
    def videos():
        return render_template("studio.html",page="videos",shelf=collections(config,jobs_for_owner(config)))

    @web.post("/session")
    def login():
        approved=hmac.compare_digest(request.form.get("access","").encode(),config.access.encode())
        if not config.preview and request.form.get("pair"):
            approved=ticket(config,consume=request.form["pair"])
            if not approved:
                return render_template("studio.html",page="login",expired=True),401
        if config.preview and request.form.get("preview"):
            try:
                approved=preview_signer(config.secret).loads(request.form["preview"],max_age=LINK_SECONDS)==config.preview
            except BadData:
                approved=False
            if not approved:
                return render_template("studio.html",page="login",expired=True),401
        if not approved:
            abort(401)
        motion=config.preview and session.get("openStudy")
        session.clear()
        session.update(authenticated=True,csrf=secrets.token_hex(24))
        session.permanent=True
        return redirect(url_for("studio.motion_review" if motion else "studio.home"),303)

    @web.post("/devices")
    def devices():
        return render_template("studio.html",page="devices",pair_link=url_for("studio.home")+"#pair="+ticket(config))

    @web.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("studio.home"),303)

    @web.post("/jobs")
    @web.post("/jobs/<ident>/brief")
    def new_job(ident=None):
        try:
            job=submit(config,request.form,job_path(ident) if ident else None)
        except ValueError as exc:
            return problem(exc,ident)
        return redirect(url_for("studio.job_page",ident=job.name),303)

    def problem(error,ident=None):
        return render_template("studio.html",page="problem",message=str(error),ident=ident),409

    def job_path(ident):
        if config.preview and ident!=config.preview:
            abort(404)
        try:
            if request.method == "POST" and request.endpoint != "studio.revise_job":
                require_writable(lookup(config,ident))
            if request.args.get("edition")=="corrected":
                if config.preview or request.method not in {"GET","HEAD"}:
                    abort(403)
                if (lookup(config,ident)/"promotion.json").is_file():
                    return promoted_edition(config,ident)
                return edition(config,ident)
            if request.args.get("edition") not in {None,"original"}:
                abort(400)
            if request.method in {"GET","HEAD"} and not config.preview and request.args.get("edition")!="original":
                promoted=promoted_edition(config,ident)
                if promoted is not None:
                    return promoted
            return lookup(config,ident)
        except KeyError:
            abort(404)
        except ValueError as exc:
            abort(409,description=str(exc))

    def motion_dir():
        if not config.preview:
            abort(404)
        directory=job_path(config.preview)/"motion"
        if directory.resolve()!=directory or not (directory/"proof.json").is_file():
            abort(404)
        return directory

    @web.get("/motion/")
    def motion_review():
        directory=motion_dir()
        if not session.get("authenticated"):
            session.setdefault("csrf",secrets.token_hex(24))
            session["openStudy"]=True
            return render_template("studio.html",page="login")
        return render_template("studio.html",page="motion",proof=read(directory/"proof.json"))

    @web.get("/motion/<filename>")
    def motion_file(filename):
        directory=motion_dir()
        if not re.fullmatch(r"motion\.mp4|still-[1-9]\.png",filename):
            abort(404)
        path=directory/filename
        if path.resolve()!=path or not path.is_file():
            abort(404)
        return send_file(path,as_attachment=request.args.get("download")=="1",conditional=True)

    @web.route("/brand",defaults={"ident":None},methods=["GET","POST"])
    @web.route("/jobs/<ident>/brand",methods=["GET","POST"])
    def brand(ident):
        folder=job_path(ident) if ident else config.data
        if ident and not writable_job(folder):
            abort(409,description="Inherited jobs are read-only")
        def page(error=None):
            return render_template("studio.html",page="brand",ident=ident,
                                   logo=logo_id(folder),default=logo_id(config.data),
                                   app_name=job_app(folder,config)["name"] if ident else config.app["name"],error=error,
                                   designed_logo=not ident and logo_id(folder)==sha256(preset_logo()).hexdigest()), 422 if error else 200
        with lock(folder/("state.lock" if ident else "logo.lock")):
            if ident and read(folder/"state.json")["stage"] not in {"brief","script"}:
                abort(409,description="Only unapproved scripts can change their logo.")
            if request.method=="GET":
                return page()
            if request.form.get("version","")!=(logo_id(folder) or ""):
                return page("The logo changed on another device. Check it and try again.")
            action=request.form.get("operation")
            if action=="upload":
                file=request.files.get("logo")
                if file is None or not file.filename:
                    return page("Choose a logo first.")
                try:
                    content=normalize_logo(file.stream)
                except ValueError as exc:
                    return page(str(exc))
            elif action=="designed" and not ident:
                content=preset_logo()
            elif action=="reset" and ident:
                content=current_logo(config.data)
            elif action=="remove" and not ident:
                content=None
            else:
                abort(400)
            save_logo(folder,content)
        return redirect(url_for("studio.brand",ident=ident,saved=1),303)

    @web.get("/brand/kit.zip")
    def brand_kit():
        with lock(config.data/"logo.lock"):
            try:
                path,name=build_brand_kit(config.data,config.app["name"])
            except (ValueError,FileNotFoundError) as exc:
                abort(409,description=str(exc))
        return send_file(path,mimetype="application/zip",as_attachment=True,download_name=name,conditional=True)

    @web.get("/brand/designed.png")
    def designed_logo():
        from io import BytesIO
        return send_file(BytesIO(preset_logo()),mimetype="image/png")

    @web.get("/brand/logo.png", defaults={"ident":None})
    @web.get("/jobs/<ident>/brand/logo.png")
    def show_logo(ident):
        target=logo_path(job_path(ident) if ident else config.data)
        if not target.is_file():
            abort(404)
        return send_file(target,mimetype="image/png")

    @web.get("/jobs/<ident>")
    def job_page(ident):
        job=job_path(ident)
        inherited=not config.preview and not writable_job(job)
        state=read(job/"state.json")
        corrected=job.parent==edition_settings(config).data/"jobs" if not config.preview else False
        superseded=(not corrected and (job/"promotion.json").is_file())
        other=edition_settings(config).data/"jobs"/ident if not config.preview else None
        correction_state=read(other/"state.json") if other and (other/"state.json").is_file() else None
        def field(name,default=None):
            path=job/(name+'.json')
            return read(path) if path.is_file() else default
        params=field("request",{})
        selected=field("approval",field("selection",{"hook":0}))["hook"]
        writing=field("writing",{})
        scenes=field("scenes",{}).get("scenes",[])
        substitutes=[]
        if not config.preview and state["stage"] in {"draft","review","ready","complete"}:
            for path in sorted((job/"assets").glob("*/asset.json")):
                if path.resolve()!=path:
                    continue
                meta=read(path)
                if meta.get("fallback"):
                    substitutes.append((meta.get("kind","image"),meta.get("requestSubject") or path.parent.name))
        duration=None
        if state["stage"]=="script" and not inherited:
            duration=sum(n for _,n in schedule(writing,selected,config.wps))
        return render_template("studio.html",page="job",state=state,writing=writing,inherited=inherited,
                               product=job_app(job,config),substitutes=substitutes,
                               activity=activity(edition_settings(config) if corrected else config,job,state),
                               corrected=corrected,superseded=superseded,correction_state=correction_state,
                               visual_verdict=field("visual-verdict"),
                               repairs=None if config.preview else repair_summary(job,state["stage"]),
                               brief=field("brief",params),params=params,selected=selected,scenes=scenes,
                               duration=duration,dimensions=DIMENSIONS,rating=field("rating",{}),
                               has_motion=config.preview and (job/"motion/proof.json").is_file(),
                               edit_version=None if config.preview or inherited else version(job),
                               previews=read(job/"previews.json") if (job/"previews.json").is_file() and not pending_owner_repair(job) else [],
                               version=render_fingerprint(job,config) if state["stage"]=="stills" and not (config.preview or inherited) else None,
                               assessment=read(job/"review.json")["assessment"] if (job/"review.json").is_file() else None,
                               material={file:title for file,title in MATERIAL.items()
                                         if (job/file).is_file()} if (job/"verification.json").is_file() else {},
                               progress=read(job/"progress.json") if (job/"progress.json").is_file() else None,
                               has_logo=(job/"logo.png").is_file() or state.get("hasLogo",False))

    @web.post("/jobs/<ident>/approve")
    def accept(ident):
        try:
            edit_script(job_path(ident),request.form,config)
        except ValueError as exc:
            return problem(exc,ident)
        return redirect(url_for("studio.job_page",ident=ident),303)

    @web.post("/jobs/<ident>/revise")
    def revise_job(ident):
        job=revise(config,job_path(ident))
        return redirect(url_for("studio.job_page",ident=job.name),303)

    @web.post("/jobs/<ident>/rating")
    def score(ident):
        try:
            rating(job_path(ident),request.form,config)
        except ValueError as exc:
            return problem(exc,ident)
        return redirect(url_for("studio.job_page",ident=ident),303)

    @web.post("/jobs/<ident>/scenes")
    def change_scene(ident):
        try:
            scene_request(job_path(ident),request.form)
        except ValueError as exc:
            return problem(exc,ident)
        return redirect(url_for("studio.job_page",ident=ident),303)

    @web.get("/jobs/<ident>/scenes/<int:index>.png")
    def scene_image(ident,index):
        job=job_path(ident)
        if read(job/"state.json")["stage"]!="scene_review":
            abort(404)
        entries=read(job/"preflight/scenes.json")
        if index>=len(entries):
            abort(404)
        name=entries[index]["file"]
        if not re.fullmatch(r"(hook|diagnosis|result|[0-9]+)\.png",name):
            abort(404)
        path=job/"preflight"/name
        if path.resolve()!=path or not path.is_file():
            abort(404)
        return send_file(path)

    @web.get("/api/jobs/<ident>")
    def job_state(ident):
        job=job_path(ident)
        state=read(job/"state.json")
        live=activity(edition_settings(config) if request.args.get("edition")=="corrected" else config,job,state)
        if live:
            state["revision"]=live["revision"]
        if (job/"progress.json").is_file():
            state["progress"]=read(job/"progress.json")
        return jsonify(state)

    def preview_path(ident):
        job=job_path(ident)
        if pending_owner_repair(job):
            abort(404)
        return job

    @web.get("/jobs/<ident>/art/<slot>.png")
    def job_asset(ident,slot):
        job=preview_path(ident)
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}",slot):
            abort(404)
        path=job/"assets"/slot/"preview.png"
        if path.resolve()!=path or not path.is_file() or not (path.parent/"asset.json").is_file():
            abort(404)
        return send_file(path,mimetype="image/png")

    @web.post("/jobs/<ident>/approve-stills")
    def accept_stills(ident):
        try:
            approve_stills(job_path(ident),config,request.form.get("version",""))
        except ValueError as exc:
            abort(409,description=str(exc))
        return redirect(url_for("studio.job_page",ident=ident),303)

    @web.get("/jobs/<ident>/video.mp4")
    def video(ident):
        job=job_path(ident)
        if read(job/"state.json")["stage"] not in {"draft","review","ready","complete"}:
            abort(404)
        target=job/"video.mp4"
        if not target.is_file() or target.resolve()!=target:
            abort(404)
        return send_file(target,mimetype="video/mp4",as_attachment=request.args.get("download")=="1",
                         download_name="video.mp4",conditional=True)

    @web.get("/jobs/<ident>/<role>.png")
    def still(ident,role):
        job=preview_path(ident)
        if role not in {"hook","diagnosis","result"} or not (job/"previews.json").is_file():
            abort(404)
        return send_file(job/(role+".png"))

    @web.get("/jobs/<ident>/previews/<role>.webp")
    def poster(ident,role):
        job=preview_path(ident)
        try:
            target=preview(job,role,cache=not config.preview and writable_job(job))
        except (FileNotFoundError,ValueError):
            abort(404)
        return send_file(target,mimetype="image/webp",conditional=True)

    @web.get("/jobs/<ident>/material/<name>")
    def material(ident,name):
        job=job_path(ident)
        if (name not in MATERIAL or read(job/"state.json")["stage"] not in {"draft","review","ready","complete"} or
            not (job/"verification.json").is_file()):
            abort(404)
        target=job/name
        if not target.is_file() or target.resolve()!=target:
            abort(404)
        return send_file(target,as_attachment=True,download_name=name)

    @web.get("/jobs/<ident>/all.zip")
    def download_all(ident):
        job=job_path(ident)
        files=[job/n for n in ("video.mp4",*MATERIAL)]
        if (read(job/"state.json")["stage"] not in {"draft","ready","review","complete"}
                or not (job/"verification.json").is_file()
                or any(not f.is_file() or f.resolve()!=f for f in files)):
            abort(404)
        output=SpooledTemporaryFile(max_size=1024**2,dir=config.data/"tmp")
        try:
            with ZipFile(output,"w") as bundle:
                for file in files:
                    bundle.write(file,file.name)
            output.seek(0)
            return send_file(output,mimetype="application/zip",as_attachment=True,
                             download_name="studio-"+ident[:8]+".zip")
        except Exception:
            output.close()
            raise

    def entry(ident):
        folder=config.data/"library"/ident
        if (not re.fullmatch(r"[a-f0-9]{20}-[0-9]+",ident) or folder.resolve()!=folder or
                not (folder/"asset.json").is_file()):
            abort(404)
        return folder

    @web.get("/library")
    def library():
        with lock(config.data/"library.lock") if not config.preview else nullcontext():
            assets=[read(p/"asset.json") for p in (config.data/"library").iterdir()
                    if not p.is_symlink() and (p/"asset.json").is_file()]
        term=request.args.get("q","").strip().casefold()[:80]
        found=[a for a in assets if term in " ".join([a["subject"],a.get("kind","image"),*a["tags"]]).casefold()]
        return render_template("studio.html",page="library",assets=found,total=len(assets),query=term)

    @web.get("/library/<ident>/preview.png")
    def thumbnail(ident):
        return send_file(entry(ident)/"preview.png")

    @web.post("/library/<ident>/<operation>")
    def manage(ident,operation):
        try:
            change_asset(config,ident,operation)
        except (ValueError, KeyError):
            abort(404)
        return redirect(url_for("studio.library"),303)

    app.register_blueprint(web)
    return app


if __name__ == "__main__":
    settings=Settings.load()
    create_app(settings).run(host="127.0.0.1",port=settings.port)
