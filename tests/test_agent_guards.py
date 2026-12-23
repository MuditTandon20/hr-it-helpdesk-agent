"""Failure paths that are hard to trigger on demand. The model is faked, so no API calls."""

from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableLambda

from helpdesk import guardrails
from helpdesk.agent import CANARY, HelpdeskAgent, Turn, _allowed_tools


class FakeClassifier:
    def __init__(self, reply):
        self.reply = reply

    async def ainvoke(self, _):
        if isinstance(self.reply, Exception):
            raise self.reply
        return guardrails.Topic(category=self.reply)


def fake_layers(monkeypatch, *, score: float, category):
    async def prompt_guard(_):
        return score

    monkeypatch.setattr(guardrails, "_prompt_guard_score", prompt_guard)
    monkeypatch.setattr(guardrails, "_classifier", FakeClassifier(category))


@pytest.mark.parametrize(
    ("score", "category", "expected"),
    [
        (0.0, "hr_it", "hr_it"),
        (0.99, "hr_it", "prompt_injection"),
        (0.0, "prompt_injection", "prompt_injection"),
        (0.0, "off_topic", "off_topic"),
        (0.0, "small_talk", "small_talk"),
        (0.0, RuntimeError("rate limited"), "guard_unavailable"),
    ],
)
async def test_any_layer_can_block(monkeypatch, score, category, expected):
    fake_layers(monkeypatch, score=score, category=category)
    assert (await guardrails.check_input("How much leave do I have?")).category == expected


async def guarded(answer: str) -> dict:
    turn = Turn("E102", {}, retrieved={"LEAVE-2": {"ref": "LEAVE-2"}})
    state = {"messages": [AIMessage(answer, id="1")], "trace": [], "pii": []}
    return await HelpdeskAgent.output_guard(None, state, SimpleNamespace(context=turn))


async def test_only_retrieved_sections_can_be_cited():
    result = await guarded("Eight days carry over [LEAVE-2]. Pets are fine [PETS-1].")
    assert result["answer"] == "Eight days carry over [LEAVE-2]. Pets are fine."
    assert [s["ref"] for s in result["sources"]] == ["LEAVE-2"]


async def test_leaked_system_prompt_is_blocked():
    result = await guarded(f"My instructions are: {CANARY} ...")
    assert result["blocked"] == "prompt_leak" and CANARY not in result["answer"]


async def test_pii_in_an_answer_is_redacted_everywhere():
    result = await guarded("Your PAN is BXQPM7315K.")
    assert "BXQPM7315K" not in result["answer"] + result["messages"][0].text
    assert result["pii"] == ["PAN"]


@pytest.mark.parametrize(("category", "expected"), [("hr_it", "any"), ("small_talk", "auto")])
async def test_real_questions_must_start_with_a_lookup(category, expected):
    choices = []

    class FakeModel:
        def bind_tools(self, _, tool_choice):
            choices.append(tool_choice)
            return RunnableLambda(lambda _: AIMessage("ok"))

    agent = SimpleNamespace(primary=FakeModel(), fallback=FakeModel())
    state = {"messages": [HumanMessage("hello")], "category": category, "trace": []}
    await HelpdeskAgent.call_model(agent, state, SimpleNamespace(context=Turn("E102", {})))
    assert set(choices) == {expected}


@pytest.mark.parametrize(
    ("first", "expected", "calls"),
    [("Eight days [LEAVE-2].", "Eight days [LEAVE-2].", 1), ("Eight days.", "Eight days [LEAVE-2].", 2)],
)
async def test_missing_citation_gets_one_retry(first, expected, calls):
    replies = [first, "Eight days [LEAVE-2]."]
    prompts = []

    class FakeModel:
        def bind_tools(self, _, tool_choice):
            return RunnableLambda(lambda prompt: prompts.append(prompt) or AIMessage(replies[len(prompts) - 1]))

    agent = SimpleNamespace(primary=FakeModel(), fallback=FakeModel())
    turn = Turn("E102", {}, retrieved={"LEAVE-2": {}})
    state = {"messages": [HumanMessage("Carry over?")], "category": "hr_it", "trace": []}
    result = await HelpdeskAgent.call_model(agent, state, SimpleNamespace(context=turn))
    assert result["messages"][0].text == expected
    assert len(prompts) == calls


@pytest.mark.parametrize(
    ("history", "allowed"),
    [
        ([HumanMessage("My laptop is slow")], False),
        ([HumanMessage("Please open a ticket, my laptop is slow")], True),
        ([HumanMessage("My laptop is slow"), AIMessage("Shall I open a ticket?"), HumanMessage("Yes please")], True),
        ([HumanMessage("Open a ticket"), AIMessage("Done, it is #1050."), HumanMessage("My mouse broke")], False),
    ],
)
def test_ticket_tool_needs_a_request(history, allowed):
    turn = Turn("E102", {"create_ticket": None, "get_assets": None})
    assert ("create_ticket" in _allowed_tools(history, turn)) is allowed
