from app.orchestrator.router import CommandRouter


def test_research_command():
    router = CommandRouter()

    result = router.classify(
        "Research AI agent trends"
    )

    assert result == "RESEARCH"


def test_competitor_command():
    router = CommandRouter()

    result = router.classify(
        "Find what our competitors are posting"
    )

    assert result == "COMPETITOR_RESEARCH"


def test_keyword_command():
    router = CommandRouter()

    result = router.classify(
        "Find keywords and hashtags for AI automation"
    )

    assert result == "KEYWORD_RESEARCH"


def test_general_command():
    router = CommandRouter()

    result = router.classify(
        "Show me my dashboard"
    )

    assert result == "GENERAL"

def test_content_request_mentioning_publishing_is_content():
    router = CommandRouter()

    result = router.classify(
        "Write a LinkedIn post about publishing workflows"
    )

    assert result == "CONTENT_GENERATION"


def test_schedule_command_still_detected():
    router = CommandRouter()

    assert router.classify("Schedule the post for tomorrow") == "LINKEDIN_SCHEDULE"


def test_creative_request_not_hijacked_by_content_rule():
    router = CommandRouter()

    assert (
        router.classify("Create an image for the LinkedIn post")
        == "CREATIVE_GENERATION"
    )


def test_campaign_commands():
    router = CommandRouter()

    assert router.classify("Create a poster about our new rye bread") == "CAMPAIGN"
    assert router.classify("Research green steel and write a post") == "CAMPAIGN"
    assert router.classify("Make a LinkedIn post with an image about hiring") == "CAMPAIGN"
    assert router.classify("Create a poster for the post") == "CREATIVE_GENERATION"


def test_intelligence_commands():
    router = CommandRouter()
    assert router.classify("Run the trend radar") == "TREND_SCAN"
    assert router.classify("Give me post ideas from the news") == "TREND_SCAN"
    assert router.classify("Check competitors' blogs for new posts") == "COMPETITOR_WATCH"
    assert router.classify("Run the competitor watch") == "COMPETITOR_WATCH"
    assert router.classify("Find what our competitors are posting") == "COMPETITOR_RESEARCH"
    assert router.classify("Research news about retail AI") == "RESEARCH"
