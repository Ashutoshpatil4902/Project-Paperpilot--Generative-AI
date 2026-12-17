"""Inject an AnswerService into Part 2 CoreBackend(module=service)."""

from collections.abc import Iterable
from functools import lru_cache

from ..app import errors
from .conversation import Conversation, Unresolved
from .documents import Document
from .generation import InvalidCitation, InvalidOutput, Model, _context, clarification, generate
from .provider import ProviderUnavailable
from .retrieval import Scope
from .retrieval.hybrid import Hybrid
from .retrieval.semantic import Encoder


class AnswerService:
    """One trusted workspace with immutable document versions and bounded indexes."""

    def __init__(self, documents: Iterable[Document], *, workspace_id: str,
                 encoder: Encoder, model: Model, build_index=None, context=_context):
        """Part 3 replaces build_index and context to compare baselines."""
        self._model = model
        self._context = context
        build_index = build_index or (lambda doc, scope: Hybrid(doc, scope=scope, encoder=encoder))
        self._conversation = Conversation()
        self._docs = {}
        for doc in documents:
            if doc.doc_id in self._docs:
                raise ValueError("Duplicate document ID")
            self._docs[doc.doc_id] = doc

        @lru_cache(maxsize=8)
        def index(doc_id):
            doc = self._docs[doc_id]
            scope = Scope(workspace_id, doc_id, doc.document_version)
            return build_index(doc, scope), scope

        self._index = index

    def list_papers(self):
        return [dict(doc_id=d.doc_id, title=d.title, num_sections=len(d.sections))
                for d in self._docs.values()]

    def get_paper(self, doc_id):
        return self._docs[doc_id].to_paper()

    def answer(self, question, doc_id, history):
        doc = self._docs[doc_id]
        if not isinstance(question, str) or not question.strip() or len(question) > 2000:
            raise ValueError("Invalid question length")
        try:
            follow_up = self._conversation.resolve(doc, question, history)
        except Unresolved:
            return clarification(doc)
        index, scope = self._index(doc_id)
        try:
            record = generate(doc, index, scope, follow_up.question if follow_up else question,
                              self._model, follow_up=follow_up, context=self._context)
            self._conversation.remember(doc, record)
            return record
        except InvalidCitation:
            raise errors.InvalidCitation() from None
        except InvalidOutput:
            raise errors.MalformedOutput() from None
        except ProviderUnavailable:
            raise errors.BackendUnavailable() from None
