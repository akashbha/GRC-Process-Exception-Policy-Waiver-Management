import os
import datetime
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DB_PATH = os.getenv("DB_PATH", "db/grc.db")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost/grc_db")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
DATA_DIR = os.getenv("DATA_DIR", "data/")
REPORTS_DIR = os.getenv("REPORTS_DIR", "reports/")

ALERT_EXPIRY_DAYS = int(os.getenv("ALERT_EXPIRY_DAYS", 7))
STALE_REVIEW_DAYS = int(os.getenv("STALE_REVIEW_DAYS", 30))
LONG_RUNNING_DAYS = int(os.getenv("LONG_RUNNING_DAYS", 180))

EXCEPTION_TYPES = [
    "Access_Exception",
    "Password_Policy_Exception",
    "Data_Export_Exception",
    "Firewall_Rule_Exception",
    "Encryption_Waiver",
    "MFA_Exemption",
]

RISK_LEVELS = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

LIFECYCLE_STATES = [
    "REQUESTED",
    "REVIEWED",
    "APPROVED",
    "ACTIVE",
    "RENEWAL_REQUESTED",
    "RE_APPROVED",
    "REVOKED",
    "EXPIRED",
]

ANOMALY_TYPES = [
    "EXPIRED_ACTIVE_EXCEPTION",
    "CRITICAL_RISK_EXCEPTION",
    "LONG_RUNNING_EXCEPTION",
    "HIGH_RISK_LONG_EXCEPTION",
    "STALLED_REVIEW",
]

BASE_RISK_SCORES = {
    "Access_Exception": 40,
    "Password_Policy_Exception": 20,
    "Data_Export_Exception": 30,
    "Firewall_Rule_Exception": 25,
    "Encryption_Waiver": 35,
    "MFA_Exemption": 20,
}

def get_reference_date(db_path=None) -> datetime.date:
    """
    Compute the reference date dynamically from the database.

    Logic (in priority order):
    1. If REFERENCE_DATE_OVERRIDE env var is set:
       Use that date (format YYYY-MM-DD)
       This lets judges pin a specific date if needed

    2. If DB exists and has data:
       SELECT MAX(end_date) FROM exceptions
       Parse the result as datetime.date
       Add 30 days buffer: reference = max_end_date + 30 days
       This ensures we are always "ahead" of the data

    3. If DB is empty or does not exist:
       Fall back to datetime.date.today()

    Return: datetime.date object
    """
    import os, datetime
    override = os.getenv("REFERENCE_DATE_OVERRIDE")
    if override:
        try:
            return datetime.date.fromisoformat(override)
        except ValueError:
            pass
    try:
        from src.database import DatabaseManager
        db = DatabaseManager()
        conn = db.get_connection()
        result = conn.execute(
            "SELECT MAX(end_date) FROM exceptions"
        ).fetchone()
        db.close()
        if result and result[0]:
            # Convert string to date (handling possible time parts or just YYYY-MM-DD)
            # Since postgres might return datetime or string, handle accordingly
            max_date_str = str(result[0]).split(' ')[0]
            max_date = datetime.date.fromisoformat(max_date_str)
            return max_date + datetime.timedelta(days=30)
    except Exception as e:
        pass
    return datetime.date.today()


SMTP_HOST     = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT     = int(os.getenv("SMTP_PORT", 587))
SMTP_USER     = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM     = os.getenv("SMTP_FROM", "grc-alerts@sg.com")
SMTP_ENABLED  = os.getenv("SMTP_ENABLED","false").lower() == "true"

