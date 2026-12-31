import os

# Local development database from docker-compose.yml. Override for hosted databases.
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://ipl:ipl@127.0.0.1:5433/ipl")
