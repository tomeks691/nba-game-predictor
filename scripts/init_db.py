"""Initialize database tables."""

import sys
sys.path.insert(0, '/app')

from loguru import logger

# IMPORTANT: Import models BEFORE calling init_db()
# This registers them with SQLAlchemy Base
from src.db_models import Game, TeamStats, Injury, Schedule, Prediction
from src.database import init_db

if __name__ == "__main__":
    logger.info("Initializing database...")
    logger.info(f"Models loaded: Game, TeamStats, Injury, Schedule, Prediction")

    try:
        init_db()
        logger.success("✅ Database initialized successfully!")
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
