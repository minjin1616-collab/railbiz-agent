"""즉시 실행 스크립트 — 스케줄 없이 지금 바로 작업을 실행합니다."""
import sys
import os

sys.argv.append("--run-now")
sys.path.insert(0, os.path.dirname(__file__))

from main import main
main()
