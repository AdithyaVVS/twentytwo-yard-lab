import os

# Local Docker credentials are development-only; a hosted process must be explicit.
if os.getenv("APP_ENV") == "production" and not os.getenv("DATABASE_URL"):
    raise RuntimeError("DATABASE_URL is required in production")
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://ipl:ipl@127.0.0.1:5433/ipl")
