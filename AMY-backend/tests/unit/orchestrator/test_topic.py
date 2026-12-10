import pytest

from app.orchestrator.executor import topic_from_command


@pytest.mark.parametrize(
    ("command", "topic"),
    [
        ("Write a LinkedIn post about our new rye sourdough", "our new rye sourdough"),
        ("please create a post on warehouse robots.", "warehouse robots"),
        ("Research AI agent trends", "Research AI agent trends"),
        ("Suggest keywords and hashtags for demand forecasting", "demand forecasting"),
        ("about", "about"),
    ],
)
def test_topic_from_command(command, topic):
    assert topic_from_command(command) == topic
