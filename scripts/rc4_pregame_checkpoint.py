"""Immutable RC4 Work receipts on rc4-data-test. No credentials are printed."""
import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

REPO = "YCCAGE/NHL-Tactical-Analysis"
BRANCH = "rc4-data-test"
API = "https://api.github.com/repos/" + REPO
KST = ZoneInfo("Asia/Seoul")


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def timestamp(value):
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(t.tzinfo is not None, "timestamp must include offset")
    return t


def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def label(day, payload, now):
    typ = payload["kind"]
    require(payload["date_kst"] == day, "day mismatch")
    observed = timestamp(payload["observed_utc"])
    require(observed <= now and observed.astimezone(KST).date().isoformat() == day,
            "invalid observation time")
    if typ in {"start", "finish"}:
        require(observed.astimezone(KST).hour >= 7, "outside morning Work window")
        ids = payload["eligible_ids"]
        require(isinstance(ids, list) and all(type(i) is int and re.fullmatch(r"\d{10}", str(i)) for i in ids)
                and len(ids) == len(set(ids)), "invalid scope IDs")
        if typ == "finish":
            require(payload["status"] in {"COMPLETE", "PARTIAL", "BLOCKED"}, "bad finish status")
            require(isinstance(payload["saved_ids"], list) and
                    set(payload["saved_ids"]) <= set(ids), "bad saved IDs")
            if payload["status"] == "COMPLETE":
                require(len(ids) == len(payload["saved_ids"]) and set(ids) == set(payload["saved_ids"]),
                        "complete requires all game IDs")
        return typ + ".json"
    require(typ == "game", "unknown record kind")
    gid = str(payload["game_id"])
    require(re.fullmatch(r"\d{10}", gid), "invalid game ID")
    start = timestamp(payload["scheduled_start_utc"])
    local_start = start.astimezone(KST)
    require(local_start.date().isoformat() == day and local_start.hour >= 8, "game outside 08:00 scope")
    # Scheduled puck drop is the conservative cutoff, even in a delayed game.
    require(observed <= now < start and now - observed <= dt.timedelta(minutes=10), "late or stale checkpoint")
    require(payload["official_state"] in {"FUT", "PRE"} and payload["market"] == "REG_3WAY_60",
            "not confirmed pregame regulation 3WAY")
    away, home = payload["away"], payload["home"]
    require(away != home and away != "DRAW" and home != "DRAW" and
            isinstance(away, str) and isinstance(home, str), "invalid teams")
    order = payload["order"]
    require(isinstance(order, list) and len(order) == 3 and set(order) == {away, home, "DRAW"}
            and order[0] == payload["pick"], "invalid three-way order")
    for key in ("away_win_path", "home_win_path", "draw_path", "strongest_counter", "why_first_over_second"):
        require(isinstance(payload[key], str) and bool(payload[key].strip()), "missing " + key)
    require(isinstance(payload["sources"], list) and payload["sources"] and
            all(isinstance(s, str) and s.startswith("https://") for s in payload["sources"]), "missing source URLs")
    require(isinstance(payload["gaps"], list), "gaps must be a list")
    return gid + ".json"


def request(token, route, method="GET", data=None):
    headers = {"Accept": "application/vnd.github+json", "Authorization": "Bearer " + token,
               "User-Agent": "rc4-pregame-checkpoint"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    q = urllib.request.Request(API + route, headers=headers, method=method,
                               data=json.dumps(data).encode() if data is not None else None)
    try:
        with urllib.request.urlopen(q, timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{method} GitHub returned HTTP {exc.code}") from None


def publish(day, payload, api, now=utcnow):
    filename = label(day, payload, now())
    path = f"data/shadow/work-runs/{day}/final-0800KST/checkpoints-v1/{filename}"
    route = "/contents/" + path
    if payload["kind"] == "finish":
        # Verify existence/content for every claimed card on the actual branch.
        for gid in payload["saved_ids"]:
            card_route = route.rsplit("/", 1)[0] + f"/{gid}.json?ref={BRANCH}"
            saved = api(card_route)
            card = json.loads(base64.b64decode(saved["content"]))
            require(card["game_id"] == gid and card["date_kst"] == day and
                    card["kind"] == "game", "finish references invalid game record")
    raw = (json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n").encode()
    # Create-only: do not send an existing blob SHA or overwrite a sealed card.
    require(payload["kind"] != "game" or now() < timestamp(payload["scheduled_start_utc"]),
            "puck-drop deadline passed")
    result = api(route, "PUT", {"message": "RC4 pregame checkpoint " + filename, "branch": BRANCH,
                                "content": base64.b64encode(raw).decode()})
    receipt = result["commit"]
    sha = receipt["sha"]
    reopened = api(route + "?ref=" + urllib.parse.quote(sha, safe=""))
    require(reopened["sha"] == result["content"]["sha"] and
            base64.b64decode(reopened["content"]) == raw, "readback mismatch")
    if payload["kind"] == "game":
        require(timestamp(receipt["committer"]["date"]) < timestamp(payload["scheduled_start_utc"]),
                "commit is too late; do not count")
    proof = {"path": path, "commit": sha, "blob": reopened["sha"], "readback": True}
    if payload["kind"] == "game":
        # Publish the card's pin immediately; the independent verifier need not wait for finish.json.
        sidecar = route.removesuffix(".json") + ".receipt.json"
        proof_raw = json.dumps(proof, sort_keys=True).encode()
        proof_result = api(sidecar, "PUT", {"message": "RC4 readback receipt " + filename,
                                           "branch": BRANCH,
                                           "content": base64.b64encode(proof_raw).decode()})
        proof_reopened = api(sidecar + "?ref=" + proof_result["commit"]["sha"])
        require(base64.b64decode(proof_reopened["content"]) == proof_raw, "receipt readback mismatch")
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("day", help="KST YYYY-MM-DD")
    parser.add_argument("json_file")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    require(dt.date.fromisoformat(args.day).isoformat() == args.day, "invalid day")
    with open(args.json_file, encoding="utf-8") as handle:
        payload = json.load(handle)
    if args.validate_only:
        print(label(args.day, payload, utcnow()))
        return
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        try:
            token = subprocess.check_output(["gh", "auth", "token"], text=True,
                                            stderr=subprocess.DEVNULL, timeout=10).strip()
        except (OSError, subprocess.SubprocessError):
            pass
    require(bool(token), "no existing GitHub CLI credential; use the authorized GitHub connector")
    print(json.dumps(publish(args.day, payload, lambda *parts: request(token, *parts))))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        print(f"RC4 checkpoint failed: {exc}", file=sys.stderr)
        sys.exit(1)
