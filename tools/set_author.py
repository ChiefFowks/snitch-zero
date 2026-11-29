"""Fill in your identity everywhere the store needs it, in one go.

    python3 tools/set_author.py --github garyn --name "Gary N" --email you@example.com

Updates packaging/meta.env (Maintainer, Homepage), app-builder.json (author,
source_repo) and LICENSE. The repo URL defaults to github.com/<github>/SnitchZero.
"""

import argparse
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--github", required=True, help="your GitHub username")
    p.add_argument("--name", required=True, help="name shown in the store")
    p.add_argument("--email", help="maintainer email (default: GitHub noreply address)")
    p.add_argument("--repo", help="public source URL (default: https://github.com/<github>/SnitchZero)")
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", a.github):
        raise SystemExit("That doesn't look like a GitHub username")
    email = a.email or f"{a.github}@users.noreply.github.com"
    repo = a.repo or f"https://github.com/{a.github}/SnitchZero"

    meta = os.path.join(ROOT, "packaging", "meta.env")
    text = open(meta).read()
    text = re.sub(r'^PKG_MAINTAINER=.*$', f'PKG_MAINTAINER="{a.name} <{email}>"', text, flags=re.M)
    text = re.sub(r'^PKG_HOMEPAGE=.*$', f'PKG_HOMEPAGE="{repo}"', text, flags=re.M)
    open(meta, "w").write(text)

    path = os.path.join(ROOT, "app-builder.json")
    m = json.load(open(path))
    m["store"]["author"] = {"github": a.github, "display_name": a.name}
    m["store"]["source_repo"] = repo
    open(path, "w").write(json.dumps(m, indent=2) + "\n")

    lic = os.path.join(ROOT, "LICENSE")
    old = open(lic).read()  # read first: opening with "w" would empty the file
    with open(lic, "w") as f:
        f.write(re.sub(r"Copyright \(c\) (\d{4}) .*", rf"Copyright (c) \1 {a.name}", old))
    print(f"Author set: {a.name} <{email}>, repo {repo}")


if __name__ == "__main__":
    main()
