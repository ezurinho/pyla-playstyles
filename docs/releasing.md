# Publish a release as ezurinho

The Windows workflow uses `${{ github.token }}`. GitHub treats that token as
`github-actions[bot]`. The bot can upload `pyla-harness.exe`, but it cannot own
the release as `ezurinho`.

Do this to publish as `ezurinho`:

```bash
gh auth login --hostname github.com --git-protocol https
gh auth status
gh api user --jq .login        # must print ezurinho
```

The classic token needs the `repo` scope. A fine-grained token needs
`Contents: Read and write` and `Metadata: Read`.

Create the release from `main`. This command creates the tag too:

```bash
gh release create v0.1.34 \
  --repo ezurinho/pyla-playstyles \
  --target main \
  --title "pyla harness 0.1.34" \
  --notes-file RELEASE_NOTES.txt \
  dist/pyla-harness.exe \
  dist/pyla-harness-0.1.34-windows-x64.zip \
  LICENSE SHA256SUMS.txt
```

Check the author and the hashes:

```bash
gh release view v0.1.34 --repo ezurinho/pyla-playstyles --json author,assets
gh release download v0.1.34 --repo ezurinho/pyla-playstyles --dir /tmp/pyla-check
cd /tmp/pyla-check && sha256sum -c SHA256SUMS.txt
```

Do not change the workflow token.
