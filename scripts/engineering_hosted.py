"""GitHub operations for a locally qualified Genetik task. No implicit publication."""

import json
import subprocess

from branch_audit import integration_allowed

REPO = "karlphillip/Genetik"
JOBS = {
    "clang-format18-clang-tidy18", "gcc13-x64-minimum", "gcc13-arm64",
    "clang18-x64-sanitizers", "gcc13-x64-optional-math",
    "python-cp312-x86_64", "python-cp312-aarch64",
}


def command(cwd, *args):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise ValueError(f"{args[0]} {args[1]} failed: {result.stderr[-1500:]}")
    return result.stdout.strip()


def api(task, path):
    return json.loads(command(task["path"], "gh", "api", f"repos/{REPO}/{path}"))


def publish(task):
    path, branch = task["path"], task["branch"]
    allowed = {f"https://github.com/{REPO}", f"git@github.com:{REPO}"}
    urls = command(path, "git", "remote", "get-url", "--push", "--all", "origin").splitlines()
    if len(urls) != 1 or urls[0].removesuffix(".git") not in allowed:
        raise ValueError("unexpected GitHub destination")
    remote = command(path, "git", "ls-remote", "--heads", "origin", f"refs/heads/{branch}")
    observed = remote.split()[0] if remote else None
    if observed and observed not in {task.get("published"), task["head"]}:
        raise ValueError("remote branch changed")
    if task.get("published") and not observed:
        raise ValueError("PR branch disappeared")
    matches = api(task, f"pulls?state=all&head=karlphillip:{branch}&base=main")
    if matches and (len(matches) != 1 or matches[0]["state"] != "open"
                    or matches[0]["number"] != task.get("pr")
                    or matches[0]["head"]["sha"] != observed):
        raise ValueError("ambiguous or closed pull request")
    if task.get("pr") and not matches:
        raise ValueError("previous PR unavailable")
    if observed != task["head"]:
        command(path, "git", "push", "origin", f"{task['head']}:refs/heads/{branch}")
    if matches:
        return matches[0]["number"]
    spec = task["spec"]
    body = (spec["objective"] + "\n\nAcceptance criteria\n\n" + spec["acceptance"]
            + "\n\nLocal checks and separate read-only review passed before publication.\n\n"
            + "\n".join("- `" + " ".join(check) + "`" for check in spec["checks"]))
    url = command(path, "gh", "pr", "create", "--repo", REPO, "--head", branch,
                  "--base", "main", "--title", spec["title"], "--body", body)
    return int(url.rstrip("/").split("/")[-1])


def inspect(task):
    number = task["pr"]
    pr = api(task, f"pulls/{number}")
    if (pr["head"]["sha"] != task["head"] or pr["head"]["ref"] != task["branch"]
            or pr["head"]["repo"]["full_name"] != REPO or pr["base"]["ref"] != "main"):
        raise ValueError("PR identity changed")
    if pr["merged"]:
        return "merged", pr["merge_commit_sha"]
    if pr["state"] != "open" or pr["draft"] or pr["base"]["sha"] != task["base"]:
        raise ValueError("PR closed, draft, or base changed")
    for event in ("push", "pull_request"):
        runs = api(task, f"actions/workflows/ci.yml/runs?event={event}&head_sha={task['head']}")
        if runs["total_count"] != len(runs["workflow_runs"]):
            raise ValueError("truncated workflow inventory")
        eligible = []
        for run in runs["workflow_runs"]:
            if (run["head_sha"] != task["head"] or run["head_branch"] != task["branch"]
                    or run["event"] != event or run["head_repository"]["full_name"] != REPO):
                continue
            if event == "pull_request" and not any(
                    item["number"] == number and item["base"]["sha"] == task["base"]
                    for item in run["pull_requests"]):
                continue
            eligible.append(run)
        if not eligible:
            return "waiting", f"waiting for {event} workflow"
        run = max(eligible, key=lambda item: item["id"])
        if run["status"] != "completed":
            return "waiting", run["html_url"]
        jobs = api(task, f"actions/runs/{run['id']}/jobs?per_page=100")
        if jobs["total_count"] != len(jobs["jobs"]) or not JOBS <= {j["name"] for j in jobs["jobs"]}:
            raise ValueError("missing or truncated hosted job inventory")
        failed = [j for j in jobs["jobs"] if j["conclusion"] != "success"]
        if run["conclusion"] != "success" or failed:
            if not failed or any(j["conclusion"] != "failure" for j in failed):
                raise ValueError(f"hosted checks incomplete: {run['html_url']}")
            return "failed", json.dumps([
                [j["name"], j["html_url"], [s["name"] for s in j["steps"] if s["conclusion"] == "failure"]]
                for j in failed])
    query = """query($number:Int!) {
      repository(owner:"karlphillip",name:"Genetik") {
        pullRequest(number:$number) {
          headRefOid baseRefOid reviewDecision
          reviewThreads(first:100) {
            pageInfo { hasNextPage }
            nodes { isResolved comments(last:1) { nodes { body url } } }
          }
        }
      }
    }"""
    review = json.loads(command(task["path"], "gh", "api", "graphql", "-f", "query=" + query,
                                "-F", f"number={number}"))["data"]["repository"]["pullRequest"]
    threads = review["reviewThreads"]
    if (review["headRefOid"] != task["head"] or review["baseRefOid"] != task["base"]
            or threads["pageInfo"]["hasNextPage"]):
        raise ValueError("incomplete or stale review")
    unresolved = [t["comments"]["nodes"] for t in threads["nodes"] if not t["isResolved"]]
    if unresolved or review["reviewDecision"] in {"CHANGES_REQUESTED", "REVIEW_REQUIRED"}:
        return "attention", json.dumps(unresolved)[:4000] if unresolved else "review required"
    if pr["mergeable"] is not True or pr["mergeable_state"] != "clean":
        return "waiting", "GitHub merge state: " + pr["mergeable_state"]
    return "qualified", "both workflow runs passed and review is clear"


def merge(task, approved_head):
    state, detail = inspect(task)
    if state == "merged":
        return detail
    if not integration_allowed({
        "task_pr_approved": task.get("published") == task["head"],
        "task_merge_approved": approved_head == task["head"],
        "tests_complete": task.get("tested") == task["head"],
        "exact_ci_success": state == "qualified",
        "source_head_unchanged": task.get("reviewed") == task["head"],
        "conflict_free": state == "qualified",
        "review_clear": state == "qualified",
        "scope_verified": task["spec"]["kind"] == "maintenance",
        "compatible": task["compatible"],
        "provenance_known": task["base"] == task.get("qualified_base"),
    }):
        raise ValueError(f"merge refused: {state} {detail}")
    command(task["path"], "gh", "pr", "merge", str(task["pr"]), "--repo", REPO,
            "--merge", "--match-head-commit", approved_head)
    state, detail = inspect(task)
    if state != "merged":
        raise ValueError("merge not confirmed; inspect GitHub before proceeding")
    return detail
