import os

# Tests always run fully offline in mock mode, whatever a local .env says.
os.environ["MOCK_MODE"] = "true"
os.environ["AI_PROVIDER"] = "mock"
os.environ["AI_IMAGE_PROVIDER"] = "mock"
