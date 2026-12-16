"""Rewrite the open-source contributions section of README.md.

Finds the user's pull requests to public repositories they don't own, groups
them by project (most-starred first) and writes them between the
OSS:START / OSS:END markers. Closed-without-merge PRs are left out.

Needs GITHUB_TOKEN and GITHUB_USER in the environment.
"""
import json
import os
import re
import urllib.parse
import urllib.request

USER = os.environ["GITHUB_USER"]
TOKEN = os.environ["GITHUB_TOKEN"]
README = "README.md"
# Teammates' hackathon repos and similar: public, but not open-source contributions.
EXCLUDE = {"VanshMomaya7/Forge"}


def api(path: str):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def fetch_prs():
    q = urllib.parse.quote(f"type:pr author:{USER} is:public -user:{USER}")
    prs, page = [], 1
    while True:
        data = api(f"/search/issues?q={q}&sort=created&order=desc&per_page=100&page={page}")
        prs += data["items"]
        if len(data["items"]) < 100 or page == 10:
            return prs
        page += 1


def stars(n: int) -> str:
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


def render(prs) -> str:
    repos = {}
    for pr in prs:
        name = pr["repository_url"].split("/repos/")[1]
        if name in EXCLUDE:
            continue
        merged = bool(pr["pull_request"].get("merged_at"))
        if pr["state"] == "closed" and not merged:
            continue
        repos.setdefault(name, []).append((merged, pr["title"], pr["html_url"], pr["number"]))

    info = {name: api(f"/repos/{name}") for name in repos}
    order = sorted(repos, key=lambda n: (-info[n]["stargazers_count"], n))
    n_merged = sum(m for prs_ in repos.values() for m, *_ in prs_)
    n_open = sum(not m for prs_ in repos.values() for m, *_ in prs_)

    out = [
        f'<p align="center"><b>{n_merged} PRs merged</b> · <b>{n_open} open</b> · '
        f"across <b>{len(repos)} projects</b></p>",
        "",
        "| Project | ⭐ | Merged | Open |",
        "|---|:-:|:-:|:-:|",
    ]
    for name in order:
        desc = (info[name].get("description") or "").split(".")[0].split(" (")[0].strip()
        if len(desc) > 70:
            desc = desc[:67].rstrip() + "…"
        merged = sum(m for m, *_ in repos[name])
        out.append(
            f"| [**{name}**](https://github.com/{name}/pulls?q=author%3A{USER})<br/><sub>{desc}</sub> "
            f"| {stars(info[name]['stargazers_count'])} | {merged or '·'} | {len(repos[name]) - merged or '·'} |"
        )

    out += ["", "<details>", "<summary><b>All pull requests</b></summary>", ""]
    for name in order:
        out.append(f"**{name}**")
        out.append("")
        for merged, title, url, num in sorted(repos[name], key=lambda p: (not p[0], -p[3])):
            badge = "🟣 merged" if merged else "🟢 open"
            out.append(f"- {badge} · [{title}]({url})")
        out.append("")
    out.append("</details>")
    return "\n".join(out)


if __name__ == "__main__":
    readme = open(README).read()
    section = render(fetch_prs())
    new = re.sub(
        r"<!-- OSS:START -->.*?<!-- OSS:END -->",
        lambda m: "<!-- OSS:START -->\n" + section + "\n<!-- OSS:END -->",
        readme,
        flags=re.S,
    )
    with open(README, "w") as f:
        f.write(new)
    print("updated" if new != readme else "no change")
