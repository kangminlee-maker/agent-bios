#!/usr/bin/env bash
# Run every gate over one commit, and record that its tree passed.
#
#   bash gates/full-run.sh [COMMIT]      default HEAD; exit 0 when the tree has passed
#   bash gates/full-run.sh --recorded COMMIT   only ask: exit 0 when a full run passed on its tree
#
# A commit runs the legs its paths need (gates/leg_areas.py). This runs all of them, before a merge to
# main and before a publish: .githooks/pre-push refuses a push to main, and gates/check-publish.sh
# --guard a publish, whose tree has no record. The record is keyed by TREE, so a merge commit whose
# content is what the branch was judged on needs no second run, and any other content does.
#
# The commit is judged in a throwaway clone, never in the checkout: uncommitted files cannot decide the
# answer, and a gate that ran git against the wrong repository could only reach the clone. The commit
# sits on a branch there, because the publish gate's self-test clones again and seats itself on a branch.
# The record is a file under the repository's shared git directory, seen from every worktree. It is a
# note between cooperating tools, not a signature.
set -u
unset AGENT_BIOS_PARITY_CHANGED
ask=0
if [ "${1:-}" = --recorded ]; then ask=1; shift; fi
[ $# -le 1 ] || { echo "usage: full-run.sh [--recorded] [COMMIT]" >&2; exit 2; }
commit="$(git rev-parse -q --verify "${1:-HEAD}^{commit}")" || { echo "full-run: no commit ${1:-HEAD}" >&2; exit 2; }
tree="$(git rev-parse -q --verify "$commit^{tree}")" || { echo "full-run: $commit has no tree" >&2; exit 2; }
common="$(cd "$(git rev-parse --git-common-dir)" && pwd -P)" || exit 2
record="$common/agent-bios-full-run/$tree"
if [ -f "$record" ]; then
  [ "$ask" = 1 ] || echo "full-run: this tree already passed: $(cat "$record")"
  exit 0
fi
[ "$ask" = 0 ] || exit 1

work="$(mktemp -d "${TMPDIR:-/tmp}/abfull.XXXXXX")" || exit 1
trap 'rm -rf "$work"' EXIT
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX
git clone -q --no-checkout "$common" "$work/tree" \
  && git -C "$work/tree" fetch -q origin "$commit" \
  && git -C "$work/tree" checkout -q -B agent-bios-full-run "$commit" \
  || { echo "full-run: cannot check $commit out into a clone" >&2; exit 1; }
[ "$(git -C "$work/tree" rev-parse 'HEAD^{tree}')" = "$tree" ] || { echo "full-run: the clone holds another tree" >&2; exit 1; }

began=$SECONDS
for gate in gates/check-package.sh gates/check-parity.sh; do
  if ! ( cd "$work/tree" && "./$gate" ); then
    echo "full-run: FAILED $gate on $commit; nothing was recorded" >&2
    exit 1
  fi
done
mkdir -p "$common/agent-bios-full-run" \
  && printf '%s at %s in %ss\n' "$commit" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$((SECONDS - began))" >"$record.$$" \
  && mv "$record.$$" "$record" || { echo "full-run: every gate passed, but the record could not be written" >&2; exit 1; }
echo "full-run: every gate passed on $commit in $((SECONDS - began))s"
