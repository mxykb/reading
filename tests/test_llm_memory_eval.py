from app.llm.client import MockReadingCoachLLM


def test_mock_llm_returns_turn_memory_evaluation_payload() -> None:
    llm = MockReadingCoachLLM()

    payload = llm.evaluate_turn_memory(
        user_input="我希望以后给我更具体的行动建议",
        assistant_response="我会把建议收敛成一两个可执行动作",
        segment_context=["user: 最近我总想把阅读和行动连起来"],
        long_term_facts=[],
    )

    assert 0 <= payload.conversation_quality_score <= 100
    assert isinstance(payload.long_term_facts, list)
    assert payload.long_term_fact_signal is True


def test_mock_llm_returns_phase_memory_summary() -> None:
    llm = MockReadingCoachLLM()
    payload = llm.summarize_phase_memory(turns=["user: A", "assistant: B"] * 10)
    assert payload.source_turn_count == 20
