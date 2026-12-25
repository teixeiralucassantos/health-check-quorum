from dataclasses import dataclass
from enum import Enum
from typing import Callable, Dict, Tuple


class HealthStatus(Enum):
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"  # dados insuficientes/obsoletos para decidir com confianca


@dataclass
class _Report:
    healthy: bool
    reported_at: float


class HealthCheckQuorum:
    """Agregador de health checks por quorum: varios verificadores
    independentes (ex: checkers rodando em zonas de disponibilidade
    diferentes) reportam se consideram um no saudavel ou nao, e a
    decisao final so muda quando uma MAIORIA (quorum) dos verificadores
    com dados recentes concorda -- evitando que um unico verificador
    instavel ou mal posicionado na rede (ex: sofrendo particao de rede
    so ele, nao o no de verdade) derrube um no saudavel sozinho.

    Isso resolve o problema classico de falso-positivo de monitoramento
    distribuido: se o checker A nao consegue alcancar o no por um
    problema de rede so dele, mas os checkers B e C alcancam
    normalmente, a maioria (B e C) prevalece e o no continua marcado
    como saudavel -- em vez de cada checker individualmente disparar
    uma remocao do no (que causaria flapping ou, pior, remocao
    desnecessaria de um no funcional).

    Reports mais antigos que `staleness_seconds` sao ignorados na
    votacao, pois um verificador que parou de reportar nao deveria
    continuar influenciando a decisao com um dado obsoleto.
    """

    def __init__(self, staleness_seconds: float, quorum_fraction: float = 0.5, clock: Callable[[], float] = None):
        if not 0.0 < quorum_fraction <= 1.0:
            raise ValueError("quorum_fraction deve estar entre 0 (exclusivo) e 1 (inclusivo)")
        self._staleness_seconds = staleness_seconds
        self._quorum_fraction = quorum_fraction
        self._clock = clock or (lambda: 0.0)
        self._reports: Dict[Tuple[str, str], _Report] = {}

    def report(self, checker_id: str, node_id: str, healthy: bool) -> None:
        self._reports[(checker_id, node_id)] = _Report(healthy=healthy, reported_at=self._clock())

    def _fresh_reports_for(self, node_id: str):
        now = self._clock()
        return [
            report
            for (checker_id, reported_node_id), report in self._reports.items()
            if reported_node_id == node_id and now - report.reported_at <= self._staleness_seconds
        ]

    def status(self, node_id: str) -> HealthStatus:
        fresh_reports = self._fresh_reports_for(node_id)
        if not fresh_reports:
            return HealthStatus.UNKNOWN

        unhealthy_count = sum(1 for report in fresh_reports if not report.healthy)
        unhealthy_ratio = unhealthy_count / len(fresh_reports)

        if unhealthy_ratio >= self._quorum_fraction:
            return HealthStatus.UNHEALTHY
        return HealthStatus.HEALTHY

    def fresh_report_count(self, node_id: str) -> int:
        return len(self._fresh_reports_for(node_id))

    def reporting_checkers(self, node_id: str) -> int:
        """Numero de verificadores distintos com um report (fresco ou nao) para este no."""
        return len({checker_id for (checker_id, reported_node_id) in self._reports if reported_node_id == node_id})
