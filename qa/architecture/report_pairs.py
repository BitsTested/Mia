"""One disposable synthetic conversation per process, no profile reuse."""
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root),str(root/'qa'/'096')]
import context_scope
import testimony
from mia_mind import LocalModel
import mia_cognition
import paired


def tested_answer(self,message,context):
    return testimony.answer(self,message,context_scope.scoped(message,context))


if __name__ == '__main__':
    mia_cognition.conversational_language=context_scope.language
    LocalModel.answer=tested_answer
    LocalModel._open_chat=testimony.chat
    paired.main()
