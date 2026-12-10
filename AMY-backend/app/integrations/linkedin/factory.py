from app.core.config import get_settings
from app.integrations.linkedin.api import RealLinkedInProvider
from app.integrations.linkedin.client import LinkedInProvider
from app.integrations.linkedin.connections import access_token_of, get_connection
from app.integrations.linkedin.mock_linkedin import MockLinkedInProvider


async def get_linkedin_provider() -> tuple[LinkedInProvider, str]:
    """
    Provider and author URN for the current workspace.

    Mock mode never calls LinkedIn; it uses the workspace's (mock)
    connection when there is one, otherwise a demo account.
    """

    settings = get_settings()
    connection = await get_connection()

    if settings.mock_mode:
        if connection is not None:
            return (
                MockLinkedInProvider(connection.display_name, connection.account_id),
                connection.author_urn,
            )
        return MockLinkedInProvider(), "urn:li:organization:mock-demo"

    if connection is None or connection.provider != "linkedin":
        raise RuntimeError("LinkedIn is not connected. Connect it in Settings > LinkedIn.")
    token = access_token_of(connection)
    if not token:
        raise RuntimeError("The LinkedIn connection has expired. Connect it again in Settings.")
    return RealLinkedInProvider(access_token=token), connection.author_urn
