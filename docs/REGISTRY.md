# KSHANA package registry (hosted format v1, v7.2)

The registry is **git-based**: a registry is any git repository with an
`index.json` at its root. There is no central server to run — host it
on GitHub/GitLab/your own git server, or keep it as a local directory.

## Index format

```json
{
  "version": 1,
  "packages": {
    "mylib": {
      "description": "demo lib",
      "source": "https://github.com/user/mylib.git",
      "versions": {
        "1.2.0": {"ref": "v1.2.0", "commit": "dc59750bf472..."},
        "1.1.0": {"ref": "v1.1.0", "commit": "abc123..."}
      }
    }
  }
}
```

- `source`: git URL, `user/repo` GitHub shorthand, or local path.
  Option-injection (`-...`) and command transports (`ext::`, `fd::`)
  are rejected, same as install specs.
- `versions`: map of semver -> `{ref, commit}`. `ref` is the git tag
  to clone (usually `v<version>`); `commit` is recorded for audit and
  lockfile verification. A plain list `["1.0.0"]` is also accepted
  (ref guessed as `v1.0.0`).
- Install resolution: `kshana install mylib@^1.0.0` looks the name up
  in the index, picks the best version satisfying the constraint
  (live git tags win when reachable; index versions are the offline
  fallback), clones at `ref`, and writes `kshana.lock`.

## Where the index is read from

In order: `--index <spec>`, `$KSHANA_INDEX`, `$KSHANA_REGISTRY`,
`./kshana-index.json`, `~/.kshana/index.json`. A spec may be:

| spec | meaning |
|---|---|
| `path/to/index.json` | local index file |
| `path/to/registry-dir` | local checkout; reads `index.json` inside |
| `https://host/index.json` | hosted index over HTTP(S) |
| `https://host/registry.git` / `git@host:registry.git` | git registry; cloned/pulled into `~/.kshana/registry/<sha256[:16]>` |

## Publishing

From the package directory (needs `kshana.json` with `name`,
semver `version`, and an entry file; tag your release `v<version>`):

```sh
kshana publish --registry https://github.com/you/kshana-registry.git
kshana publish --registry ~/my-registry        # local dir/repo
kshana publish --dry-run                       # print entry JSON only
```

`publish` validates the manifest, takes `source` from `--source` or
the `origin` remote, records the current `HEAD` commit, merges the
version into the registry `index.json` (other packages/versions are
preserved), and commits — pushing when the registry is a git URL or
`--push` is given. Re-publishing the same version with a different
commit is an error; bump the version instead. A local registry repo
needs a git identity configured for the commit.

## Worked example (publish -> install, local registry)

```sh
# 1. package dir: kshana.json + entry file, tagged release
mkdir demopkg && cd demopkg
cat > kshana.json <<'EOF'
{"name": "demopkg", "version": "1.0.0"}
EOF
echo '$demopkg():i{^7}' > demopkg.ksh
git init && git add -A && git commit -m v1 && git tag v1.0.0
cd ..

# 2. publish into a local registry directory
#    (publish runs from inside the package dir; --source defaults
#    to the git origin remote)
mkdir my-registry
cd demopkg
kshana publish --registry ../my-registry --source ../demopkg
cd ..

# 3. install by name from that registry, then import it
kshana install demopkg@^1.0.0 --index ./my-registry
echo '&"pkg:demopkg"' > use.ksh
echo '!demopkg()' >> use.ksh
kshana run use.ksh        # 7
```

For a hosted registry, make `my-registry` a git repo and push it;
consumers pass `--index https://host/my-registry.git` (or set
`$KSHANA_REGISTRY`). Security notes (v8.52): a remote index cannot
point at a local path, plaintext `http://` sources warn, packages
containing symlinks that escape the package directory are
rejected, and publishing refuses a registry whose `index.json`
is a symlink. See `docs/SECURITY.md`.

## Dependency graph

```sh
kshana graph          # tree of ./kshana.json deps (transitive, installed)
kshana graph --dot    # Graphviz DOT
kshana graph --json   # {"root":..., "nodes":[...], "edges":[...]}
```

Versions come from `kshana.lock` when present, else the installed
package metadata. Cycles and already-shown subtrees are marked.
