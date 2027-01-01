"""Add/remove only the private preview routes in the running Caddy instance.

Legacy transient handoffs only. The production Caddyfile is managed separately.
"""
from copy import deepcopy
import json
import os
import subprocess
import sys

PREFIX="edge-v3-preview-"


def build(current, site, address, remove=False):
    config=deepcopy(current)
    servers=config["apps"]["http"]["servers"]
    matches=[route for server in servers.values() for route in server["routes"]
             if route.get("match")==[{"host":[site]}]]
    if len(matches)!=1 or len(matches[0]["handle"])!=1:
        raise ValueError("Expected one named site")
    routes=matches[0]["handle"][0]["routes"]
    ids={PREFIX+"redirect",PREFIX+"studio"}
    existing={r.get("@id") for r in routes} & ids
    if existing and existing!=ids:
        raise ValueError("Unexpected partial preview configuration")
    routes[:]=[r for r in routes if r.get("@id") not in ids]
    if remove:
        return config
    if any("/v3" in json.dumps(route.get("match")) for route in routes):
        raise ValueError("A separate v3 route already exists")
    fallback=routes[-1]
    if "match" in fallback or "group" not in fallback:
        raise ValueError("Missing exclusive site fallback")
    routes[-1:-1]=[
        {"@id":PREFIX+"redirect","match":[{"path":["/v3"]}],"group":fallback["group"],
         "handle":[{"handler":"static_response","status_code":308,"headers":{"Location":["/v3/"]}}]},
        {"@id":PREFIX+"studio","match":[{"path":["/v3/*"]}],"group":fallback["group"],
         "handle":[{"handler":"reverse_proxy","upstreams":[{"dial":address+":8483"}]}]}]
    return config


def owner_routes(current,site,address,remove=False):
    config=deepcopy(current)
    matches=[r for server in config["apps"]["http"]["servers"].values()
             for r in server["routes"] if r.get("match")==[{"host":[site]}]]
    if len(matches)!=1 or len(matches[0]["handle"])!=1:
        raise ValueError("Expected one named preview site")
    routes=matches[0]["handle"][0]["routes"]
    ids={"edge-v3-owner-redirect","edge-v3-owner-studio"}
    found=[r for r in routes if r.get("@id") in ids]
    if found and (len(found)!=2 or {r["@id"] for r in found}!=ids):
        raise ValueError("Unexpected owner route configuration")
    routes[:]=[r for r in routes if r.get("@id") not in ids]
    if remove:
        return config
    anchor=[i for i,r in enumerate(routes) if r.get("@id")==PREFIX+"studio"]
    if len(anchor)!=1 or any("/v3/owner" in json.dumps(r.get("match")) for r in routes):
        raise ValueError("Verify the private preview route first")
    i=anchor[0]
    shared=routes[i]["group"]
    routes[i:i]=[
        {"@id":"edge-v3-owner-redirect","match":[{"path":["/v3/owner"]}],"group":shared,
         "handle":[{"handler":"static_response","status_code":308,"headers":{"Location":["/v3/owner/"]}}]},
        {"@id":"edge-v3-owner-studio","match":[{"path":["/v3/owner/*"]}],"group":shared,
         "handle":[{"handler":"reverse_proxy","upstreams":[{"dial":address+":8484"}]}]}]
    return config


def call(command, config=None):
    payload=json.dumps(config).encode() if config is not None else None
    result=subprocess.run(["docker","exec","-i",os.environ["PREVIEW_PROXY"],*command],
                          input=payload, capture_output=True,timeout=25)
    if result.returncode:
        raise RuntimeError(f"{command[:2]} failed, exit {result.returncode}")
    return result.stdout


def active():
    return json.loads(call(["wget","-T","5","-t","1","-qO-","http://127.0.0.1:2019/config/"]))


def apply(mode):
    owner=mode.startswith("owner-")
    mode=mode.removeprefix("owner-")
    modify=owner_routes if owner else build
    if mode not in ("check","enable","remove"):
        raise ValueError("Use check, enable or remove")
    site=os.environ["PREVIEW_SITE"]
    address=os.environ["PREVIEW_BIND"]
    current=active()
    for server in current["apps"]["http"]["servers"].values():
        for route in server["routes"]:
            if route.get("match")==[{"host":[site]}] and any(
                    marker in json.dumps(route) for marker in ("/v2/start.js", "/v3/start.js")):
                raise ValueError("Production Studio routes are persistent. See deploy/README.md.")
    proposed=modify(current,site,address,mode=="remove")
    if mode!="remove":
        route="8484/v3/owner" if owner else "8483/v3"
        health=json.loads(call(["wget","-T","4","-t","1","-qO-",f"http://{address}:{route}/health"]))
        if health!={"service":"studio-v3"}:
            raise ValueError("Unexpected upstream")
    if modify(proposed,site,address,True)!=modify(current,site,address,True):
        raise ValueError("Other routes would change")
    call(["caddy","validate","--config","-"],proposed)
    if mode!="check" and current!=proposed:
        if active()!=current:
            raise ValueError("Caddy changed during validation. Recheck the active configuration.")
        call(["caddy","reload","--config","-"],proposed)
        if active()!=proposed:
            raise RuntimeError("Live Caddy config requires inspection")
    print("Preview route",mode,"OK")


if __name__=="__main__":
    apply(sys.argv[1])
