"""Scheduler for automated daily data collection and results update."""

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, date, timedelta
from loguru import logger
import sys

from src.data_collection.collector import DataCollector
from src.results_fetcher.results_updater import ResultsUpdater

# Configure logging
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    level="INFO"
)
logger.add(
    "logs/scheduler_{time}.log",
    rotation="1 day",
    retention="30 days",
    level="DEBUG"
)


class NBADataScheduler:
    """Scheduler for NBA data collection and results updates."""

    def __init__(self):
        self.collector = DataCollector()
        self.results_updater = ResultsUpdater()
        self.scheduler = BlockingScheduler()
        logger.info("NBADataScheduler initialized")

    def job_collect_daily_data(self):
        """Job: Collect today's games with stats and betting odds."""
        logger.info("=" * 80)
        logger.info("SCHEDULED JOB: Daily Data Collection")
        logger.info("=" * 80)

        try:
            games = self.collector.run_daily_collection()
            logger.success(f"✅ Daily collection completed: {len(games)} games")
        except Exception as e:
            logger.error(f"❌ Daily collection failed: {e}")
            import traceback
            traceback.print_exc()

    def job_update_results(self):
        """Job: Update results for yesterday's games."""
        logger.info("=" * 80)
        logger.info("SCHEDULED JOB: Update Results")
        logger.info("=" * 80)

        try:
            yesterday = date.today() - timedelta(days=1)
            updated = self.results_updater.update_game_results(yesterday)
            logger.success(f"✅ Results update completed: {updated} games")
        except Exception as e:
            logger.error(f"❌ Results update failed: {e}")
            import traceback
            traceback.print_exc()

    def job_backfill_missing(self):
        """Job: Backfill any missing results (weekly)."""
        logger.info("=" * 80)
        logger.info("SCHEDULED JOB: Backfill Missing Results")
        logger.info("=" * 80)

        try:
            updated = self.results_updater.backfill_missing_results()
            logger.success(f"✅ Backfill completed: {updated} games")
        except Exception as e:
            logger.error(f"❌ Backfill failed: {e}")
            import traceback
            traceback.print_exc()

    def setup_schedule(self):
        """Configure scheduled jobs."""

        # Job 1: Daily data collection (8:00 AM Poland time)
        # Zbiera dzisiejsze mecze z kursami przed rozpoczęciem
        self.scheduler.add_job(
            self.job_collect_daily_data,
            trigger=CronTrigger(hour=8, minute=0),
            id='daily_collection',
            name='Daily Data Collection (8:00 AM)',
            replace_existing=True
        )
        logger.info("✅ Scheduled: Daily Collection at 8:00 AM")

        # Job 2: Update results (2:00 PM Poland time)
        # Aktualizuje wyniki wczorajszych meczów (już się skończyły)
        self.scheduler.add_job(
            self.job_update_results,
            trigger=CronTrigger(hour=14, minute=0),
            id='update_results',
            name='Update Results (2:00 PM)',
            replace_existing=True
        )
        logger.info("✅ Scheduled: Update Results at 2:00 PM")

        # Job 3: Backfill missing results (Sunday 3:00 AM)
        # Raz w tygodniu sprawdza czy czegoś nie brakuje
        self.scheduler.add_job(
            self.job_backfill_missing,
            trigger=CronTrigger(day_of_week='sun', hour=3, minute=0),
            id='backfill_missing',
            name='Backfill Missing (Sunday 3:00 AM)',
            replace_existing=True
        )
        logger.info("✅ Scheduled: Backfill Missing Results (Sunday 3:00 AM)")

    def run(self):
        """Start the scheduler."""
        logger.info("=" * 80)
        logger.info("NBA Data Scheduler Starting...")
        logger.info("=" * 80)

        self.setup_schedule()

        logger.info("\n🚀 Scheduler is running. Press Ctrl+C to stop.\n")
        logger.info("Scheduled jobs:")
        for job in self.scheduler.get_jobs():
            logger.info(f"  - {job.name}")

        try:
            self.scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("\n⏹️  Scheduler stopped by user")
            self.scheduler.shutdown()


def main():
    """Main entry point."""
    scheduler = NBADataScheduler()
    scheduler.run()


if __name__ == "__main__":
    main()
