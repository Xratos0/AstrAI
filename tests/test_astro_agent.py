from google.genai import errors

import astro_agent


class _Resp:
    def __init__(self, text):
        self.text = text


class _Models:
    def __init__(self, dead):
        self.dead = set(dead)
        self.calls = []

    def generate_content(self, model, contents, config):
        self.calls.append(model)
        if model in self.dead:
            raise errors.ClientError(404, {"error": {"code": 404, "message": "gone", "status": "NOT_FOUND"}})
        return _Resp(f"ok:{model}")


class _Client:
    def __init__(self, dead):
        self.models = _Models(dead)


class _RecordingModels:
    def __init__(self):
        self.prompts = []

    def generate_content(self, model, contents, config):
        self.prompts.append((config.system_instruction, contents))
        return _Resp("NİHAİ STATÜ: ONAYLANMIŞ ÖTEGEZEGEN")  # LLM kararı değiştirmeye çalışsa bile


def test_referee_cannot_override_rule_based_verdict(monkeypatch):
    models = _RecordingModels()
    monkeypatch.setattr(astro_agent, "get_client", lambda: type("C", (), {"models": models})())
    verdict = {"status": "SAHTE POZİTİF", "reasons": ["İkincil tutulma: ŞÜPHELİ (...)"], "matched_planet": None}

    report = astro_agent.generate_astrophysics_report(
        {"target": "SYN", "period_days": 4.0, "transit_depth_percent": 1.0, "transit_duration_hours": 3.0},
        ml_results={"decision": "GEZEGEN LEHİNE", "planet_prob": 80.0}, stellar_data={}, verdict=verdict)

    referee_prompt = models.prompts[-1][1]
    assert "SAHTE POZİTİF" in referee_prompt
    assert "ONAYLANMIŞ ÖTEGEZEGEN / KUVVETLİ ADAY" not in referee_prompt
    assert report.splitlines()[0].startswith("## 🧭 SİSTEM KARARI (KURAL TABANLI): SAHTE POZİTİF")


def test_model_pool_comes_from_env(monkeypatch):
    monkeypatch.setenv("GEMINI_MODELS", "model-a, model-b")
    assert astro_agent.get_model_pool() == ["model-a", "model-b"]


def test_model_pool_default_when_env_missing(monkeypatch):
    monkeypatch.delenv("GEMINI_MODELS", raising=False)
    assert astro_agent.get_model_pool() == astro_agent.DEFAULT_MODELS


def test_retired_model_is_skipped_on_later_calls(monkeypatch):
    monkeypatch.setenv("GEMINI_MODELS", "old-model,new-model")
    monkeypatch.setattr(astro_agent.time, "sleep", lambda s: None)
    astro_agent.reset_dead_models()
    client = _Client(dead={"old-model"})

    first, used1 = astro_agent._call_llm_with_fallback(client, "sys", "prompt")
    second, used2 = astro_agent._call_llm_with_fallback(client, "sys", "prompt")

    assert (used1, used2) == ("new-model", "new-model")
    assert client.models.calls == ["old-model", "new-model", "new-model"]


def _theorist_prompt(monkeypatch, transit, stellar):
    models = _RecordingModels()
    monkeypatch.setattr(astro_agent, "get_client", lambda: type("C", (), {"models": models})())
    verdict = {"status": "ADAY", "reasons": []}
    astro_agent.generate_astrophysics_report(transit, ml_results={}, stellar_data=stellar, verdict=verdict)
    return next(c for s, c in models.prompts if "TEORİSYEN" in s)


def test_agent_dossier_does_not_invent_values(monkeypatch):
    prompt = _theorist_prompt(monkeypatch, {"target": "SYN", "period_days": 4.0}, {})
    assert "0.05 AU" not in prompt and "88.0°" not in prompt and "5778" not in prompt
    assert "ölçülmedi" in prompt


def test_agent_dossier_flags_assumed_stellar_parameters(monkeypatch):
    star = {"teff_k": 5778.0, "radius_srad": 1.0, "mass_smass": 1.0, "logg": 4.44, "is_fallback": True}
    prompt = _theorist_prompt(monkeypatch, {"target": "SYN", "period_days": 4.0}, star)
    assert "varsayım" in prompt
