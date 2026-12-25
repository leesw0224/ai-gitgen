"""AI 커밋/PR 자동 생성기 실행 파일. 사용법: python main.py --help"""
import sys

from gitgen.cli import main

if __name__ == "__main__":
    sys.exit(main())
