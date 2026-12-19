# Repository guidance

Read [README.md](README.md) for setup and [CONTRIBUTING.md](CONTRIBUTING.md)
for workflow. Use the terms in [GLOSSARY.md](GLOSSARY.md) and update it in the
same change when vocabulary changes.

## Agent artifacts

- Keep agent guidance and artifacts under `.agents/`, not `.github/`.
- Shared skills are declared in `apm.yml`, locked in `apm.lock.yaml` and
  deployed to `.agents/skills/`. Never edit deployed skills; change `apm.yml`
  and run `apm install`. Use the `apm-usage` skill for APM tasks.
- Put project-only skills in `.agents/skills/<name>/` and follow the
  `agent-tools` skill when choosing between `AGENTS.md` and a skill.

## Rules

- Follow the `branch-and-pr` and `commit-work` skills for branches, pull
  requests and commits.
- Never read or print `.env` files. Follow the `credential-security` skill
  when handling credentials.
- Use the configured package manager and run relevant tests before submitting
  changes.
