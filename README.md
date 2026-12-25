# Health Check Quorum

Agregador de health checks por quorum: varios verificadores
independentes reportam se consideram um no saudavel, e a decisao final
so muda quando uma maioria (quorum) dos verificadores com dados
recentes concorda — evitando que um unico verificador instavel derrube
um no saudavel sozinho.

## Funcionalidades

- `report(checker_id, node_id, healthy)`: registra o voto de um
  verificador sobre o estado de um no, com timestamp do relogio
  injetado.
- `status(node_id)`: retorna `HEALTHY`, `UNHEALTHY` ou `UNKNOWN`
  (dados insuficientes ou todos obsoletos), com base na proporcao de
  votos "doente" entre os reports FRESCOS (dentro de
  `staleness_seconds`) em relacao a `quorum_fraction`.
- `fresh_report_count(node_id)` / `reporting_checkers(node_id)`:
  introspeccao de quantos reports frescos e quantos verificadores
  distintos ja reportaram sobre um no.

## Problema resolvido

Em monitoramento distribuido, um unico verificador (checker) pode
reportar que um no esta inacessivel por um problema que e dele mesmo
(ex: particao de rede isolando so aquele checker, nao o no real) —
se qualquer checker sozinho pudesse disparar a remocao de um no, isso
causaria remocoes incorretas e instabilidade (flapping) toda vez que um
checker individual tivesse um problema transitorio. Exigir quorum (uma
maioria dos verificadores concordando) resolve isso: a decisao reflete
o consenso, nao a opiniao isolada de um unico observador. Reports
obsoletos (de um checker que parou de reportar) sao excluidos da
votacao, para que um checker morto nao continue "votando" com um dado
antigo para sempre.

## Arquitetura

- `src/health_quorum/quorum.py` — `HealthCheckQuorum`: mantem o ultimo
  report de cada par (checker, no); `status()` filtra os reports
  frescos para aquele no e calcula a proporcao de votos "doente" contra
  `quorum_fraction`.

## Instalacao

```powershell
pip install -r requirements.txt
```

## Uso

```python
from health_quorum.quorum import HealthCheckQuorum, HealthStatus

quorum = HealthCheckQuorum(staleness_seconds=30, quorum_fraction=0.5)

quorum.report("checker-zona-a", "no-7", healthy=True)
quorum.report("checker-zona-b", "no-7", healthy=True)
quorum.report("checker-zona-c", "no-7", healthy=False)  # isolado, nao decide sozinho

if quorum.status("no-7") == HealthStatus.UNHEALTHY:
    remover_no_do_balanceador(no_id="no-7")
```

## Testes

```powershell
pytest -v
```

12 testes cobrindo no sem dados (unknown), consenso saudavel, maioria
doente, outlier isolado nao sobrepondo a maioria saudavel, exclusao de
reports obsoletos, retorno a unknown quando todos expiram, rastreamento
independente por no, atualizacao do voto de um mesmo checker e validacao
do parametro `quorum_fraction`.

## Limitacoes conhecidas

- Todos os verificadores tem peso igual no voto; nao ha suporte a pesos
  diferentes por confiabilidade ou proximidade de rede do verificador.
- Estado mantido em memoria de processo unico; um agregador real
  distribuido precisaria de armazenamento compartilhado entre
  instancias do proprio agregador.

## Licenca

MIT
