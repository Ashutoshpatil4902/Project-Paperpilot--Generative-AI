
"""
PaperPilot — QASPER Document Processing
Part 1: AI Core

Converts QASPER papers into structured, traceable passages.

Passage identifiers are derived from paper, section,
and paragraph positions within the source document.
"""

from dataclasses import asdict, dataclass
from typing import Any

QASPER_NAME = "allenai/qasper"
# datasets>=4 no longer runs QASPER's loading script, so read the Parquet copy
# that Hugging Face converts automatically.
QASPER_REVISION = "refs/convert/parquet"


def load_qasper(split: str | None = None):
    """Load QASPER from the pinned Parquet revision.

    The single QASPER loader for the project: Part 1 scripts and Part 3
    evaluation should call this instead of `datasets.load_dataset` directly.
    `split` accepts Hugging Face slicing such as "train[:100]"; None loads all
    splits as a DatasetDict.
    """

    from datasets import load_dataset  # imported here so offline tests need no download

    return load_dataset(QASPER_NAME, revision=QASPER_REVISION, split=split)


@dataclass(frozen=True)
class Passage:
    paper_id: str
    passage_id: str
    section_id: str
    section_name: str
    section_index: int
    paragraph_index: int
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


def extract_passages(paper: dict[str, Any]) -> list[Passage]:
    """Extract individual paragraphs from a QASPER paper."""

    paper_id = str(paper["id"])
    full_text = paper["full_text"]

    section_names = full_text["section_name"]
    section_paragraphs = full_text["paragraphs"]

    if len(section_names) != len(section_paragraphs):
        raise ValueError(
            f"Section/paragraph mismatch for paper {paper_id}"
        )

    passages = []

    for section_index, (section_name, paragraphs) in enumerate(
        zip(section_names, section_paragraphs)
    ):
        section_id = f"{paper_id}:s{section_index}"

        for paragraph_index, paragraph in enumerate(paragraphs):
            if not isinstance(paragraph, str):
                raise TypeError(
                    f"Invalid paragraph in {section_id}"
                )

            text = paragraph.strip()

            if not text:
                continue

            passage_id = (
                f"{section_id}:p{paragraph_index}"
            )

            passage = Passage(
                paper_id=paper_id,
                passage_id=passage_id,
                section_id=section_id,
                section_name="" if section_name is None else str(section_name),
                section_index=section_index,
                paragraph_index=paragraph_index,
                text=text,
            )

            passages.append(passage)

    return passages


def find_passage(
    passages: list[Passage],
    passage_id: str,
) -> Passage | None:
    """Find a passage using its exact identifier."""

    for passage in passages:
        if passage.passage_id == passage_id:
            return passage

    return None


def validate_passage(
    paper: dict[str, Any],
    passage: Passage,
) -> bool:
    """Check that the passage matches its source paragraph."""

    if str(paper["id"]) != passage.paper_id:
        return False

    for index in (passage.section_index, passage.paragraph_index):
        if type(index) is not int or index < 0:
            return False

    sections = paper["full_text"]["paragraphs"]
    names = paper["full_text"]["section_name"]

    try:
        original_text = sections[
            passage.section_index
        ][passage.paragraph_index]

        original_section = names[passage.section_index]

    except (IndexError, TypeError, KeyError):
        return False

    if not isinstance(original_text, str) or not original_text.strip():
        return False

    expected_section_id = (
        f"{passage.paper_id}:s{passage.section_index}"
    )

    expected_passage_id = (
        f"{expected_section_id}:p{passage.paragraph_index}"
    )

    return (
        passage.section_id == expected_section_id
        and passage.passage_id == expected_passage_id
        and passage.section_name == ("" if original_section is None else str(original_section))
        and passage.text == original_text.strip()
    )
