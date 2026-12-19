# Template APM

A minimal starter for agent-driven development with VS Code Dev Containers and
shared agent skills managed by [APM](https://github.com/microsoft/apm).

## Use this template

Choose **Use this template** on GitHub, or run:

```bash
gh repo create <name> --template Pjore/template-apm --clone
```

Then:

- Replace this README, [GLOSSARY.md](GLOSSARY.md) and the `name` in
  [apm.yml](apm.yml) with your project's details.
- Update [CODEOWNERS](CODEOWNERS) and [AGENTS.md](AGENTS.md).
- Adjust the forwarded port and extensions in
  [devcontainer.json](.devcontainer/devcontainer.json).

## Development container

Open the repository in VS Code and choose **Dev Containers: Reopen in
Container**. The container provides Node.js 24 and GitHub CLI.

- [post-create.sh](.devcontainer/post-create.sh) installs `agent-browser` with
  Playwright Chromium for the `agent-browser` skill, then runs `.dev/setup.sh`.

- [.dev/setup.sh](.dev/setup.sh) runs once: it configures Git and the GitHub
  credential helper, installs APM and, when a `package.json` exists, installs
  dependencies with pnpm.
- [.dev/start.sh](.dev/start.sh) runs on every start and deploys the locked
  skills with `apm install`.

If GitHub authentication is unavailable, run `gh auth login`, then
`bash .dev/setup.sh`.

## Agent skills

Skills are declared in [apm.yml](apm.yml), pinned in `apm.lock.yaml` and
deployed only to `.agents/skills/`:

| Skill | Source |
| --- | --- |
| `apm-usage` | `microsoft/apm` |
| `agent-tools`, `credential-security`, `branch-and-pr`, `commit-work`, `clean-architecture-dry`, `agent-browser`, `frontend-design`, `grilling`, `orchestrate-sessions` | `Pjore/skills` |
| `web-design-guidelines` | `vercel-labs/agent-skills` |
| `domain-modeling`, `grill-with-docs`, `grill-me` | `mattpocock/skills` |

Outside the container, install APM with `curl -sSL https://aka.ms/apm-unix | sh`
and run `apm install`.

### Project library search

The project-only [helge-library-search skill](.agents/skills/helge-library-search/SKILL.md)
searches the public HelGe catalogue by title/author and retrieves live
availability by municipality and branch, including Agnes kulturhus
(catalogue name: Gävle stadsbibliotek). It uses Python 3.10+ with no packages
or login required:

```bash
python3 .agents/skills/helge-library-search/scripts/search.py \
  --title "Station elva" --city "Gävle" --library "Agnes kulturhus"
```

For a quick partial title search without an author or availability requests:

```bash
python3 .agents/skills/helge-library-search/scripts/search.py --title "liftarens guide" --catalogue-only
```

For live availability at Agnes kulturhus, use `--library "Agnes kulturhus"`
instead of `--catalogue-only`. The catalogue filters editions by branch
before applying the result limit. The script checks only Gävle holdings.

By default the script returns JSON with edition metadata, branch status, copy counts and shelf
details. Searches are bounded to the first result page; check the `truncated`
flag before concluding there are no matches. See the skill for filters,
endpoint documentation and tests. This local skill is not an APM dependency.

## License

[MIT](LICENSE)
