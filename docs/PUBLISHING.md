# Publishing guide: where to put it so everyone can use it

Verified items come from the official Claude Code docs and the `vercel-labs/skills` README at writing time (2026-11-28).
Items marked **(verify)** are community sites whose submission process I could not confirm: check their pages.

## 1. Put the repository on GitHub (the only mandatory step)
```powershell
cd drf-secure-skills
python -W error::ResourceWarning -m unittest discover -s tests          # green first
git add -A; git commit -m "feat: drf-secure-skills 1.0.0"
gh repo create BrainCoder3/drf-secure-skills --public --source . --push  # or create it in the GitHub UI and `git push`
git tag v1.0.0; git push origin v1.0.0
```
Replace `BrainCoder3` everywhere (README, `plugin.json`, `marketplace.json`, `audit.py` SARIF `informationUri`) if the GitHub account differs.
Then in the repository settings: add topics (`claude-code`, `agent-skills`, `django`, `django-rest-framework`, `security`, `owasp`,
`pentest`, `vibe-coding`), enable **private vulnerability reporting**, Dependabot alerts, branch protection on `main`, and require the `ci` workflow.

## 2. Claude Code plugin marketplace (no approval needed)
Your repo already is a marketplace (`.claude-plugin/marketplace.json`) containing one plugin (`.claude-plugin/plugin.json`, `skills/`).
```powershell
claude plugin validate . --strict            # validates plugin + marketplace; exit 0 = OK
claude --plugin-dir .                        # try it locally for one session
```
Users install with:
```text
/plugin marketplace add BrainCoder3/drf-secure-skills
/plugin install drf-secure@drf-secure-skills
```
Updates reach users when you bump `version` in `plugin.json` (and push). Never rename a published plugin without a `renames` entry in the marketplace.

## 3. Cross-agent install via the `skills` CLI (Vercel Labs)
Any public GitHub repo with a `skills/` directory of `SKILL.md` folders is installable:
```text
npx skills add BrainCoder3/drf-secure-skills --list      # test discovery before announcing
npx skills add BrainCoder3/drf-secure-skills             # users (-g global, --skill drf-security, -a claude-code)
```
skills.sh is the directory/leaderboard for this ecosystem; the docs I read describe no separate submission step - it is driven by installs through the CLI (verify on https://skills.sh).

## 4. Anthropic's plugin directory (optional, reviewed)
Submit through the developer portal at https://claude.ai/directory/manage (requires a paid claude.ai plan). Run `claude plugin validate . --strict` first; the portal applies extra checks.
The official `claude-plugins-official` marketplace does not accept portal submissions; the name `claude-community` is reserved and I found no documented submission process for it.

## 5. Visibility (optional, community) (verify each site's submission rules)
- Awesome lists, e.g. `hesreallyhim/awesome-claude-code` (open a PR following its CONTRIBUTING).
- Directories that index GitHub skills/plugins: skills.sh, claudemarketplaces.com, vibehackers.io, claudepluginhub.com, the Tessl registry.
- A short write-up (blog/LinkedIn/X) with a 60-second demo: audit on a deliberately vulnerable app -> findings -> fix -> tests green.

## 6. Pre-launch checklist
- [ ] `python -m unittest discover -s tests` green on your machine and in CI (Windows + Linux).
- [ ] `claude plugin validate . --strict` passes.
- [ ] No personal data/paths/secrets in the repo (`tests/test_repository.py` checks the common ones; also run `gitleaks dir -v .`).
- [ ] README install commands tested from a clean machine/profile (`/plugin marketplace add` then a real audit).
- [ ] LICENSE (MIT) and copyright holder correct; CHANGELOG entry; version consistent in `plugin.json` and each `SKILL.md`.
- [ ] Repo topics, description, social preview image; release `v1.0.0` with notes.
- [ ] Support channel: Issues enabled, SECURITY.md reporting path enabled.

## 7. Maintenance
Re-verify the Django/DRF specifics (settings names, system-check ids, DRF advisories) at each Django/DRF major release; run the weekly
CI; accept rule contributions only with a fixture + test (see CONTRIBUTING.md); keep third-party skill references current
(`references/companions.md`), and never vendor their content (licences differ, e.g. Trail of Bits is CC BY-SA 4.0).
