import pytest

from src.simulate import run_single_simulation


def test_priority_dispatch_only_uses_tickets_that_have_arrived():
    complaints = [
        {"id": "low-1", "severity": "Low", "predicted_severity": "Low", "arrival_time": 0},
        {"id": "low-2", "severity": "Low", "predicted_severity": "Low", "arrival_time": 1},
        {"id": "critical", "severity": "Critical", "predicted_severity": "Critical", "arrival_time": 2},
    ]

    fifo = run_single_simulation(complaints, policy="arrival", num_agents=1, handling_time=4)
    priority = run_single_simulation(complaints, policy="priority", num_agents=1, handling_time=4)

    assert fifo["avg_critical_wait_min"] == 6
    assert priority["avg_critical_wait_min"] == 2


def test_only_priority_policy_skips_eligible_automated_complaints():
    complaints = [
        {"id": "low", "severity": "Low", "predicted_severity": "Low", "arrival_time": 0, "auto_handled": True},
        {"id": "critical", "severity": "Critical", "predicted_severity": "Critical", "arrival_time": 1},
    ]

    result = run_single_simulation(complaints, policy="priority", num_agents=1, handling_time=4)

    assert result["auto_handled_count"] == 1
    assert result["human_opened_count"] == 1
    assert result["avg_critical_wait_min"] == 0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"policy": "random"}, "policy"),
        ({"num_agents": 0}, "num_agents"),
        ({"mean_arrival_interval": 0}, "arrival interval"),
    ],
)
def test_rejects_invalid_simulation_settings(kwargs, message):
    with pytest.raises(ValueError, match=message):
        run_single_simulation([], **kwargs)
