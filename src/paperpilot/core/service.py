"""Inject an AnswerService into Part 2 CoreBackend(module=service)."""

from collections.abc import Iterable
from functools import lru_cache

from ..app import errors
from .documents import Document
from .generation import InvalidCitation, InvalidOutput, Model, generate
from .provider import ProviderUnavailable
from .retrieval import Scope
from .retrieval.hybrid import Hybrid
from .retrieval.semantic import Encoder


class AnswerService:
    """One trusted workspace with immutable document versions and bounded indexes."""

    def __init__(self, documents: Iterable[Document], *, workspace_id: str,
                 encoder: Encoder, model: Model):
        self._model = model
        self._docs = {}
        for doc in documents:
            if doc.doc_id in self._docs:
                raise ValueError("Duplicate document ID")
            self._docs[doc.doc_id] = doc

        @lru_cache(maxsize=8)
        def index(doc_id):
            doc = self._docs[doc_id]
            scope = Scope(workspace_id, doc_id, doc.document_version)
            return Hybrid(doc, scope=scope, encoder=encoder), scope

        self._index = index

    def list_papers(self):
        return [dict(doc_id=d.doc_id, title=d.title, num_sections=len(d.sections))
                for d in self._docs.values()]

    def get_paper(self, doc_id):
        return self._docs[doc_id].to_paper()

    def answer(self, question, doc_id, history):
        # The current wire history carries no version pin. Never use it as evidence.
        doc = self._docs[doc_id]
        index, scope = self._index(doc_id)
        try:
            return generate(doc, index, scope, question, self._model)
        except InvalidCitation:
            raise errors.InvalidCitation() from None
        except InvalidOutput:
            raise errors.MalformedOutput() from None
        except ProviderUnavailable:
            raise errors.BackendUnavailable() from None
