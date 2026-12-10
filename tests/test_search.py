from docpilot.chunker import Chunk
from docpilot.search import SearchResult, rrf


def result(anchor: str, distance: float = 0.0) -> SearchResult:
    """A fake search result: only doc + anchor matter to rrf."""
    return SearchResult(Chunk("doc", "Title", (anchor,), anchor, "text"), distance)


def anchors(results: list[SearchResult]) -> list[str]:
    return [r.chunk.anchor for r in results]


def test_a_section_found_by_both_searches_ranks_first():
    vector = [result("a"), result("b"), result("c")]
    keyword = [result("c"), result("d")]
    # c: 1/63 + 1/61 beats a: 1/61 alone
    assert anchors(rrf([vector, keyword])) == ["c", "a", "b", "d"]


def test_a_section_found_by_both_searches_appears_once():
    merged = rrf([[result("a"), result("b")], [result("b"), result("a")]])
    assert sorted(anchors(merged)) == ["a", "b"]


def test_only_positions_matter_not_distances():
    vector = [result("a", distance=0.9), result("b", distance=0.1)]
    assert anchors(rrf([vector])) == ["a", "b"]


def test_empty_lists_give_no_results():
    assert rrf([[], []]) == []
