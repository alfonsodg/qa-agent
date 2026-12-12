# qa-agent

Agente QA por niveles con gates: un nivel solo corre si el anterior pasa.

- **L1 API**: contratos desde OpenAPI (estados, esquemas, auth, latencia).
- **L2 funcional**: journeys crear-leer-borrar contra la API real.
- **L3 UX**: capturas más juez de visión con severidad.

## Uso

```bash
uv run python -m qa_agent run --target https://tu-app --openapi URL_O_PATH
```

`--level L1` hoy. L2 y L3 llegan después. Exit 0 si pasa, 1 si hay
blockers. La key de OpenRouter (solo L3) va en `.env`, nunca en git.
