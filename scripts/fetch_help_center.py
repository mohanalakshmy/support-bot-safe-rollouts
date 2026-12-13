"""Download a fixed snapshot of GitHub's public help center (docs.github.com).

Source: the github/docs repository, content licensed CC BY 4.0.
The commit is pinned so every eval run uses exactly the same articles.

Usage: python scripts/fetch_help_center.py [--out data/help_center]
"""
import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

COMMIT = "9fb65586695730468eb620cc391d312f00094793"
ROOT_RAW = f"https://raw.githubusercontent.com/github/docs/{COMMIT}/"

ARTICLES = [
    "account-and-profile/how-tos/account-management/changing-your-username.md",
    "account-and-profile/how-tos/account-management/deleting-your-personal-account.md",
    "account-and-profile/how-tos/email-preferences/changing-your-primary-email-address.md",
    "account-and-profile/how-tos/profile-customization/managing-your-profile-readme.md",
    "authentication/securing-your-account-with-two-factor-authentication-2fa/configuring-two-factor-authentication.md",
    "authentication/securing-your-account-with-two-factor-authentication-2fa/recovering-your-account-if-you-lose-your-2fa-credentials.md",
    "authentication/connecting-to-github-with-ssh/generating-a-new-ssh-key-and-adding-it-to-the-ssh-agent.md",
    "authentication/connecting-to-github-with-ssh/adding-a-new-ssh-key-to-your-github-account.md",
    "authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens.md",
    "authentication/keeping-your-account-and-data-secure/creating-a-strong-password.md",
    "actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets.md",
    "education/about-github-education/github-education-for-students/apply-to-github-education-as-a-student.md",
    "get-started/git-basics/set-up-git.md",
    "get-started/using-github/hello-world.md",
    "issues/tracking-your-work-with-issues/using-issues/creating-an-issue.md",
    "pages/getting-started-with-github-pages/creating-a-github-pages-site.md",
    "pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site.md",
    "pull-requests/how-tos/create-pull-requests/creating-a-pull-request.md",
    "pull-requests/how-tos/merge-and-close-pull-requests/merging-a-pull-request.md",
    "pull-requests/how-tos/merge-and-close-pull-requests/resolving-a-merge-conflict-on-github.md",
    "pull-requests/how-tos/work-with-forks/fork-a-repo.md",
    "repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches.md",
    "repositories/creating-and-managing-repositories/cloning-a-repository.md",
    "repositories/creating-and-managing-repositories/creating-a-new-repository.md",
    "repositories/creating-and-managing-repositories/deleting-a-repository.md",
    "repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility.md",
    "repositories/working-with-files/managing-files/adding-a-file-to-a-repository.md",
    "repositories/working-with-files/managing-large-files/about-large-files-on-github.md",
]

# The docs use Liquid templating. `{% data variables.x.y %}` and
# `{% data reusables.x.y %}` are resolved from the same pinned commit;
# other tags (if/else/octicon...) are dropped so the bot sees readable text.
DATA_RE = re.compile(r"{%-?\s*data\s+(variables|reusables)\.([\w.\-]+)\s*-?%}")
LIQUID_RE = re.compile(r"{%-?[^%]*-?%}")
VAR_RE = re.compile(r"{{[^}]*}}")
_cache: dict[str, str | None] = {}


def fetch(path: str) -> str | None:
    if path not in _cache:
        try:
            with urllib.request.urlopen(ROOT_RAW + path, timeout=30) as resp:
                _cache[path] = resp.read().decode("utf-8")
        except urllib.error.HTTPError:
            _cache[path] = None
    return _cache[path]


def lookup(kind: str, dotted: str) -> str:
    parts = dotted.split(".")
    if kind == "reusables":
        return fetch("data/reusables/" + "/".join(parts) + ".md") or ""
    raw = fetch(f"data/variables/{parts[0]}.yml")
    node = yaml.safe_load(raw) if raw else None
    for key in parts[1:]:
        node = node.get(key) if isinstance(node, dict) else None
    return str(node) if isinstance(node, (str, int, float)) else ""


TAG_RE = re.compile(r"({%-?.*?-?%})", re.DOTALL)
PLANS = {"fpt", "ghec", "ghes", "ghae"}


def version_is_dotcom(cond: str) -> bool:
    """Evaluate an `ifversion` condition for GitHub.com Free/Pro/Team (fpt).

    Plan names other than fpt are false; feature-flag names are assumed true,
    because almost every feature flag is enabled on GitHub.com.
    """
    result = False
    for clause in cond.split(" or "):
        ok = True
        for term in clause.split(" and "):
            words = term.split()
            negate = bool(words) and words[0] == "not"
            name = words[1] if negate and len(words) > 1 else (words[0] if words else "")
            value = name == "fpt" or name not in PLANS
            ok = ok and (value != negate)
        result = result or ok
    return result


def resolve_versions(text: str) -> str:
    """Keep only the GitHub.com branch of ifversion/elsif/else blocks."""
    out: list[str] = []
    stack: list[list[bool]] = []  # [parent_active, this_branch_active, any_branch_taken]
    for part in TAG_RE.split(text):
        tag = re.match(r"{%-?\s*(\w+)\s*(.*?)\s*-?%}$", part, re.DOTALL) if part.startswith("{%") else None
        active = all(frame[1] for frame in stack)
        if tag and tag.group(1) in ("ifversion", "elsif", "else", "endif"):
            kind, cond = tag.group(1), tag.group(2)
            if kind == "ifversion":
                hit = version_is_dotcom(cond)
                stack.append([active, hit, hit])
            elif stack and kind == "elsif":
                hit = not stack[-1][2] and version_is_dotcom(cond)
                stack[-1][1], stack[-1][2] = hit, stack[-1][2] or hit
            elif stack and kind == "else":
                stack[-1][1] = not stack[-1][2]
            elif stack and kind == "endif":
                stack.pop()
            continue
        if active:
            out.append(part)
    return "".join(out)


def render(text: str, depth: int = 0) -> str:
    text = resolve_versions(text)
    if depth > 4:
        return LIQUID_RE.sub("", text)
    text = DATA_RE.sub(lambda m: render(lookup(m.group(1), m.group(2)).strip(), depth + 1), text)
    return VAR_RE.sub("", LIQUID_RE.sub("", text))


def clean(markdown: str) -> tuple[str, str]:
    """Return (title, cleaned body) for one docs article."""
    title, body = "", markdown
    if markdown.startswith("---"):
        _, front, body = markdown.split("---", 2)
        title = str((yaml.safe_load(front) or {}).get("title", ""))
    body = re.sub(r"\n{3,}", "\n\n", render(body)).strip()
    return render(title).strip(), body


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/help_center")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for path in ARTICLES:
        raw = fetch("content/" + path)
        if raw is None:
            print(f"missing {path}", file=sys.stderr)
            return 1
        title, body = clean(raw)
        url = "https://docs.github.com/en/" + path.removesuffix(".md")
        name = path.removesuffix(".md").replace("/", "__") + ".md"
        (out / name).write_text(f"---\ntitle: {title}\nurl: {url}\n---\n{body}\n", encoding="utf-8")
        print(f"saved {name}")
    print(f"{len(ARTICLES)} articles in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
