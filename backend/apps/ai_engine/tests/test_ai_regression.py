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

    def test_quality_gate_rejects_defective_hindi_phrases(self):
        """
        DEF-QG-001: Ensure deterministic quality gate strictly rejects defective,
        corrupted, or mistranslated Hindi phrases like 'चैरिटी' or 'ग्राहक नियमित'.
        """
        from apps.ai_engine.services.quality_gate import ScriptQualityGate

        topic = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"
        defective_script = (
            "क्या आप जानते हैं कि शिव के विश्वासों की एक चैरिटी: पौराणिक कविताओं में शिव के विश्वासों की व्याख्या कैसे डाला जा सकता है? "
            "ग्राहक नियमित कथाओं में शिव के विश्वासों को व्याख्या करना चाहिए। हर हर महादेव।"
        )
        res = ScriptQualityGate.evaluate(topic_title=topic, script_text=defective_script, language='hi', title="शिव के विश्वासों की एक चैरिटी")
        assert res['passed'] is False
        assert 'CORRUPTED_PHRASE' in res['defect_flags']
        assert any('चैरिटी' in r for r in res['reasons'])

    def test_quality_gate_rejects_off_topic_and_incomplete(self):
        """
        DEF-QG-002: Ensure quality gate rejects off-topic scripts and truncated scripts.
        """
        from apps.ai_engine.services.quality_gate import ScriptQualityGate

        topic = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"
        short_script = "यह बहुत छोटा है।"
        res_short = ScriptQualityGate.evaluate(topic_title=topic, script_text=short_script, language='hi')
        assert res_short['passed'] is False
        assert 'INCOMPLETE_SCRIPT' in res_short['defect_flags']

        unrelated_script = (
            "आज हम सीखेंगे कि पायथन में फास्ट-एपीआई और डॉकर का उपयोग करके माइक्रोसर्विसेज कैसे बनाई जाती हैं। "
            "यह तकनीक डेवलपर्स के लिए बहुत उपयोगी है और प्रोडक्शन में लागत घटाती है।"
        )
        res_offtopic = ScriptQualityGate.evaluate(topic_title=topic, script_text=unrelated_script, language='hi')
        assert res_offtopic['passed'] is False
        assert 'OFF_TOPIC' in res_offtopic['defect_flags']

    def test_quality_gate_accepts_fluent_hindi_script(self):
        """
        DEF-QG-003: Ensure valid, culturally authentic 5-point Hindi scripts pass the 100-pt quality gate cleanly,
        while old generic filler scripts are strictly rejected.
        """
        from apps.ai_engine.services.quality_gate import ScriptQualityGate

        topic = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"

        # 1. Generic filler (like previous 753fa8dc draft) MUST fail!
        generic_filler = (
            "क्या आप जानते हैं कि भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ की एक रैर 60 सेकंड से कम योजना?\n\n"
            "हर हर महादेव। सनातन धर्म में भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ केवल कथाएँ नहीं हैं, बल्कि इनके पीछे छुपा है सृष्टि और जीवन का शाश्वत दर्शन।\n\n"
            "पौराणिक ग्रंथों और मान्यताओं के अनुसार, इन रहस्यों को समझकर हम भारतीय संस्कृति के मूल तत्व और भक्ति मार्ग को आत्मसात कर सकते हैं।\n\n"
            "यदि आपको यह आध्यात्मिक विश्लेषण पसंद आया, तो वीडियो को लाइक करें और चैनल को सब्सक्राइब करें।"
        )
        bad_res = ScriptQualityGate.evaluate(topic_title=topic, script_text=generic_filler, language='hi', title=topic, format_type='SHORTS', scenes=[])
        assert bad_res['passed'] is False
        assert 'GENERIC_FILLER' in bad_res['defect_flags'] or 'CORRUPTED_PHRASE' in bad_res['defect_flags']

        # 2. Genuine 5-point Shiva Hindi script MUST pass >= 75/100!
        valid_points = [
            {'point_number': 1, 'heading': 'तीसरा नेत्र (त्रिनेत्र)', 'explanation': 'मान्यता के अनुसार शिव का तीसरा नेत्र उच्च ज्ञान, विवेक और अंतर्दृष्टि का प्रतीक माना जाता है।', 'claim_type': 'SYMBOLIC_INTERPRETATION'},
            {'point_number': 2, 'heading': 'नीलकंठ स्वरूप', 'explanation': 'समुद्र मंथन से निकले हलाहल विष को सृष्टि की रक्षा के लिए शिव ने अपने कंठ में धारण किया, जिससे वे नीलकंठ कहलाए।', 'claim_type': 'SCRIPTURE_SUPPORTED'},
            {'point_number': 3, 'heading': 'जटाओं में गंगा का स्थान', 'explanation': 'धार्मिक मान्यता है कि स्वर्ग से उतरती गंगा के वेग को धरती पर संभालने के लिए शिव ने उन्हें अपनी जटाओं में धारण किया।', 'claim_type': 'TRADITIONAL_BELIEF'},
            {'point_number': 4, 'heading': 'त्रिशूल का प्रतीकात्मक अर्थ', 'explanation': 'दार्शनिक व्याख्याओं में त्रिशूल के तीन शूल सत्व, रज और तम गुणों के संतुलन का प्रतीक माने जाते हैं।', 'claim_type': 'SYMBOLIC_INTERPRETATION'},
            {'point_number': 5, 'heading': 'डमरू का आध्यात्मिक महत्व', 'explanation': 'भक्ति परंपरा में डमरू की ध्वनि को नाद और सृष्टि में समय व लय के स्पंदन के प्रतीक के रूप में देखा जाता है।', 'claim_type': 'ORAL_TRADITION'},
        ]
        valid_scenes = [
            {'scene_number': 1, 'visual_cue': 'शिव के त्रिनेत्र का प्रतीकात्मक चित्रण', 'narration': 'क्या आप भगवान शिव से जुड़ी 5 पौराणिक मान्यताओं का अर्थ जानते हैं? शिव का तीसरा नेत्र ज्ञान और विवेक का प्रतीक माना जाता है।', 'estimated_duration_sec': 12},
            {'scene_number': 2, 'visual_cue': 'नीलकंठ और गंगा अवतरण दृश्य', 'narration': 'समुद्र मंथन का विष कंठ में धारण करने से वे नीलकंठ कहलाए, और जटाओं में गंगा को धारण करना संयम की मान्यता को दर्शाता है।', 'estimated_duration_sec': 18},
            {'scene_number': 3, 'visual_cue': 'त्रिशूल और डमरू प्रतीक', 'narration': 'त्रिशूल सत्व, रज और तम गुणों के संतुलन का प्रतीक है, जबकि डमरू नाद और लय का आध्यात्मिक संकेत है। अधिक जानकारी के लिए चैनल को सब्सक्राइब करें।', 'estimated_duration_sec': 18},
        ]
        valid_script = "\n\n".join([
            "क्या आप भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ जानते हैं?",
            "1. तीसरा नेत्र — मान्यता के अनुसार शिव का तीसरा नेत्र उच्च ज्ञान और विवेक का प्रतीक माना जाता है।",
            "2. नीलकंठ — समुद्र मंथन कथा के अनुसार हलाहल विष कंठ में धारण करने से शिव नीलकंठ कहलाए।",
            "3. जटाओं में गंगा — धार्मिक मान्यता है कि धरती की रक्षा के लिए शिव ने गंगा को अपनी जटाओं में स्थान दिया।",
            "4. त्रिशूल — दार्शनिक व्याख्या में त्रिशूल के तीन शूल सत्व, रज और तम के संतुलन के प्रतीक हैं।",
            "5. डमरू — भक्ति परंपरा में डमरू की ध्वनि को नाद और सृष्टि के स्पंदन का प्रतीक माना जाता है।",
            "अगर यह जानकारी उपयोगी लगी, तो वीडियो को लाइक करें और चैनल को सब्सक्राइब करें।"
        ])
        res = ScriptQualityGate.evaluate(
            topic_title=topic, script_text=valid_script, language='hi', title=topic,
            format_type='SHORTS', content_points=valid_points, scenes=valid_scenes, require_scenes=True
        )
        assert res['passed'] is True
        assert res['score_100'] >= 80
        assert len(res['defect_flags']) == 0

    def test_review_agent_blocks_approval_on_defective_content(self):
        """
        DEF-QG-004: Ensure review_agent_node enforces REVISION_NEEDED and passed=False
        when deterministic quality gate flags defects.
        """
        state = make_test_state()
        state['topic_title'] = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"
        state['target_language'] = "hi"
        state['script'] = {
            'title': "शिव के विश्वासों की एक चैरिटी",
            'format': "LONG_FORM",
            'full_script_text': "ग्राहक नियमित कथाओं में शिव के विश्वासों की एक चैरिटी की व्याख्या कैसे डाला जा सकता है?"
        }

        result = review_agent_node(state)
        assert result['status'] == 'REVISION_NEEDED'
        assert result['review_result']['passed'] is False
        assert result['review_result']['human_approval_required'] is True
        assert 'Quality gate rejected draft' in result['review_result']['notes']

    def test_quality_gate_rejects_repeated_points_and_fabricated_citations(self):
        """Verify repeated points, fabricated scripture citations, and unproven factual claims are rejected."""
        from apps.ai_engine.services.quality_gate import ScriptQualityGate

        topic = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"
        fabricated = (
            "क्या आप जानते हैं भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ? "
            "शिव पुराण अध्याय 99 श्लोक 45 में लिखा है कि वैज्ञानिक प्रमाण मिल गया है कि यह ऐतिहासिक तथ्य 100% सिद्ध है। "
            "अधिक जानकारी के लिए सब्सक्राइब करें।"
        )
        res_fab = ScriptQualityGate.evaluate(topic_title=topic, script_text=fabricated, language='hi', format_type='SHORTS', require_scenes=False)
        assert res_fab['passed'] is False
        assert 'FABRICATED_CITATION' in res_fab['defect_flags']
        assert 'UNSUPPORTED_FACT_AS_PROOF' in res_fab['defect_flags']

        dup_points = [
            {'point_number': 1, 'heading': 'तीसरा नेत्र', 'explanation': 'भगवान शिव का तीसरा नेत्र ज्ञान और अंतर्दृष्टि का प्रतीक माना जाता है।', 'claim_type': 'SYMBOLIC_INTERPRETATION'},
            {'point_number': 2, 'heading': 'तीसरा नेत्र महत्व', 'explanation': 'भगवान शिव का तीसरा नेत्र ज्ञान और अंतर्दृष्टि का प्रतीक माना जाता है।', 'claim_type': 'SYMBOLIC_INTERPRETATION'},
        ]
        dup_script = "क्या आप जानते हैं? भगवान शिव का तीसरा नेत्र ज्ञान और अंतर्दृष्टि का प्रतीक माना जाता है।\nभगवान शिव का तीसरा नेत्र ज्ञान और अंतर्दृष्टि का प्रतीक माना जाता है। सब्सक्राइब करें।"
        res_dup = ScriptQualityGate.evaluate(topic_title=topic, script_text=dup_script, language='hi', format_type='SHORTS', content_points=dup_points, require_scenes=False)
        assert res_dup['passed'] is False
        assert 'REPEATED_POINTS' in res_dup['defect_flags']

    def test_five_shiva_points_generated_and_voice_clean(self):
        """Verify the 5-point Shiva Hindi pipeline fallback generates all 5 distinct concepts cleanly with no production cues in narration."""
        from apps.ai_engine.workflows.graph import run_full_pipeline

        topic = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"
        with patch('apps.ai_engine.providers.ollama_provider.OllamaProvider.generate_structured', side_effect=httpx.ReadTimeout("timeout")):
            result = run_full_pipeline(topic_title=topic, organization_id="00000000-0000-0000-0000-000000000001", language="hi")

        script = result['script']
        assert script is not None
        assert script['provenance'] == 'FALLBACK_GROUNDED'
        assert len(script['content_points']) == 5
        joined = " ".join(p['heading'] + " " + p['explanation'] for p in script['content_points'])
        for term in ['नेत्र', 'नीलकंठ', 'गंगा', 'त्रिशूल', 'डमरू']:
            assert term in joined
        assert script['word_count'] > 50
        assert script['estimated_duration_sec'] > 20
        assert len(script['scenes']) >= 5
        for sc in script['scenes']:
            assert sc['visual_cue']
            assert sc['narration']
            assert '[' not in sc['narration']
        assert result['review_result']['passed'] is True
        assert result['review_result']['score_100'] >= 75

    def test_arbitrary_english_and_non_mythology_topic_support(self):
        """Ensure pipeline works for unrelated topics (not hardcoded to Shiva) and English output stays English."""
        from apps.ai_engine.workflows.graph import run_full_pipeline

        en_topic = "How Photosynthesis Works in Plants"
        with patch('apps.ai_engine.providers.ollama_provider.OllamaProvider.generate_structured', side_effect=httpx.ConnectError("offline")):
            result = run_full_pipeline(topic_title=en_topic, organization_id="00000000-0000-0000-0000-000000000001", language="en")

        assert result['script'] is not None
        assert result['script']['language'] == 'en'
        assert 'शिव' not in result['script']['full_script_text']
        assert 'Photosynthesis' in result['script']['title'] or 'photosynthesis' in result['script']['full_script_text'].lower()

    @pytest.mark.django_db
    def test_failed_script_blocked_from_render_approval_and_upload(self):
        """Verify QUALITY_FAILED drafts cannot be rendered, approved, or uploaded to YouTube."""
        from django.contrib.auth import get_user_model
        from django.core.exceptions import ValidationError
        from apps.accounts.models import Organization, Membership
        from apps.channels.models import YouTubeChannel, VideoDraft
        from apps.media_engine.video.ffmpeg_assembler import assemble_draft_video
        from apps.publishing.services.approval_gateway import HumanApprovalGateway

        User = get_user_model()
        user = User.objects.create_user(username='qa_blocker', password='pw')
        org = Organization.objects.create(name='QA Gate Org', slug='qa-gate-org')
        Membership.objects.create(user=user, organization=org, role='OWNER', can_approve_videos=True)
        chan = YouTubeChannel.objects.create(organization=org, channel_id='UC_QA_01', title='QA Channel')

        bad_draft = VideoDraft.objects.create(
            organization=org,
            channel=chan,
            title='Defective Draft',
            script='चैरिटी ग्राहक नियमित',
            status='QUALITY_FAILED',
            quality_score=20.0,
            detected_issues=['CORRUPTED_PHRASE']
        )

        # 1. Video generation blocked
        with pytest.raises(ValueError, match="Video rendering blocked"):
            assemble_draft_video(str(bad_draft.id), force_offline_audio=True)

        # 2. Human approval blocked
        gateway = HumanApprovalGateway()
        with pytest.raises(ValidationError, match="Approval blocked"):
            gateway.grant_approval(bad_draft, user)

        # 3. Upload safety blocked
        is_safe, reason = gateway.verify_upload_safety(bad_draft, target_visibility='PUBLIC')
        assert is_safe is False
        assert 'QUALITY_FAILED' in reason

    def test_configurable_speech_rate_and_shorts_synthesis(self):
        """Verify configurable HINDI_SPEECH_RATE_WPS and concise 30-60s SHORTS keeping all 5 Shiva points."""
        from django.test import override_settings
        from apps.ai_engine.services.quality_gate import estimate_spoken_duration
        from apps.ai_engine.workflows.graph import run_full_pipeline

        sample_hi = " ".join(["शब्द"] * 110)
        with override_settings(HINDI_SPEECH_RATE_WPS=2.2):
            s_fast = estimate_spoken_duration(sample_hi, language='hi')
            assert s_fast['estimated_duration_sec'] == 50
            assert s_fast['speech_rate_wps'] == 2.2
        with override_settings(HINDI_SPEECH_RATE_WPS=2.0):
            s_slow = estimate_spoken_duration(sample_hi, language='hi')
            assert s_slow['estimated_duration_sec'] == 55
            assert s_slow['speech_rate_wps'] == 2.0

        topic = "भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ"
        with patch('apps.ai_engine.providers.ollama_provider.OllamaProvider.generate_structured', side_effect=httpx.ReadTimeout("timeout")):
            result = run_full_pipeline(
                topic_title=topic,
                organization_id="00000000-0000-0000-0000-000000000001",
                language="hi",
                target_format="SHORTS",
            )

        script = result['script']
        assert script['format'] == 'SHORTS'
        assert 30 <= script['estimated_duration_sec'] <= 60
        assert len(script['content_points']) == 5
        neel = [p for p in script['content_points'] if 'नीलकंठ' in p['heading']]
        assert neel and neel[0]['claim_type'] == 'TRADITIONAL_BELIEF'
        assert result['review_result']['passed'] is True
        assert result['review_result']['score_100'] >= 75

    def test_truthful_mixed_provider_and_grounded_provenance(self):
        """Verify MIXED_PROVIDER & per-agent fallback tracking when Script Agent times out while other agents use Ollama."""
        from apps.ai_engine.workflows.provenance import compute_pipeline_provenance, build_generation_metadata

        agent_providers = {
            'research_agent': 'LIVE_OLLAMA',
            'topic_discovery_agent': 'LIVE_OLLAMA',
            'strategy_agent': 'LIVE_OLLAMA',
            'script_agent': 'FALLBACK_GROUNDED',
            'review_agent': 'LIVE_OLLAMA',
        }
        fallback_reasons = {'script_agent': 'ReadTimeout: Ollama request timed out after 120s'}

        assert compute_pipeline_provenance(agent_providers, fallback_reasons, 'FALLBACK_GROUNDED') == 'MIXED_PROVIDER'
        assert compute_pipeline_provenance(
            {k: 'LIVE_OLLAMA' for k in agent_providers}, {}, 'LIVE_OLLAMA'
        ) == 'LIVE_OLLAMA'

        meta = build_generation_metadata(
            agent_providers=agent_providers,
            fallback_reasons=fallback_reasons,
            script_data={'provenance': 'FALLBACK_GROUNDED', 'word_count': 112, 'estimated_duration_sec': 51},
            raw_sources=[{'title': 'शिव', 'url': 'https://hi.wikipedia.org/wiki/%E0%A4%B6%E0%A4%BF%E0%A4%B5'}],
            knowledge_ctx={'is_verified_research': True, 'reference_points': [{'heading': 'x'}]},
            target_format='SHORTS',
        )
        assert meta['pipeline_provenance'] == 'MIXED_PROVIDER'
        assert meta['script_provider'] == 'FALLBACK_GROUNDED'
        assert meta['fallback_used'] is True
        assert 'ReadTimeout' in meta['fallback_reason']
        assert meta['agent_providers']['research_agent'] == 'LIVE_OLLAMA'
        assert meta['agent_providers']['script_agent'] == 'FALLBACK_GROUNDED'
        assert len(meta['retrieved_source_urls']) == 1


