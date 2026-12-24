# Release checklist (v0.1.0)

1. **CI is green on `main`** (Actions tab, all four Python versions).
2. **Nothing sensitive is tracked**:
   ```bash
   git ls-files | grep -iE "\.env|id_rsa|id_ed25519|\.pem|secret|token" || echo "none"
   git status                      # clean
   ```
3. **Replace the example numbers with yours** (optional but best): run the commands in
   `docs/reproduce.md` on your machine, save the pages as `docs/results-<yourmachine>.md`, and
   link them from `docs/index.md`.
4. **Fill in the threat model**: paste section 4 of `docs/findings.md` into section 9 of
   `docs/threat-model.md`, and decide the three DECIDE lines.
5. **Repository settings on GitHub**: add a description and topics (`mcp`, `ai-security`,
   `prompt-injection`, `benchmark`), enable *Private vulnerability reporting* (Settings,
   Security), and keep Dependabot on.
6. **Tag and release**:
   ```bash
   git tag -a v0.1.0 -m "v0.1.0: harness, ten attacks, five jobs, two real gateways"
   git push origin v0.1.0
   ```
   Then on GitHub: Releases, Draft a new release, choose `v0.1.0`, paste the 0.1.0 section of
   `CHANGELOG.md`.
7. **Check from a stranger's seat**: clone into a new folder, follow only the README, confirm
   the quick start works.
