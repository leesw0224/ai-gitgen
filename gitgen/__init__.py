"""Git 변경 사항으로 커밋 메시지와 PR 초안을 만드는 도구."""


class GitGenError(Exception):
    """사용자에게 원인을 보여 주고 끝낼 오류."""
