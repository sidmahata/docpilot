from types import SimpleNamespace

from docpilot.ask import IDK, ask
from docpilot.chunker import Chunk
from docpilot.search import SearchResult


class FakeClient:
    """Stands in for anthropic.Anthropic: records each call, returns a canned reply."""

    def __init__(self, reply: str):
        self.reply = reply
        self.calls: list[dict] = []
        self.messages = self  # so client.messages.create(...) works

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.reply)])


def results(distance: float) -> list[SearchResult]:
    chunk = Chunk(
        "facades", "Facades", ("Introduction",), "introduction", "Facades are..."
    )
    return [SearchResult(chunk, distance)]


def fake_search(found: list[SearchResult], keyword_matched: bool):
    def hybrid_search(conn, question, k):
        return found, keyword_matched

    return hybrid_search


def test_weak_retrieval_says_i_dont_know_without_calling_the_llm(monkeypatch):
    # Patch the name ask.py looks up (docpilot.ask), not where it was defined.
    monkeypatch.setattr("docpilot.ask.hybrid_search", fake_search(results(0.9), False))
    client = FakeClient("should never be used")

    answer = ask(None, client, "model", "how do I bake bread?")

    assert answer.text == IDK
    assert answer.sources == []
    assert client.calls == []


def test_a_keyword_match_passes_the_gate_even_when_distance_is_high(monkeypatch):
    monkeypatch.setattr("docpilot.ask.hybrid_search", fake_search(results(0.9), True))
    client = FakeClient("Use whereHas. [1]")

    answer = ask(None, client, "model", "whereHas")

    assert answer.text == "Use whereHas. [1]"
    assert len(client.calls) == 1


def test_sources_are_numbered_from_one_in_the_prompt(monkeypatch):
    monkeypatch.setattr("docpilot.ask.hybrid_search", fake_search(results(0.2), False))
    client = FakeClient("A facade is a class. [1]")

    answer = ask(None, client, "model", "what is a facade?")

    prompt = client.calls[0]["messages"][0]["content"]
    assert prompt.startswith("[1] facades > Introduction\nFacades are...")
    assert prompt.endswith("Question: what is a facade?")
    assert answer.text == "A facade is a class. [1]"
    assert len(answer.sources) == 1


def test_a_refusal_tacked_onto_a_real_answer_is_removed(monkeypatch):
    monkeypatch.setattr("docpilot.ask.hybrid_search", fake_search(results(0.2), False))
    client = FakeClient(f"A facade is a class. [1]\n\n{IDK}")

    answer = ask(None, client, "model", "what is a facade?")

    assert answer.text == "A facade is a class. [1]"


def test_a_pure_refusal_from_the_llm_lists_no_sources(monkeypatch):
    monkeypatch.setattr("docpilot.ask.hybrid_search", fake_search(results(0.2), False))
    client = FakeClient(f"  {IDK}\n")

    answer = ask(None, client, "model", "something the sources don't cover")

    assert answer.text == IDK
    assert answer.sources == []
