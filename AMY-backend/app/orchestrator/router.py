import re


class CommandRouter:
    """
    Converts natural-language commands into AMY intents.
    """

    RESEARCH_PATTERNS = [
        r"\bresearch\b",
        r"\bresearching\b",
        r"\btrend(s)?\b",
        r"\bwhat is happening\b",
        r"\bfind information\b",
        r"\bwhat'?s new\b",
        r"\bwhat'?s trending\b",
        r"\bnews\b",
    ]

    COMPETITOR_PATTERNS = [
        r"\bcompetitor(s)?\b",
        r"\bcompetition\b",
        r"\bother companies\b",
        r"\bcompetitive\b",
        r"\bwhat .* competitors\b",
    ]

    KEYWORD_PATTERNS = [
        r"\bkeyword(s)?\b",
        r"\bhashtag(s)?\b",
        r"\bsearch term(s)?\b",
    ]

    CONTENT_PATTERNS = [
        r"\bcreate .*post\b",
        r"\bwrite .*post\b",
        r"\bgenerate .*post\b",
        r"\bcreate .*linkedin\b",
        r"\bwrite .*linkedin\b",
        r"\bcontent\b",
        r"\bpost idea\b",
        r"\blinkedin post\b",
    ]

    CREATIVE_PATTERNS = [
        r"\bcreate .*image\b",
        r"\bgenerate .*image\b",
        r"\bmake .*image\b",
        r"\bcreate .*visual\b",
        r"\bmake .*visual\b",
        r"\bcreate .*graphic\b",
        r"\bgenerate .*creative\b",
        r"\b(create|make|generate|design) .*poster\b",
    ]

    # Full pipeline: research -> post -> poster.
    CAMPAIGN_PATTERNS = [
        r"\bcampaign\b",
        r"\bposter\b",
        r"\bpost with (an? )?(image|poster|visual|graphic|creative)\b",
        r"\bresearch\b.*\b(and|then)\b.*\b(write|create|draft|make)\b",
        r"\bend[- ]to[- ]end\b",
    ]

    # "... for the post" means: a visual for an existing post.
    EXISTING_POST_PATTERN = r"\bfor (the|this|that|my|our|last|latest) (linkedin )?post\b"

    LINKEDIN_PATTERNS = [
        r"\bpublish\b",
        r"\bpost on linkedin\b",
        r"\blinkedin publish\b",
        r"\bpublish on linkedin\b",
    ]

    SCHEDULE_PATTERNS = [
        r"\bschedule\b",
        r"\bscheduled\b",
        r"\bschedule .*post\b",
        r"\bschedule .*linkedin\b",
    ]

    # "Plan 4 weeks of posts", "make a content calendar for next month".
    PLAN_PATTERNS = [
        r"\bplan\b.*\b(\d+|one|two|three|four|five|six|seven|eight)\s+weeks?\b",
        r"\bplan\b.*\b(next|this|the coming)\s+(week|month)\b",
        r"\bcontent (plan|calendar)\b",
        r"\b(calendar )?autopilot\b",
    ]

    # A command that *starts* by asking for new content is a content
    # request even if its topic mentions publishing or scheduling
    # (e.g. "write a post about scheduling tools").
    CONTENT_FIRST_PATTERN = (
        r"^(please\s+)?(amy[,\s]+)?(create|write|generate|draft)\b"
        r".*\b(post|linkedin|content)\b"
    )

    def classify(
        self,
        command: str,
    ) -> str:
        """
        Classify a command into an AMY intent.
        """

        normalized = (
            command
            .lower()
            .strip()
        )

        if not normalized:
            return "GENERAL"

        if any(re.search(pattern, normalized) for pattern in self.PLAN_PATTERNS):
            return "CONTENT_PLAN"

        if any(
            re.search(pattern, normalized) for pattern in self.CAMPAIGN_PATTERNS
        ) and not re.search(self.EXISTING_POST_PATTERN, normalized) and not any(
            re.search(pattern, normalized) for pattern in self.SCHEDULE_PATTERNS
        ):
            return "CAMPAIGN"

        if re.search(
            self.CONTENT_FIRST_PATTERN,
            normalized,
        ) and not any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.CREATIVE_PATTERNS
        ):
            return "CONTENT_GENERATION"

        # -----------------------------------------------------
        # Scheduling
        # -----------------------------------------------------

        if any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.SCHEDULE_PATTERNS
        ):
            return "LINKEDIN_SCHEDULE"

        # -----------------------------------------------------
        # LinkedIn publishing
        # -----------------------------------------------------

        if any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.LINKEDIN_PATTERNS
        ):
            return "LINKEDIN_PUBLISH"

        # -----------------------------------------------------
        # Creative / image generation
        # -----------------------------------------------------

        if any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.CREATIVE_PATTERNS
        ):
            return "CREATIVE_GENERATION"

        # -----------------------------------------------------
        # Content generation
        # -----------------------------------------------------

        if any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.CONTENT_PATTERNS
        ):
            return "CONTENT_GENERATION"

        # -----------------------------------------------------
        # Competitor research
        # -----------------------------------------------------

        if any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.COMPETITOR_PATTERNS
        ):
            return "COMPETITOR_RESEARCH"

        # -----------------------------------------------------
        # Keyword / hashtag research
        # -----------------------------------------------------

        if any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.KEYWORD_PATTERNS
        ):
            return "KEYWORD_RESEARCH"

        # -----------------------------------------------------
        # General research
        # -----------------------------------------------------

        if any(
            re.search(
                pattern,
                normalized,
            )
            for pattern in self.RESEARCH_PATTERNS
        ):
            return "RESEARCH"

        return "GENERAL"