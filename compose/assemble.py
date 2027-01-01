"""How canonical instructions and compose/domains.json compose: who each unit is for, the bundle a
selection yields, which files a guide owns, and which host settings entries are ours.

A library with no command of its own. The private installer, the launcher's size panel, the domain
gate and the mirror generator read it. env-personal is never composed.
"""
import json
import os
import pathlib
import re
import shlex
import shutil
import sys
import time

CLAUDE_VAR = "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
CODEX_VAR = "${CODEX_HOME:-$HOME/.codex}"
CODEX_ONLY_PREFIX = "- Codex-only standing authorization:"
# Where that bullet belongs. Owned here because the payload cannot import from gates/,
# and `gates/emit-mirrors.py` — which pins the same position in the STATIC projection —
# imports it from this module instead, the same direction check-package.sh already takes
# for `author_only`. The two were independent before, and they disagreed: the projection
# put the bullet under this heading while the assembler appended it to the end of the
# bundle, so the composed AGENTS.md filed a multi-model rule under whatever section
# happened to come last.
CODEX_ONLY_ANCHOR = "## Multi-Model Workflow"

# The exact file an older release's global installer seeded for personal learnings. `migrate` compares
# against it to tell an untouched seed from one that holds the user's learnings.
PERSONAL_LEARNINGS_HEADER = """# Personal learnings

<!-- Automation-owned: written by the session learning flow (`learn!`,
     learn/collect-learning.py). Do NOT hand-edit — promote→migrate clears
     applied items by learning_id when the org redistributes them. Your own
     personal rules belong in the entry CLAUDE.md '## Personal' section, never
     here. This file is pulled into context by the entry file's
     `@personal/learnings.md` import. -->
"""


def die(msg, code=1):
    print(f"assemble: {msg}", file=sys.stderr)
    sys.exit(code)


def audience(entry):
    tier = entry.get("tier")
    if tier in ("core", "infra"):
        return "UNIVERSAL"
    if tier == "domain":
        return frozenset(entry.get("domains", []))
    return "NEVER"  # env-personal


def kept(entry, selection):
    aud = audience(entry)
    return aud == "UNIVERSAL" or (isinstance(aud, frozenset) and aud & selection)


def parse_monolith(text):
    """-> (title, [(header, [bullets])])"""
    title, sections, cur = None, [], None
    for ln in text.splitlines():
        if ln.startswith("# ") and title is None:
            title = ln
        elif ln.startswith("## "):
            cur = (ln, [])
            sections.append(cur)
        elif ln.startswith("- "):
            if cur is None:
                die("bullet before first section header")
            cur[1].append(ln)
    return title, sections


def place_codex_only(bundle, bullet):
    """Put the Codex-only bullet first under CODEX_ONLY_ANCHOR, or refuse.

    Appending was the old behaviour and it is what put a multi-model rule under Session
    Learning in every deployed AGENTS.md: the bundle's sections are whatever the selection
    kept, so "the end" is a different heading depending on what the user installed.

    Refuses rather than falling back to appending. The bullet is only added when
    `multi-agent-orchestration` is selected, and that domain is what carries the anchor
    heading, so a missing anchor means the bundle is not the shape this rule assumes —
    quietly filing the rule somewhere else is how the defect looked in the first place.
    """
    lines = bundle.split("\n")
    hits = [i for i, line in enumerate(lines) if line == CODEX_ONLY_ANCHOR]
    if len(hits) != 1:
        die(f"codex bundle must hold exactly one {CODEX_ONLY_ANCHOR!r} to place "
            f"{CODEX_ONLY_PREFIX!r} under; found {len(hits)}")
    index = hits[0] + 1
    while index < len(lines) and not lines[index].strip():
        index += 1
    lines.insert(index, bullet)
    return "\n".join(lines)


def build_bundle(monolith_text, manifest, selection, tool):
    entry_of = {}
    for e in manifest["bullets"]:
        entry_of[e["anchor"]] = e
    title, sections = parse_monolith(monolith_text)
    out, kept_anchors = [], set()
    out.append(title if tool == "claude" else "# AGENTS.md")
    for header, bullets in sections:
        keep = []
        for b in bullets:
            matches = [a for a in entry_of if a in b]
            if len(matches) != 1:
                die(f"bullet has {len(matches)} manifest anchors (gate should have failed): {b[:60]!r}")
            if kept(entry_of[matches[0]], selection):
                keep.append(b)
                kept_anchors.add(matches[0])
        if keep:
            out.extend(["", header, ""])
            out.extend(keep)
    text = "\n".join(out) + "\n"
    if tool == "claude":
        text = text.replace(f"{CLAUDE_VAR}/guides/", f"{CLAUDE_VAR}/central/guides/")
        # Canary marker: a plain, verbatim-quotable line the activation canary
        # asks a live session to echo back — proves the bundle entered context.
        import hashlib
        rev = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
        text += f"\nagent-bios-bundle-rev: {rev}\n"
    else:
        text = text.replace(CLAUDE_VAR, CODEX_VAR)
    expected = {e["anchor"] for e in manifest["bullets"] if kept(e, selection)}
    if kept_anchors != expected:
        die(f"extracted set != manifest expectation ({len(kept_anchors)} vs {len(expected)}): "
        	f"missing={sorted(expected - kept_anchors)[:3]} extra={sorted(kept_anchors - expected)[:3]}")
    return text, len(kept_anchors)


def filtered_files(manifest, key, selection):
    return sorted(n for n, e in manifest.get(key, {}).items() if kept(e, selection))


def author_only(path):
    """Does this file's own frontmatter say it is for the instructions author?

    A guide declaring `audience: author` documents a step only the author can
    perform, and names repository paths that exist in a checkout and nowhere
    else. The tier says who NEEDS the subject; this says who can ACT on it, and
    the two are independent — the distill workflow is `infra`, so tier alone
    delivered it to every selection.

    The declaration in the file is the authority, deliberately not restated in
    `domains.json`: a second copy is one more thing that can disagree, and until
    this read existed the label was consumed only by the gate that the label
    exempts. A clone is a checkout, so `install.sh`'s non-packaged path still
    deploys these; this filter is the packaged one.

    THE single reader of that declaration. `gates/check-package.sh` imports this
    rather than parsing the frontmatter again: the gate tolerates references that
    only this withholding makes safe, so a second parser drifting from this one
    would exempt a file the assembler still installs — precisely the defect the
    pair exists to close. The direction is fixed: author-side may import shipped
    code, never the reverse, because the payload cannot depend on `gates/`.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    return declares_author(text)


def declares_author(text):
    """`author_only` for a guide's text: does its frontmatter declare `audience: author`?"""
    if not text.startswith("---\n"):
        return False
    front = text.split("---\n", 2)[1]
    return any(ln.split(":", 1)[1].strip() == "author"
               for ln in front.splitlines() if ln.startswith("audience:"))


def author_tree(root):
    """Is this package root an agent-bios checkout? `gates/` is in every checkout and in no package."""
    return (root / "gates").is_dir()


class GuideMemberError(ValueError):
    """A guide source tree does not have the primary-plus-companions shape."""


def _guide_primaries(root):
    """Return the top-level primary Markdown files after validating `root`.

    A guide is one manifest item even when it has resources.  Its primary remains the
    top-level ``<name>.md`` and its optional resource tree is exactly ``<name>/``.  This
    small structural contract lets delivery and every author-side consumer agree on the
    member set without adding a second manifest entry for each resource.

    The source is shipped verbatim for non-Markdown resources, so accepting a symlink
    (or a FIFO/device) would make the shipped package's bytes depend on the checkout at
    copy time.  Refuse those shapes before a caller starts copying anything.
    """
    if root.is_symlink() or not root.is_dir():
        raise GuideMemberError(f"guide root must be a real directory: {root}")
    primaries = []
    entries = sorted(root.iterdir(), key=lambda p: p.name)
    for path in entries:
        if path.is_symlink():
            raise GuideMemberError(f"guide source must not contain symlinks: {path}")
        if path.is_file():
            if path.suffix != ".md":
                raise GuideMemberError(
                    f"unsupported top-level guide resource {path}; companion resources belong "
                    f"under a same-stem directory")
            primaries.append(path.name)
            continue
        if path.is_dir():
            primary = root / f"{path.name}.md"
            if not primary.is_file() or primary.is_symlink():
                raise GuideMemberError(
                    f"orphan guide companion tree {path}; expected primary {primary.name}")
            continue
        raise GuideMemberError(f"unsupported guide source path: {path}")
    if not primaries:
        raise GuideMemberError(f"guide root has no primary Markdown files: {root}")
    return primaries


def _tree_members(root):
    """Return regular-file members under `root`, refusing every other entry type."""
    out = []
    for path in sorted(root.iterdir(), key=lambda p: p.name):
        if path.is_symlink():
            raise GuideMemberError(f"guide companion tree must not contain symlinks: {path}")
        if path.is_file():
            out.append(path)
        elif path.is_dir():
            children = _tree_members(path)
            if not children:
                raise GuideMemberError(f"empty guide companion directory: {path}")
            out.extend(children)
        else:
            raise GuideMemberError(f"unsupported guide companion path: {path}")
    return out


def guide_members(root: pathlib.Path, name: str) -> list[str]:
    """Return one guide item's source-relative files in deterministic order.

    ``name`` is the manifest's existing top-level ``*.md`` key.  The primary is first;
    optional companions live below ``Path(name).stem/`` and retain their relative path.
    Validating all top-level entries on every call intentionally catches an orphan companion
    tree even when the caller happens to ask about a different guide.
    """
    root = pathlib.Path(root)
    primaries = _guide_primaries(root)
    if name not in primaries or pathlib.PurePath(name).name != name or not name.endswith(".md"):
        raise GuideMemberError(f"guide primary {name!r} is not a top-level Markdown file in {root}")
    members = [name]
    companion = root / pathlib.Path(name).stem
    if companion.exists():
        if companion.is_symlink() or not companion.is_dir():
            raise GuideMemberError(f"guide companion {companion} must be a real directory")
        companion_members = _tree_members(companion)
        if not companion_members:
            raise GuideMemberError(f"empty guide companion tree: {companion}")
        members.extend(str(path.relative_to(root).as_posix()) for path in companion_members)
    return members


def guide_member_map(root: pathlib.Path) -> dict[str, list[str]]:
    """Every guide's exact source-relative member paths, keyed by its manifest key."""
    root = pathlib.Path(root)
    return {name: guide_members(root, name) for name in _guide_primaries(root)}


def replace_atomically(path, text):
    """Write via a temp file + os.replace, so a write that fails partway cannot truncate.

    Every file this is used on is one the USER owns and edits — their settings.json, their
    AGENTS.md — and a plain write_text truncates first and fills after. A short write (a full
    disk, a crash) left AGENTS.md holding a fragment of our marker and none of their text,
    with no copy in reach: the backup taken beside these calls is of the PREVIOUS content,
    which is exactly what a half-written file destroys the value of.

    The temp file is a sibling so the replace stays on one filesystem, where os.replace is
    atomic.

    An existing target's permission bits ride through the swap: the temp is born with
    umask mode, so replacing a user-restricted file — a 0600 AGENTS.md — silently widened
    it to world-readable. Ownership is not copied; this never runs with the privilege to
    change it, and a same-owner rename keeps it anyway.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-agent-bios")
    try:
        if isinstance(text, bytes):  # written as given: no newline translation on any platform
            tmp.write_bytes(text)
        else:
            tmp.write_text(text, encoding="utf-8")
        if path.exists():
            tmp.chmod(path.stat().st_mode & 0o777)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def hook_command_matches(command, name):
    """Does an argv TOKEN of this command end in `/hooks/<name>`?

    One matcher for the merge below AND the domain gate's settings leg — the gate used a
    substring test, so `central/hooks/<name>.disabled` passed the gate while this merge
    skipped it, and the install carried no hook under a green gate.

    Split as a shell would, not delimited by spaces. The registration this file writes is
    `shlex.quote`d so a config home containing a space works, and the quoting puts a `'`
    right after the filename — so a matcher wanting end-of-string or a following space
    could not recognize the line it had just written, and every reinstall on a
    `/Users/First Last` home appended another copy of the same hook. Splitting the way the
    shell will is the only reading that survives its own quoting.

    Still a PATH match and never a bare name: `wrap.py --inner <name>` passes the name as
    an argument to somebody else's wrapper, and deleting a stranger's hook is not a right
    this ownership rule ever claimed."""
    try:
        tokens = shlex.split(command)
    except ValueError:            # unbalanced quotes: not a command we wrote
        tokens = command.split()
    return any(token.endswith("/hooks/" + name) for token in tokens)


def merge_settings(claude_dir, hook_names, template_path, dry=False, owned_names=None):
    """Merge our hook registrations into the user's settings, owning by NAME.

    `hook_names` is what to register now (the selection); `owned_names` is every
    hook the manifest declares, which is what we may remove. Ownership is the
    manifest name rather than a path marker because the same hook has lived at
    two paths — `<claude>/hooks/` on the old full-install layout and
    `central/hooks/` now — and a path-marker drop would leave the old entry
    behind, registering the hook twice after the move. Dropping every declared
    name and re-adding only the selected ones also makes deselection work.

    Entries we do not own are never touched: `<claude>/hooks/` is shared with
    other tools' hooks and state.
    """
    owned = set(owned_names if owned_names is not None else hook_names)
    spath = claude_dir / "settings.json"
    existed = spath.exists()
    settings = json.loads(spath.read_text(encoding="utf-8")) if existed else {}
    template = json.loads(template_path.read_text(encoding="utf-8")) if template_path.exists() else {}
    hooks = settings.setdefault("hooks", {})

    def ours(hook):
        # The same matcher the re-add below uses, which `hook_command_matches` already
        # describes itself as being ("one matcher for the merge below AND the domain
        # gate"). Only the ADD half honoured that; removal asked whether the name appeared
        # anywhere in the command, so a user's own entry was deleted for mentioning ours —
        # `wrap.py --inner tooling-gotchas-hook.py`, a `.bak` copy, a directory named after
        # it. Deleting a stranger's hook out of their settings is not something the
        # ownership rule above ever claimed the right to do.
        return any(hook_command_matches(hook.get("command", ""), n) for n in owned)

    # Pruned per HOOK, not per entry. Ownership is a name on one command, and the entry is
    # a matcher that can hold several — so `{"matcher": "Bash", "hooks": [ours, theirs]}`
    # answered "ours" and took the stranger's hook with it. That is the same overreach the
    # matcher above was narrowed to stop, one level up: the granularity of the removal has
    # to match the granularity of the claim. An entry left with no hooks was only ever ours,
    # so it still goes whole.
    for event, entries in list(hooks.items()):
        pruned = []
        for en in entries:
            children = en.get("hooks") if isinstance(en, dict) else None
            if not isinstance(children, list):
                pruned.append(en)          # not a shape we wrote; not ours to judge
                continue
            keep = [h for h in children if not (isinstance(h, dict) and ours(h))]
            if len(keep) == len(children):
                pruned.append(en)          # nothing of ours in it — untouched
            elif keep:
                en["hooks"] = keep         # ours dropped, their siblings stay where they are
                pruned.append(en)
        hooks[event] = pruned
    for event, entries in template.get("hooks", {}).items():  # re-add per selection
        for en in entries:
            cmds = [h.get("command", "") for h in en.get("hooks", [])]
            owner = next((n for n in hook_names
                          if any(hook_command_matches(c, n) for c in cmds)), None)
            if owner is None:
                continue
            clone = json.loads(json.dumps(en))
            for h in clone.get("hooks", []):
                # Quoted, because this lands in a shell command line. A config home with a
                # space in it — `/Users/First Last/.claude` — split into separate argv
                # words, so the shell tried to run `/Users/First` and the deployed hook
                # simply never fired. Nothing reported it: a hook that does not run looks
                # exactly like a hook with nothing to say.
                #
                # A function replacement rather than a string one: shlex.quote emits
                # backslashes for some paths and re.sub reads those as group references in
                # a replacement string.
                target = shlex.quote(str(claude_dir / "central" / "hooks" / owner))
                h["command"] = re.sub(r"\S*/hooks/" + re.escape(owner),
                                      lambda _match, value=target: value,
                                      h["command"])
            hooks.setdefault(event, []).append(clone)
    if dry:
        print(f"  [dry] merge settings.json ({len(hook_names)} central hooks)")
        return
    if not existed and not any(hooks.values()):
        # Nothing of ours to register and no file to preserve. Writing one would create a
        # settings.json the user did not have — and this branch is reached by uninstall on a
        # machine where the claude dir is gone, where creating the directory to hold it
        # crashed on a missing parent instead.
        return
    if existed:
        shutil.copy2(spath, spath.with_suffix(f".json.bak-{time.strftime('%Y%m%d-%H%M%S')}"))
    replace_atomically(spath, json.dumps(settings, indent=2, ensure_ascii=False) + "\n")

