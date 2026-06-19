import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
BLOG_AUTHOR = os.getenv("BLOG_AUTHOR", "")

# 네이버 SEO 기준
MIN_CHARS = 1300
MIN_PHOTOS = 15
KEYWORD_REPEAT_MIN = 3
KEYWORD_REPEAT_MAX = 5
KEYWORDS_IN_TITLE = 3

# 경로
ROOT_DIR = Path(__file__).parent.parent
INPUT_DIR = ROOT_DIR / "input"
OUTPUT_DIR = ROOT_DIR / "output"

OUTPUT_DIR.mkdir(exist_ok=True)
