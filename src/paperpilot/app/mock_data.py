"""Two small made-up papers used while Part 1's QASPER loader is being built.

The text is written for this project and is NOT copied from QASPER or any real
paper, so it is safe to commit. It has the same shape as Part 1's document model:
sections -> paragraphs (stable IDs) -> sentences (index within the paragraph).
"""

from __future__ import annotations

MOCK_PAPERS: list[dict] = [
    {
        "doc_id": "mock-0001",
        "title": "Compact Transformers for Low-Resource Sentiment Classification",
        "abstract": (
            "We study whether small transformer encoders can match larger models on sentiment "
            "classification when only a few thousand labelled examples are available."
        ),
        "sections": [
            {
                "name": "Introduction",
                "paragraphs": [
                    {
                        "paragraph_id": "p-001",
                        "sentences": [
                            "Large pretrained encoders perform well on sentiment tasks but are costly to fine-tune.",
                            "We ask whether a compact encoder with six layers can close the gap in low-resource settings.",
                        ],
                    }
                ],
            },
            {
                "name": "Experiments",
                "paragraphs": [
                    {
                        "paragraph_id": "p-010",
                        "sentences": [
                            "We compare against three baseline models: a bag-of-words logistic regression, a BiLSTM with attention, and a full-size BERT-base encoder.",
                            "All models are trained on 4,000 labelled reviews and evaluated on a held-out set of 2,000 reviews.",
                        ],
                    },
                    {
                        "paragraph_id": "p-011",
                        "sentences": [
                            "Our compact encoder reaches 88.1 accuracy, compared with 88.9 for BERT-base and 84.3 for the BiLSTM.",
                            "The compact encoder trains 3.2 times faster than BERT-base on the same hardware.",
                        ],
                    },
                ],
            },
            {
                "name": "Conclusion",
                "paragraphs": [
                    {
                        "paragraph_id": "p-020",
                        "sentences": [
                            "Compact encoders are a practical choice when labelled data and compute are limited.",
                            "Future work will test multilingual reviews.",
                        ],
                    }
                ],
            },
        ],
    },
    {
        "doc_id": "mock-0002",
        "title": "Retrieval-Augmented Question Answering over Clinical Notes",
        "abstract": (
            "We combine keyword and dense retrieval to answer questions over long clinical notes "
            "and measure how often generated answers cite the correct passage."
        ),
        "sections": [
            {
                "name": "Method",
                "paragraphs": [
                    {
                        "paragraph_id": "p-001",
                        "sentences": [
                            "Each note is split into passages of at most 200 tokens with a one-sentence overlap.",
                            "We rank passages with BM25 and with a dense encoder, then merge the two rankings with reciprocal rank fusion.",
                        ],
                    }
                ],
            },
            {
                "name": "Results",
                "paragraphs": [
                    {
                        "paragraph_id": "p-005",
                        "sentences": [
                            "Hybrid retrieval improves evidence recall at five passages from 0.61 to 0.74.",
                            "Answer F1 improves by 4.5 points over dense retrieval alone.",
                        ],
                    }
                ],
            },
        ],
    },
]
