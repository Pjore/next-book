# Contributing

Contributions from people and coding agents are welcome. Keep changes small
and consistent with the documented conventions.

## Before you start

1. Read [AGENTS.md](AGENTS.md) and [GLOSSARY.md](GLOSSARY.md).
2. Open or pick an issue describing the problem before larger changes, and stay
   inside its scope.

## Workflow

- Branch names: `<type>/<short-kebab-description>`.
- Commits and pull request titles follow
  [Conventional Commits](https://www.conventionalcommits.org/).
- Keep one concern per pull request. Update docs and the glossary in the same
  pull request when behavior or vocabulary changes.
- [CODEOWNERS](CODEOWNERS) review is required before merge.

## Agent skills

Skills are managed with [APM](https://github.com/microsoft/apm):

```bash
apm install                     # deploy skills from apm.lock.yaml
apm install <owner/repo/path>   # add a skill and update apm.yml
apm update                      # move dependencies to newer commits
```

Commit `apm.yml`, `apm.lock.yaml` and the deployed `.agents/skills/` changes
together. Review new skills and version bumps like code.

## Development environment

The dev container runs [.dev/setup.sh](.dev/setup.sh) once after creation and
[.dev/start.sh](.dev/start.sh) on every start. Other environments, such as
Coder workspaces, can call the same scripts.
