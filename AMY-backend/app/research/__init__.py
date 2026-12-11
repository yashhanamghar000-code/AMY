"""
Research engine: real web search + page extraction, independent of any AI model.

    search (DuckDuckGo HTML or self-hosted SearXNG)
      -> fetch pages (httpx; Playwright optional for JS pages)
      -> extract readable text (BeautifulSoup)
      -> ResearchBundle (numbered sources) -> passed to the content model

Only URLs that were actually returned by search or fetched may be cited.
"""
