"""Stands in for glab and gh in the tests: issues and merge requests in a JSON file.

Usage: fake_forge.py gitlab|github <the CLI's own arguments>. The file is AGENTIC_FAKE_FORGE_DB.
AGENTIC_FAKE_FORGE_FAIL makes every call fail, as an unreachable forge would.
"""
import json
import os
import sys


def opt(args, *names):
    for name in names:
        if name in args:
            return args[args.index(name) + 1]
    return None


def main(argv):
    if os.environ.get("AGENTIC_FAKE_FORGE_FAIL"):
        print("connection refused", file=sys.stderr)
        return 1
    kind, args = argv[0], argv[1:]
    path = os.environ["AGENTIC_FAKE_FORGE_DB"]
    db = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {"issues": {}, "mrs": {}, "calls": []}
    db["calls"].append(args)
    if args[0] == "api":  # GitLab's REST API: the project's settings and runners
        target = args[-1].split("?")[0]
        runners = db.get("runners", [{"id": 1, "tag_list": [], "run_untagged": True}])
        if target.endswith("/runners"):
            out = json.dumps([{"id": r["id"], "active": True} for r in runners])
        elif target.startswith("runners/"):
            out = json.dumps(next(r for r in runners if str(r["id"]) == target.split("/")[1]))
        else:
            out = json.dumps({"only_allow_merge_if_pipeline_succeeds": db.get("pipelines_must_succeed", True)})
        sys.stdout.write(out)
        return 0
    obj, verb = args[0], args[1]
    base = "https://forge.example/group/repo"
    out = ""
    if obj == "issue" and verb == "create":
        n = str(len(db["issues"]) + 1)
        db["issues"][n] = {"title": opt(args, "-t"), "body": opt(args, "-d", "-b") or "", "state": "open"}
        out = f"{base}/-/issues/{n}\n" if kind == "gitlab" else f"{base}/issues/{n}\n"
    elif obj == "issue" and verb == "view":
        issue = db["issues"][args[2]]
        data = {"title": issue["title"], ("description" if kind == "gitlab" else "body"): issue["body"]}
        out = json.dumps(data)
    elif obj == "issue" and verb == "close":
        db["issues"][args[2]]["state"] = "closed"
    elif obj == "issue" and verb in ("update", "edit"):
        db["issues"][args[2]]["body"] = opt(args, "-d", "--body")
    elif obj in ("mr", "pr") and verb == "create":
        n = str(len(db["mrs"]) + 1)
        gitlab = kind == "gitlab"
        db["mrs"][n] = {"source": opt(args, "-s" if gitlab else "--head"), "target": opt(args, "-b" if gitlab else "--base"),
                        "title": opt(args, "-t"), "body": opt(args, "-d" if gitlab else "-b"), "state": "opened"}
        out = f"{base}/-/merge_requests/{n}\n" if kind == "gitlab" else f"{base}/pull/{n}\n"
    elif obj in ("mr", "pr") and verb == "view":
        mr = db["mrs"][args[2]]
        status = mr.get("pipeline", "success")  # tests set "running", "failed" or "none"
        if kind == "gitlab":
            pipeline = None if status == "none" else {"status": status, "sha": mr.get("pipeline_sha", "")}
            out = json.dumps({"description": mr["body"], "head_pipeline": pipeline})
        else:
            checks = [] if status == "none" else [{"conclusion": {"success": "SUCCESS", "failed": "FAILURE"}.get(status, ""),
                                                   "status": "IN_PROGRESS"}]
            out = json.dumps({"body": mr["body"], "statusCheckRollup": checks, "headRefOid": mr.get("pipeline_sha", "")})
    elif obj in ("mr", "pr") and verb == "edit":
        db["mrs"][args[2]]["body"] = opt(args, "-d", "--body", "-b")
    elif obj in ("mr", "pr") and verb == "merge":
        mr = db["mrs"][args[2]]
        mr["state"], mr["sha"] = "merged", opt(args, "--sha", "--match-head-commit")
    else:
        print(f"fake forge: unsupported {args}", file=sys.stderr)
        return 1
    json.dump(db, open(path, "w", encoding="utf-8"))
    sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
