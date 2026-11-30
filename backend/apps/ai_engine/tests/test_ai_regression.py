import pytest
import httpx
from unittest.mock import patch, MagicMock
from apps.ai_engine.providers.ollama_provider import OllamaProvider
from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
from apps.ai_engine.providers.base import BaseAIProvider
from apps.ai_engine.workflows.agents.research_agent import research_agent_node
from apps.ai_engine.workflows.agents.topic_discovery_agent import topic_discovery_agent_node
from apps.ai_engine.workflows.agents.strategy_agent import strategy_agent_node
from apps.ai_engine.workflows.agents.script_agent import script_agent_node
from apps.ai_engine.workflows.agents.review_agent import review_agent_node


def make_test_state():
    return {
        'topic_title': 'FastAPI vs Django in 2026',
        'organization_id': '00000000-0000-0000-0000-000000000001',
        'target_language': 'en',
        'raw_sources': [],
        'research_report': {
            'primary_topic': 'FastAPI vs Django in 2026',
            'category': 'Technology',
            'target_audience': 'Developers',
            'sources_analyzed': [],
            'core_insights': ['Microservices prefer FastAPI', 'Fullstack monoliths prefer Django']
        },
        'topic_angles': {
            'angles': [
                {'angle_title': 'Speed Benchmark', 'hook_concept': 'Which is really faster in production?', 'relevance_score': 0.95, 'why_it_works': 'High search interest'}
            ]
        },
        'content_ideas': [
            {'title': 'FastAPI vs Django', 'format': 'LONG_FORM', 'audience_profile': 'Developers', 'content_angle': 'Production benchmarks', 'hook': 'Stop arguing about frameworks.'}
        ],
        'selected_idea': {
            'title': 'FastAPI vs Django', 'format': 'LONG_FORM', 'audience_profile': 'Developers', 'content_angle': 'Production benchmarks', 'hook': 'Stop arguing about frameworks.'
        },
        'script': {
            'title': 'FastAPI vs Django', 'language': 'en', 'format': 'LONG_FORM', 'hook': 'Stop arguing about frameworks.',
            'storyline': 'Comparing both frameworks.', 'scenes': [{'scene_number': 1, 'visual_cue': 'Code comparison', 'narration': 'Here is the real truth.'}],
            'call_to_action': 'Subscribe.', 'full_script_text': 'Here is the real truth.'
        },
        'review_result': None,
        'step_history': [],
        'errors': [],
        'tokens_consumed': 0,
        'status': 'INITIAL'
    }


class TestAIEngineRegression:
    def test_default_timeout_configuration(self):
        """Verify OllamaProvider and BaseAIProvider enforce 120s timeout."""
        ollama = OllamaProvider(base_url="http://127.0.0.1:11434", model_name="qwen2.5:3b")
        assert ollama.timeout == 120

        class ConcreteProvider(BaseAIProvider):
            def generate(self, prompt, **kwargs): return {"text": "ok"}
            def chat(self, messages, **kwargs): return {"text": "ok"}
            def health_check(self): return {"status": "ok"}

        concrete = ConcreteProvider(model_name="test-model")
        assert concrete.timeout == 120

    def test_simulated_slow_response_within_120s(self):
        """Verify simulated slow response within 120s succeeds."""
        ollama = OllamaProvider(base_url="http://127.0.0.1:11434", model_name="qwen2.5:3b")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {'response': '{"status": "ok"}', 'eval_count': 10}

        with patch('httpx.Client.post', return_value=mock_resp):
            res = ollama.generate("Test prompt")
            assert res['text'] == '{"status": "ok"}'

    def test_simulated_response_exceeding_120s(self):
        """Verify simulated response exceeding 120s raises ReadTimeout."""
        ollama = OllamaProvider(base_url="http://127.0.0.1:11434", model_name="qwen2.5:3b")
        with patch('httpx.Client.post', side_effect=httpx.ReadTimeout("Timeout exceeded")):
            with pytest.raises(httpx.ReadTimeout):
                ollama.generate("Test prompt")

    @pytest.mark.parametrize("name,node_fn,expected_status,history_name,output_key", [
        ("research_agent", research_agent_node, 'RESEARCH_COMPLETED', 'research_agent', 'research_report'),
        ("topic_discovery_agent", topic_discovery_agent_node, 'TOPIC_ANGLES_DISCOVERED', 'topic_discovery_agent', 'topic_angles'),
        ("strategy_agent", strategy_agent_node, 'STRATEGY_SYNTHESIZED', 'strategy_agent', 'content_ideas'),
        ("script_agent", script_agent_node, 'SCRIPT_GENERATED', 'script_agent', 'script'),
        ("review_agent", review_agent_node, 'REVIEW_COMPLETED', 'review_agent', 'review_result'),
    ])
    def test_agent_fallback_on_primary_timeout(self, name, node_fn, expected_status, history_name, output_key):
        """Verify each agent cascades to FallbackAIProvider when primary times out."""
        with patch('apps.ai_engine.providers.ollama_provider.OllamaProvider.generate_structured', side_effect=httpx.ReadTimeout("Timeout on CPU")):
            state = make_test_state()
            res = node_fn(state)
            valid_statuses = [expected_status] if expected_status != 'REVIEW_COMPLETED' else ['REVIEW_COMPLETED', 'REVISION_NEEDED']
            assert res['status'] in valid_statuses
            assert history_name in res['step_history']
            assert output_key in res and res[output_key] is not None

    @pytest.mark.parametrize("name,node_fn,expected_status,history_name,output_key", [
        ("research_agent", research_agent_node, 'RESEARCH_COMPLETED', 'research_agent', 'research_report'),
        ("topic_discovery_agent", topic_discovery_agent_node, 'TOPIC_ANGLES_DISCOVERED', 'topic_discovery_agent', 'topic_angles'),
        ("strategy_agent", strategy_agent_node, 'STRATEGY_SYNTHESIZED', 'strategy_agent', 'content_ideas'),
        ("script_agent", script_agent_node, 'SCRIPT_GENERATED', 'script_agent', 'script'),
        ("review_agent", review_agent_node, 'REVIEW_COMPLETED', 'review_agent', 'review_result'),
    ])
    def test_agent_fallback_on_primary_connection_error(self, name, node_fn, expected_status, history_name, output_key):
        """Verify each agent cascades to FallbackAIProvider when connection fails."""
        with patch('apps.ai_engine.providers.ollama_provider.OllamaProvider.generate_structured', side_effect=httpx.ConnectError("Connection refused")):
            state = make_test_state()
            res = node_fn(state)
            valid_statuses = [expected_status] if expected_status != 'REVIEW_COMPLETED' else ['REVIEW_COMPLETED', 'REVISION_NEEDED']
            assert res['status'] in valid_statuses
            assert history_name in res['step_history']
            assert output_key in res and res[output_key] is not None

    @pytest.mark.parametrize("name,node_fn,expected_status,history_name,output_key", [
        ("research_agent", research_agent_node, 'RESEARCH_COMPLETED', 'research_agent', 'research_report'),
        ("topic_discovery_agent", topic_discovery_agent_node, 'TOPIC_ANGLES_DISCOVERED', 'topic_discovery_agent', 'topic_angles'),
        ("strategy_agent", strategy_agent_node, 'STRATEGY_SYNTHESIZED', 'strategy_agent', 'content_ideas'),
        ("script_agent", script_agent_node, 'SCRIPT_GENERATED', 'script_agent', 'script'),
        ("review_agent", review_agent_node, 'REVIEW_COMPLETED', 'review_agent', 'review_result'),
    ])
    def test_agent_error_propagation_when_both_fail(self, name, node_fn, expected_status, history_name, output_key):
        """Verify graceful error propagation and 'FAILED' status when both primary and fallback fail."""
        with patch('apps.ai_engine.providers.ollama_provider.OllamaProvider.generate_structured', side_effect=RuntimeError("Primary crashed")):
            with patch('apps.ai_engine.providers.fallback_provider.FallbackAIProvider.generate_structured', side_effect=RuntimeError("Fallback disk error")):
                state = make_test_state()
                res = node_fn(state)
                assert res['status'] == 'FAILED'
                assert len(res['errors']) > 0
                assert history_name in res['step_history']

    def test_script_agent_hindi_language_fidelity(self):
        """Verify Hindi language scripts contain Devanagari script and language tag 'hi'."""
        fallback = FallbackAIProvider()
        state = make_test_state()
        state['target_language'] = 'hi'
        with patch('apps.ai_engine.workflows.agents.script_agent.get_ai_provider', return_value=fallback):
            res = script_agent_node(state)
            script = res['script']
            assert script['language'] == 'hi'
            assert len(script['scenes']) > 0
            has_devanagari = any('\u0900' <= char <= '\u097F' for char in script['scenes'][0]['narration'])
            assert has_devanagari

    def test_script_agent_english_language_fidelity(self):
        """Verify English language scripts maintain language tag 'en'."""
        fallback = FallbackAIProvider()
        state = make_test_state()
        state['target_language'] = 'en'
        with patch('apps.ai_engine.workflows.agents.script_agent.get_ai_provider', return_value=fallback):
            res = script_agent_node(state)
            script = res['script']
            assert script['language'] == 'en'
            assert len(script['scenes']) > 0

    def test_research_pipeline_hindi_topic_timeout_fallback(self):
        """
        Regression test for DEF-009 / failed task 9a47152c-197f-4349-b923-1b298f19f69c:
        Verify full 5-agent pipeline cascades seamlessly to FallbackAIProvider when
        primary Ollama times out on a Hindi topic, extracting topic title, generating
        Devanagari script, and producing valid content ideas.
        """
        from apps.ai_engine.workflows.graph import run_full_pipeline

        hindi_topic = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"
        
        # Primary Ollama provider raises ReadTimeout across all nodes
        with patch('apps.ai_engine.providers.ollama_provider.OllamaProvider.generate_structured', side_effect=httpx.ReadTimeout("timed out")):
            result = run_full_pipeline(
                topic_title=hindi_topic,
                organization_id="00000000-0000-0000-0000-000000000001",
                language="hi"
            )

            assert result['status'] in ['REVIEW_COMPLETED', 'SCRIPT_GENERATED']
            assert len(result.get('errors', [])) == 0
            assert result['research_report'] is not None
            assert result['research_report']['primary_topic'] == hindi_topic
            assert len(result.get('content_ideas', [])) > 0
            
            script = result.get('script')
            assert script is not None
            assert script['language'] == 'hi'
            assert any('\u0900' <= char <= '\u097F' for char in script['full_script_text'])
            assert result['step_history'] == ['research_agent', 'topic_discovery_agent', 'strategy_agent', 'script_agent', 'review_agent']

    @pytest.mark.django_db
    def test_failed_task_metadata_retention(self):
        """
        Verify failed research workflows preserve diagnostic metadata in TaskExecution
        instead of losing failure context.
        """
        from apps.core.services.task_lifecycle import TaskLifecycleManager
        from apps.core.models import TaskExecution

        test_task_id = "test-diag-failure-001"
        TaskLifecycleManager.register_task(test_task_id, 'RESEARCH_WORKFLOW')
        TaskLifecycleManager.start_task(test_task_id)

        exc = RuntimeError("Research Agent failed: timed out; fallback failed: connection refused")
        TaskLifecycleManager.fail_task(
            test_task_id,
            exc,
            is_retryable=False,
            metadata={
                'topic_title': 'भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ',
                'failed_step': 'research_agent',
                'errors': [str(exc)]
            }
        )

        task = TaskExecution.objects.get(task_id=test_task_id)
        assert task.status == 'FAILED'
        assert task.is_retryable is False
        assert 'timed out' in task.error_summary
        assert task.metadata['failed_step'] == 'research_agent'
        assert len(task.metadata['errors']) == 1
