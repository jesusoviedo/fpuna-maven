# Skills para asistentes de código

Esta carpeta solo tiene documentación. Las skills del repo están en `.agents/skills/` y, para Claude Code, en `.claude/skills/`.

Una *skill* es una carpeta con un `SKILL.md` que le enseña a un asistente (Claude Code, Codex, Copilot, etc.) cómo hacer una tarea. Este repo incluye `metabase-cli`, que explica cómo manejar Metabase con `mb`:

```bash
npx skills add metabase/agent-skills --skill metabase-cli
```

Eso la instala en `.agents/skills/metabase-cli/` y registra la versión en `skills-lock.json`.

**Claude Code no lee `.agents/skills/`**, solo `.claude/skills/` (comprobado con la versión 2.1.325). Por eso el repo incluye un enlace simbólico:

```bash
mkdir -p .claude/skills
ln -s ../../.agents/skills/metabase-cli .claude/skills/metabase-cli
```

Abre una sesión nueva de Claude Code y escribe `/metabase-cli`. Otros agentes leen `.agents/skills/` directamente.

La skill es solo un punto de entrada: las instrucciones completas las trae la propia CLI con `mb skills get core`.

## Requisitos

Para usar `metabase-cli` hacen falta Node.js, la CLI `mb` y una sesión iniciada: ver [`metabase/README.md`](../metabase/README.md#cli-de-metabase-mb).
