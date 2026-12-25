import pytest

from health_quorum.quorum import HealthCheckQuorum, HealthStatus


def make_clock(start=0.0):
    state = {"now": start}

    def clock():
        return state["now"]

    def advance(seconds):
        state["now"] += seconds

    return clock, advance


def test_node_with_no_reports_is_unknown():
    quorum = HealthCheckQuorum(staleness_seconds=60)
    assert quorum.status("no-1") == HealthStatus.UNKNOWN


def test_all_checkers_agree_node_is_healthy():
    quorum = HealthCheckQuorum(staleness_seconds=60)
    quorum.report("checker-a", "no-1", healthy=True)
    quorum.report("checker-b", "no-1", healthy=True)
    quorum.report("checker-c", "no-1", healthy=True)
    assert quorum.status("no-1") == HealthStatus.HEALTHY


def test_majority_unhealthy_marks_node_unhealthy():
    quorum = HealthCheckQuorum(staleness_seconds=60, quorum_fraction=0.5)
    quorum.report("checker-a", "no-1", healthy=False)
    quorum.report("checker-b", "no-1", healthy=False)
    quorum.report("checker-c", "no-1", healthy=True)
    assert quorum.status("no-1") == HealthStatus.UNHEALTHY


def test_single_outlier_checker_does_not_override_majority_healthy():
    quorum = HealthCheckQuorum(staleness_seconds=60, quorum_fraction=0.5)
    quorum.report("checker-a", "no-1", healthy=True)
    quorum.report("checker-b", "no-1", healthy=True)
    quorum.report("checker-c", "no-1", healthy=False)  # checker isolado por particao de rede
    assert quorum.status("no-1") == HealthStatus.HEALTHY


def test_stale_reports_are_excluded_from_vote():
    clock, advance = make_clock()
    quorum = HealthCheckQuorum(staleness_seconds=30, clock=clock)
    quorum.report("checker-a", "no-1", healthy=False)

    advance(31)  # report do checker-a ficou obsoleto
    quorum.report("checker-b", "no-1", healthy=True)

    assert quorum.status("no-1") == HealthStatus.HEALTHY  # so o report fresco de checker-b conta


def test_node_becomes_unknown_again_if_all_reports_go_stale():
    clock, advance = make_clock()
    quorum = HealthCheckQuorum(staleness_seconds=10, clock=clock)
    quorum.report("checker-a", "no-1", healthy=True)

    advance(11)
    assert quorum.status("no-1") == HealthStatus.UNKNOWN


def test_different_nodes_are_tracked_independently():
    quorum = HealthCheckQuorum(staleness_seconds=60)
    quorum.report("checker-a", "no-1", healthy=False)
    quorum.report("checker-a", "no-2", healthy=True)

    assert quorum.status("no-1") == HealthStatus.UNHEALTHY
    assert quorum.status("no-2") == HealthStatus.HEALTHY


def test_fresh_report_count_reflects_non_stale_reports():
    clock, advance = make_clock()
    quorum = HealthCheckQuorum(staleness_seconds=10, clock=clock)
    quorum.report("checker-a", "no-1", healthy=True)
    quorum.report("checker-b", "no-1", healthy=True)

    assert quorum.fresh_report_count("no-1") == 2
    advance(11)
    assert quorum.fresh_report_count("no-1") == 0


def test_reporting_checkers_counts_distinct_checkers_even_if_stale():
    quorum = HealthCheckQuorum(staleness_seconds=10)
    quorum.report("checker-a", "no-1", healthy=True)
    quorum.report("checker-b", "no-1", healthy=False)
    assert quorum.reporting_checkers("no-1") == 2


def test_newer_report_from_same_checker_overrides_older_one():
    quorum = HealthCheckQuorum(staleness_seconds=60)
    quorum.report("checker-a", "no-1", healthy=False)
    quorum.report("checker-a", "no-1", healthy=True)  # mesmo checker, atualizando seu voto
    assert quorum.status("no-1") == HealthStatus.HEALTHY


def test_invalid_quorum_fraction_raises():
    with pytest.raises(ValueError):
        HealthCheckQuorum(staleness_seconds=60, quorum_fraction=0.0)
    with pytest.raises(ValueError):
        HealthCheckQuorum(staleness_seconds=60, quorum_fraction=1.5)


def test_exact_quorum_fraction_boundary_counts_as_unhealthy():
    quorum = HealthCheckQuorum(staleness_seconds=60, quorum_fraction=0.5)
    quorum.report("checker-a", "no-1", healthy=False)
    quorum.report("checker-b", "no-1", healthy=True)
    # exatamente 50% doente, quorum_fraction=0.5 -> atinge o limiar
    assert quorum.status("no-1") == HealthStatus.UNHEALTHY
