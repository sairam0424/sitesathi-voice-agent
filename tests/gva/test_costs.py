import pytest
from google.genai import types

from gva import config
from gva.costs import UsageRec, cost_usd, session_cost_bounds, usage_to_rec


def rec(turn, prompt_audio=0, prompt_text=0, out_audio=0, out_text=0):
    return UsageRec(
        turn,
        {"AUDIO": prompt_audio, "TEXT": prompt_text},
        {"AUDIO": out_audio, "TEXT": out_text},
    )


def _usage(prompt=None, cands=None, thoughts=None):
    return types.GenerateContentResponseUsageMetadata(
        prompt_tokens_details=prompt,
        candidates_tokens_details=cands,
        thoughts_token_count=thoughts,
    )


def _count(modality, tokens):
    return types.ModalityTokenCount(modality=modality, token_count=tokens)


def test_audio_in_price():
    assert cost_usd({"AUDIO": 1_000_000, "TEXT": 0}, {}) == pytest.approx(3.0)


def test_audio_out_price():
    assert cost_usd({}, {"AUDIO": 1_000_000, "TEXT": 0}) == pytest.approx(12.0)


def test_mixed_fixture_exact():
    value = cost_usd({"AUDIO": 1000, "TEXT": 2000}, {"AUDIO": 500, "TEXT": 100})
    assert value == pytest.approx(0.01095, abs=1e-9)
    with pytest.raises(ValueError):
        cost_usd({"VIDEO": 1}, {})


def test_bounds_lo_le_hi():
    log = [rec(t, prompt_audio=800, out_audio=300, out_text=20) for t in range(1, 6)]
    for mode in ("per_message", "cumulative"):
        bounds = session_cost_bounds(log, usage_mode=mode)
        assert 0 < bounds.lo_usd <= bounds.hi_usd


def test_compression_caps_hi_growth():
    log = [rec(t, prompt_audio=1500) for t in range(1, 41)]
    capped = session_cost_bounds(log, window_cap=25_000, usage_mode="per_message")
    loose = session_cost_bounds(log, window_cap=100_000, usage_mode="per_message")
    assert capped.hi_usd < loose.hi_usd
    assert capped.lo_usd == pytest.approx(
        loose.lo_usd
    )  # the cap only affects the high bound


def test_basis_names_price_date_and_not_an_invoice():
    bounds = session_cost_bounds([rec(1, prompt_audio=100)])
    assert config.PRICES_AS_OF in bounds.basis
    assert "not an invoice" in bounds.basis


def test_cumulative_mode_bounds_exact():
    log = [
        rec(1, prompt_audio=1000, out_audio=500),
        rec(2, prompt_audio=1800, out_audio=400),
        rec(3, prompt_audio=2400, out_audio=300),
    ]
    bounds = session_cost_bounds(log, usage_mode="cumulative")
    assert bounds.lo_usd == pytest.approx(0.0216, abs=1e-9)
    assert bounds.hi_usd == pytest.approx(0.0342, abs=1e-9)

    # The same new tokens reported per message give the same bounds.
    per_message = [
        rec(1, prompt_audio=1000, out_audio=500),
        rec(2, prompt_audio=800, out_audio=400),
        rec(3, prompt_audio=600, out_audio=300),
    ]
    same = session_cost_bounds(per_message, usage_mode="per_message")
    assert same.lo_usd == pytest.approx(0.0216, abs=1e-9)
    assert same.hi_usd == pytest.approx(0.0342, abs=1e-9)


def test_usage_to_rec_maps_modalities_and_thoughts():
    usage = _usage(
        prompt=[
            _count(types.MediaModality.AUDIO, 1000),
            _count(types.MediaModality.TEXT, 200),
        ],
        cands=[
            _count(types.MediaModality.AUDIO, 500),
            _count(types.MediaModality.TEXT, 50),
        ],
        thoughts=40,
    )
    result = usage_to_rec(usage, turn=3)
    assert result.turn == 3
    assert dict(result.prompt) == {"AUDIO": 1000, "TEXT": 200}
    assert dict(result.output) == {"AUDIO": 500, "TEXT": 90}  # 50 text + 40 thinking


def test_usage_to_rec_handles_missing_details_and_unknown_modality():
    empty = usage_to_rec(_usage(), turn=1)
    assert dict(empty.prompt) == {"AUDIO": 0, "TEXT": 0}
    assert dict(empty.output) == {"AUDIO": 0, "TEXT": 0}

    folded = usage_to_rec(
        _usage(
            prompt=[
                _count(types.MediaModality.IMAGE, 30),
                _count(types.MediaModality.TEXT, 5),
            ]
        ),
        turn=2,
    )
    assert dict(folded.prompt) == {"AUDIO": 0, "TEXT": 35}


def test_cumulative_drop_clamps_to_zero():
    # After context compression the reported prompt total can fall; that must
    # never produce a negative cost.
    log = [rec(1, prompt_audio=1000), rec(2, prompt_audio=400)]
    bounds = session_cost_bounds(log, usage_mode="cumulative")
    assert bounds.lo_usd == pytest.approx(0.003, abs=1e-9)
    assert bounds.hi_usd >= bounds.lo_usd
