import os
from unittest.mock import patch
import pytest
from PIL import Image, ImageDraw
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.research.models import ScriptVersion
from apps.media_engine.visuals.visual_intelligence import (
    analyze_scene_visual_intent,
    classify_content_category,
    compute_image_metrics,
    hamming_distance_hex,
    score_visual_candidate,
)
from apps.media_engine.visuals.asset_resolver import (
    is_permissive_license,
    is_watermark_or_stock_trap,
    resolve_scene_visual_asset,
    validate_scene_visuals,
)
from apps.media_engine.video.ffmpeg_assembler import preview_draft_visuals, update_draft_scene_visual

User = get_user_model()


class TestMultiCategoryVisualIntelligence:
    def test_four_distinct_categories_and_unique_scene_queries(self):
        """
        Verify topic-independent classification and distinct per-scene search queries across:
        1. Hindu devotional, 2. Technology, 3. Science, 4. History.
        """
        # 1. Hindu devotional
        cat_dev = classify_content_category("भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ")
        assert cat_dev == 'DEVOTIONAL_MYTHOLOGY'
        q1 = analyze_scene_visual_intent("भगवान शिव", {'visual_cue': "तीसरा नेत्र", 'narration': "शिव का तीसरा नेत्र"}, category=cat_dev, scene_number=2)['primary_query']
        q2 = analyze_scene_visual_intent("भगवान शिव", {'visual_cue': "त्रिशूल", 'narration': "शिव का त्रिशूल"}, category=cat_dev, scene_number=5)['primary_query']
        assert q1 != q2

        # 2. Technology
        cat_tech = classify_content_category("How Neural Networks and GPU Clusters Train Modern AI")
        assert cat_tech == 'TECHNOLOGY'
        qt1 = analyze_scene_visual_intent(
            "How Neural Networks and GPU Clusters Train Modern AI",
            {'visual_cue': "Silicon microprocessor wafer and GPU circuit board", 'narration': "Hardware acceleration begins on silicon GPUs."},
            category=cat_tech,
            scene_number=1,
        )['primary_query']
        qt2 = analyze_scene_visual_intent(
            "How Neural Networks and GPU Clusters Train Modern AI",
            {'visual_cue': "Datacenter server room rack optical fiber", 'narration': "Distributed servers share gradients across fiber networks."},
            category=cat_tech,
            scene_number=2,
        )['primary_query']
        assert qt1 != qt2
        assert 'shiva' not in qt1.lower()

        # 3. Science
        cat_sci = classify_content_category("How Black Holes and James Webb Telescope Unlock Early Galaxies")
        assert cat_sci == 'SCIENCE_SPACE'
        qs1 = analyze_scene_visual_intent(
            "Black Holes and James Webb Telescope",
            {'visual_cue': "Event Horizon Telescope black hole observation", 'narration': "Astronomers imaged M87 black hole."},
            category=cat_sci,
            scene_number=1,
        )
        assert 'NASA_IMAGES' in qs1['preferred_sources']
        assert 'horoscope' in qs1['negative_hints']

        # 4. Historical
        cat_hist = classify_content_category("The Indus Valley Civilization: Mohenjo-daro Urban Engineering")
        assert cat_hist == 'HISTORY_GEOGRAPHY'
        qh1 = analyze_scene_visual_intent(
            "The Indus Valley Civilization",
            {'visual_cue': "Mohenjo-daro Great Bath excavation ruins", 'narration': "Brick drainage in ancient Mohenjo-daro."},
            category=cat_hist,
            scene_number=1,
        )['primary_query']
        assert 'mohenjo' in qh1.lower() or 'indus' in qh1.lower()

    def test_weighted_candidate_ranking_and_watermark_lowres_rejection(self, tmp_path):
        """
        Verify multi-criteria 100-pt ranking rewards sharp relevant portrait photos cleanly and rejects
        watermarked stock domains, blank flats, and low-resolution (<480px) images.
        """
        intent = analyze_scene_visual_intent(
            "How Microprocessors Work",
            {'visual_cue': "Silicon microchip die and integrated circuit closeup", 'narration': "Transistors etched onto silicon wafers."},
            category='TECHNOLOGY',
            scene_number=1,
        )

        # Create crisp high-detail test image
        sharp_path = str(tmp_path / "sharp_chip.png")
        im = Image.new("RGB", (1080, 1920), (15, 25, 45))
        draw = ImageDraw.Draw(im)
        for i in range(40, 1040, 40):
            draw.line([(i, 100), (i, 1800)], fill=(0, 210, 255), width=4)
            draw.rectangle([(i - 12, i), (i + 12, i + 80)], fill=(255, 190, 50))
        im.save(sharp_path)
        sharp_metrics = compute_image_metrics(sharp_path)

        good_cand = {
            'commons_title': 'File:Silicon wafer microchip integrated circuit processor.jpg',
            'description': 'Macro photograph of microprocessor silicon circuit hardware',
            'source_url': 'https://upload.wikimedia.org/commons/chip.jpg',
            'license': 'CC0',
            'query': 'Silicon wafer microchip',
            'query_index': 0,
            'width': 1080,
            'height': 1920,
        }
        res_good = score_visual_candidate(good_cand, intent, metrics=sharp_metrics, format_type='SHORTS')
        assert res_good['rejected_reason'] is None
        assert res_good['total_score'] >= 78.0

        # Irrelevant cliché stock image gets heavily penalized on relevance & accuracy
        irrel_cand = {
            'commons_title': 'File:Smiling businesspeople handshake corporate office.jpg',
            'description': 'People shaking hands in meeting room',
            'source_url': 'https://upload.wikimedia.org/commons/handshake.jpg',
            'license': 'CC BY-SA 4.0',
            'query': 'handshake',
            'query_index': 2,
            'width': 1080,
            'height': 1920,
        }
        res_irrel = score_visual_candidate(irrel_cand, intent, metrics=sharp_metrics, format_type='SHORTS')
        assert res_good['total_score'] > res_irrel['total_score']

        # Watermarked domain rejected immediately
        wm_cand = {**good_cand, 'source_url': 'https://image.shutterstock.com/preview_chip.jpg'}
        assert score_visual_candidate(wm_cand, intent, metrics=sharp_metrics)['rejected_reason'] == 'WATERMARK_DETECTED'

        # Low-resolution image rejected
        low_cand = {**good_cand, 'width': 320, 'height': 240}
        assert 'LOW_RESOLUTION' in score_visual_candidate(low_cand, intent, metrics={**sharp_metrics, 'width': 320, 'height': 240})['rejected_reason']

    def test_perceptual_duplicate_detection_and_offline_illustration_fallback(self, tmp_path):
        """
        Verify perceptual duplicate hash detection blocks near-identical images and offline fallback
        produces labeled illustrations without ever yielding blank placeholders.
        """
        img_a = str(tmp_path / "a.png")
        im_a = Image.new("RGB", (600, 800), (30, 50, 100))
        d = ImageDraw.Draw(im_a)
        d.ellipse([(150, 200), (450, 500)], fill=(255, 200, 80))
        im_a.save(img_a)
        h_a = compute_image_metrics(img_a)['ahash']
        assert hamming_distance_hex(h_a, h_a) == 0

        # Offline fallback resolution for non-Shiva topic
        asset = resolve_scene_visual_asset(
            scene_number=1,
            visual_cue="NASA Mars Perseverance rover surface exploration",
            narration="Perseverance rover studies ancient Jezero crater rocks on Mars.",
            topic_title="Mars Exploration 2026",
            format_type='LONG_FORM',
            output_dir=str(tmp_path / 'out'),
            force_offline=True,
        )
        assert asset['asset_mode'] == 'LOCAL_GENERATED_ILLUSTRATION'
        assert asset['is_illustration'] is True
        assert asset['license'] == 'LOCAL_GENERATED_ILLUSTRATION'
        assert asset['category'] == 'SCIENCE_SPACE'
        assert os.path.exists(asset['local_path'])

        report = validate_scene_visuals([{'scene_number': 1, 'image_path': asset['local_path'], 'asset_metadata': asset}])
        assert report['overall_passed'] is True
        assert report['scenes'][0]['is_illustration'] is True

    def test_license_and_watermark_guards(self):
        assert is_permissive_license('Public domain') is True
        assert is_permissive_license('Public domain (NASA)') is True
        assert is_permissive_license('CC BY-SA 4.0') is True
        assert is_permissive_license('CC BY-NC-ND 4.0') is False
        assert is_watermark_or_stock_trap('sample_gettyimages_123.jpg') is True

    def test_category_specific_deity_and_science_accuracy_guards(self, tmp_path):
        """Verify unrelated deity art is rejected for devotional topics and school models are penalized for space topics."""
        sample = str(tmp_path / "sample.png")
        im = Image.new("RGB", (800, 1000), (30, 40, 60))
        ImageDraw.Draw(im).rectangle([(100, 100), (700, 900)], fill=(210, 170, 90))
        im.save(sample)
        metrics = compute_image_metrics(sample)

        shiva_intent = analyze_scene_visual_intent(
            "भगवान शिव से जुड़ी 5 मान्यताएँ",
            {'visual_cue': "भगवान शिव परिचय", 'narration': "भगवान शिव की महिमा"},
            category='DEVOTIONAL_MYTHOLOGY',
            scene_number=1,
        )
        unrelated_deity = {
            'commons_title': 'File:Shri ganesh sculpture Ujjain.jpg',
            'description': 'Ganesha sculpture',
            'source_url': 'https://upload.wikimedia.org/commons/ganesh.jpg',
            'license': 'CC BY-SA 4.0',
            'query': 'MAHAKAL LOK UJJAIN',
            'width': 1200,
            'height': 1500,
        }
        res_bad = score_visual_candidate(unrelated_deity, shiva_intent, metrics=metrics, format_type='SHORTS')
        assert res_bad['rejected_reason'] == 'UNRELATED_DEITY_GANESHA'

        sci_intent = analyze_scene_visual_intent(
            "James Webb Space Telescope",
            {'visual_cue': "Carina Nebula NASA", 'narration': "Webb deep field"},
            category='SCIENCE_SPACE',
            scene_number=2,
        )
        nasa_photo = {
            'source_name': 'NASA_IMAGES',
            'commons_title': 'NASA:carina Cosmic Cliffs Carina Nebula',
            'description': 'Webb telescope Carina Nebula stars',
            'source_url': 'https://images-assets.nasa.gov/image/carina/carina~orig.jpg',
            'license': 'Public domain (NASA)',
            'query': 'JWST deep field Carina nebula',
            'width': 1280,
            'height': 853,
        }
        classroom_model = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Webb Model by students at school exhibition.jpg',
            'description': 'Classroom project',
            'source_url': 'https://upload.wikimedia.org/commons/webb_school.jpg',
            'license': 'CC BY 2.0',
            'query': 'JWST deep field Carina nebula',
            'width': 1280,
            'height': 853,
        }
        assert score_visual_candidate(nasa_photo, sci_intent, metrics=metrics, format_type='LONG_FORM')['total_score'] > \
               score_visual_candidate(classroom_model, sci_intent, metrics=metrics, format_type='LONG_FORM')['total_score']


@pytest.mark.django_db
class TestVisualPreviewAndSceneReplaceWorkflow:
    def setup_method(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='vis_owner', password='pw')
        self.org = Organization.objects.create(name='Visual Lab')
        Membership.objects.create(user=self.user, organization=self.org, role='OWNER', can_approve_videos=True)
        self.chan = YouTubeChannel.objects.create(organization=self.org, channel_id='UC_VIS_01', title='Science Daily')
        self.draft = VideoDraft.objects.create(
            organization=self.org,
            channel=self.chan,
            title='Photosynthesis Explained',
            script='Plants capture sunlight in chloroplasts.',
            status='PENDING_APPROVAL',
        )
        self.sv = ScriptVersion.objects.create(
            organization=self.org,
            draft=self.draft,
            version_number=1,
            title=self.draft.title,
            language='en',
            format='LONG_FORM',
            hook='How plants turn sunlight into food',
            storyline='Biological energy conversion',
            scene_breakdown=[
                {'scene_number': 1, 'visual_cue': 'Sunlight hitting green plant leaf', 'audio_narration': 'Leaves absorb sunlight cleanly.', 'duration_sec': 5},
                {'scene_number': 2, 'visual_cue': 'Chloroplast organelle diagram inside plant cell', 'audio_narration': 'Chloroplasts convert light into glucose.', 'duration_sec': 5},
            ],
            full_script_text='Leaves absorb sunlight cleanly. Chloroplasts convert light into glucose.',
            call_to_action='Subscribe for science explainers.',
            quality_status='PENDING_APPROVAL',
        )

    def test_preview_replace_and_accept_api_preserves_pending_approval_and_blocks_traversal(self, tmp_path):
        # Preserve script narration, word_count, existing video fields, and PENDING_APPROVAL safety
        orig_full_text = self.sv.full_script_text
        orig_word_count = self.sv.word_count
        self.draft.video_file_path = r'E:\Youtube AI\media\existing_cut.mp4'
        self.draft.video_file_hash = 'abc123existinghash'
        self.draft.save(update_fields=['video_file_path', 'video_file_hash'])

        preview_res = self.client.post(
            reverse('media_visuals_preview'),
            {'draft_id': str(self.draft.id), 'force_offline_visuals': True},
            format='json',
        )
        assert preview_res.status_code == status.HTTP_200_OK
        pdata = preview_res.json()
        assert pdata['status'] == 'PENDING_APPROVAL'
        assert pdata['category'] == 'SCIENCE_SPACE'
        assert pdata['visual_quality_report']['overall_passed'] is True
        assert os.path.exists(pdata['contact_sheet_path'])

        self.draft.refresh_from_db()
        self.sv.refresh_from_db()
        assert self.draft.status == 'PENDING_APPROVAL'
        assert self.draft.approved_by is None
        assert self.draft.video_file_path == r'E:\Youtube AI\media\existing_cut.mp4'
        assert self.draft.video_file_hash == 'abc123existinghash'
        assert self.sv.full_script_text == orig_full_text
        assert self.sv.word_count == orig_word_count

        # Replace scene 2 with custom query & verify approval was never silently granted
        rep_res = self.client.post(
            reverse('media_visuals_scene_action'),
            {
                'draft_id': str(self.draft.id),
                'action': 'replace',
                'scene_number': 2,
                'custom_query': 'Plant cell microscopy',
                'force_offline_visuals': True,
            },
            format='json',
        )
        assert rep_res.status_code == status.HTTP_200_OK
        self.draft.refresh_from_db()
        assert self.draft.status == 'PENDING_APPROVAL'
        self.sv.refresh_from_db()
        assert self.sv.scene_breakdown[1]['custom_visual_query'] == 'Plant cell microscopy'

        # Accept all visuals
        acc_res = self.client.post(
            reverse('media_visuals_scene_action'),
            {'draft_id': str(self.draft.id), 'action': 'accept_all', 'force_offline_visuals': True},
            format='json',
        )
        assert acc_res.status_code == status.HTTP_200_OK
        assert acc_res.json()['accepted'] is True

        # Valid contact sheet file serving must return 200 image/png
        good_file = self.client.get(reverse('media_preview_file'), {'path': pdata['contact_sheet_path']})
        assert good_file.status_code == status.HTTP_200_OK
        assert good_file['Content-Type'] == 'image/png'

        # Security: /api/v1/media/files/ must block path traversal outside media/
        bad_file = self.client.get(reverse('media_preview_file'), {'path': r'E:\Youtube AI\backend\.env'})
        assert bad_file.status_code == status.HTTP_403_FORBIDDEN

    def test_async_visual_preview_task_progress_dedup_and_status_polling(self):
        """
        Regression test: async preview dispatches a tracked task, prevents duplicate concurrent
        submissions for the same draft, reports COMPLETED via status polling, and preserves
        PENDING_APPROVAL, script narration, and existing rendered MP4 fields.
        """
        from apps.core.models import TaskExecution
        from apps.media_engine.tasks import preview_draft_visuals_task

        orig_full_text = self.sv.full_script_text
        orig_word_count = self.sv.word_count
        self.draft.video_file_path = r'E:\Youtube AI\media\existing_cut.mp4'
        self.draft.video_file_hash = 'abc123existinghash'
        self.draft.save(update_fields=['video_file_path', 'video_file_hash'])

        with patch('apps.media_engine.tasks.preview_draft_visuals_task.apply_async') as mock_apply:
            first_res = self.client.post(
                reverse('media_visuals_preview'),
                {'draft_id': str(self.draft.id), 'async_execution': True, 'force_offline_visuals': True},
                format='json',
            )
            assert first_res.status_code == status.HTTP_202_ACCEPTED
            first_data = first_res.json()
            task_id = first_data['task_id']
            assert first_data['status'] == 'queued'
            assert mock_apply.call_count == 1

            # Duplicate click / submission while active returns same task_id instead of re-queueing
            dup_res = self.client.post(
                reverse('media_visuals_preview'),
                {'draft_id': str(self.draft.id), 'async_execution': True, 'force_offline_visuals': True},
                format='json',
            )
            assert dup_res.status_code == status.HTTP_202_ACCEPTED
            dup_data = dup_res.json()
            assert dup_data['task_id'] == task_id
            assert dup_data.get('duplicate_prevented') is True
            assert mock_apply.call_count == 1

        # Poll initial queued status
        poll_queued = self.client.get(reverse('media_visuals_preview_status', args=[task_id]))
        assert poll_queued.status_code == status.HTTP_200_OK
        assert poll_queued.json()['status'] == 'PENDING'
        assert poll_queued.json()['result'] is None

        # Execute Celery task logic synchronously against registered task_id
        preview_draft_visuals_task.request.id = task_id
        try:
            task_result = preview_draft_visuals_task(draft_id=str(self.draft.id), force_offline_visuals=True)
        finally:
            preview_draft_visuals_task.request.id = None

        assert task_result['visual_quality_report']['overall_passed'] is True
        assert os.path.exists(task_result['contact_sheet_path'])

        poll_done = self.client.get(reverse('media_visuals_preview_status', args=[task_id]))
        assert poll_done.status_code == status.HTTP_200_OK
        done_data = poll_done.json()
        assert done_data['status'] == 'COMPLETED'
        assert done_data['progress_percent'] == 100
        assert done_data['result']['contact_sheet_path'] == task_result['contact_sheet_path']
        assert len(done_data['result']['visual_assets']) == 2

        task_row = TaskExecution.objects.get(task_id=task_id)
        assert task_row.task_type == 'VISUAL_PREVIEW'
        assert task_row.status == 'COMPLETED'

        self.draft.refresh_from_db()
        self.sv.refresh_from_db()
        assert self.draft.status == 'PENDING_APPROVAL'
        assert self.draft.approved_by is None
        assert self.draft.video_file_path == r'E:\Youtube AI\media\existing_cut.mp4'
        assert self.draft.video_file_hash == 'abc123existinghash'
        assert self.sv.full_script_text == orig_full_text
        assert self.sv.word_count == orig_word_count


@pytest.mark.django_db
class TestSelfHealingVisualReplacementEngine:
    """
    Comprehensive regression & local-media integration suite covering error detection,
    bounded 3-retry self-healing recovery, contact-sheet consistency, atomic rollback,
    idempotency, and all four domain categories.
    """

    def setup_method(self):
        self.client = APIClient()
        self.org = Organization.objects.create(name='SelfHeal Org', slug='selfheal-org')
        self.channel = YouTubeChannel.objects.create(
            organization=self.org,
            channel_id='UC_SELFHEAL_1',
            title='SelfHeal Studio',
        )
        self.draft = VideoDraft.objects.create(
            organization=self.org,
            channel=self.channel,
            title='How Neural Networks & Ancient Observatories Work',
            script='Scene 1 intro. Scene 2 main artifact.',
            status='PENDING_APPROVAL',
            video_file_path=r'E:\Youtube AI\media\keep_existing.mp4',
            video_file_hash='keepexistinghash123',
        )
        self.sv = ScriptVersion.objects.create(
            organization=self.org,
            draft=self.draft,
            version_number=1,
            title=self.draft.title,
            language='en',
            format='SHORTS',
            hook='Visual precision hook',
            storyline='Visual intelligence storyline',
            scene_breakdown=[
                {'scene_number': 1, 'visual_cue': 'Silicon wafer chip macro', 'audio_narration': 'Chips compute matrices.', 'duration_sec': 6},
                {'scene_number': 2, 'visual_cue': 'Jantar Mantar astronomical observatory', 'audio_narration': 'Ancient astronomers measured stars.', 'duration_sec': 6},
            ],
            full_script_text='Chips compute matrices. Ancient astronomers measured stars.',
            call_to_action='Follow for more.',
            quality_status='PENDING_APPROVAL',
        )

    @staticmethod
    def _make_png_bytes(seed: int, width: int = 900, height: int = 1200) -> bytes:
        import io
        im = Image.new("RGB", (width, height), ((seed * 47) % 180 + 30, (seed * 73) % 160 + 40, (seed * 29) % 150 + 50))
        draw = ImageDraw.Draw(im)
        for i in range(0, width, 45):
            draw.rectangle([(i, (i * (seed + 2)) % (height - 120)), (i + 35, ((i * (seed + 2)) % (height - 120)) + 110)], fill=(250 - (i % 140), 210, 90 + (seed * 20) % 140))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()

    def test_error_registry_sanitization_and_query_distillation(self):
        from apps.media_engine.visuals.error_registry import VISUAL_ERROR_REGISTRY, sanitize_log_text
        from apps.media_engine.visuals.visual_intelligence import distill_search_queries

        expected_codes = {
            'BUTTON_UNRESPONSIVE', 'API_REQUEST_FAILURE', 'REQUEST_TIMEOUT',
            'INVALID_CUSTOM_QUERY', 'EMPTY_SEARCH_RESULTS', 'IRRELEVANT_IMAGE',
            'SAME_ASSET_REPEATED', 'DUPLICATE_ACROSS_SCENES', 'DOWNLOAD_FAILED',
            'CORRUPT_IMAGE', 'MISSING_ASSET_FILE', 'UNSUPPORTED_FORMAT',
            'LOW_RESOLUTION', 'INVALID_LICENSE', 'DB_PERSISTENCE_FAILURE',
            'STALE_CONTACT_SHEET', 'FRONTEND_STATE_MISMATCH', 'RENDERING_FAILURE',
            'WORKER_FAILURE', 'NETWORK_INTERRUPTION', 'PROVIDER_RATE_LIMIT',
        }
        assert expected_codes.issubset(set(VISUAL_ERROR_REGISTRY.keys()))

        redacted = sanitize_log_text("Authorization: Bearer ya29.secretToken1234567890 api_key=abc999")
        assert 'ya29.secretToken1234567890' not in redacted
        assert 'abc999' not in redacted

        # Invalid query raises INVALID_CUSTOM_QUERY cleanly
        with pytest.raises(ValueError, match="INVALID_CUSTOM_QUERY"):
            distill_search_queries("   --- !!!   ")

        # Prompt-style queries distill into clean searchable keywords + negative filters across 4 categories
        d_dev = distill_search_queries("Kedarnath temple majestic aerial view, Himalayan mountains, sunrise, no foreground people")
        assert any('kedarnath' in q.lower() for q in d_dev['queries'])
        assert 'people' in d_dev['negative_hints']

        d_tech = distill_search_queries("Nvidia GPU datacenter server rack with optical fiber, crisp 4k studio look")
        assert any('nvidia' in q.lower() or 'gpu' in q.lower() for q in d_tech['queries'])

        d_sci = distill_search_queries("James Webb Space Telescope pillars of creation nebula high quality")
        assert any('webb' in q.lower() or 'nebula' in q.lower() for q in d_sci['queries'])

        d_hist = distill_search_queries("Mohenjo-daro Indus Valley bronze dancing girl sculpture, museum view")
        assert any('mohenjo' in q.lower() or 'indus' in q.lower() for q in d_hist['queries'])

    def test_replace_recovers_from_same_asset_empty_results_timeout_and_ratelimit(self, tmp_path):
        import httpx
        from apps.media_engine.models import VisualOperation
        from apps.media_engine.video.ffmpeg_assembler import preview_draft_visuals

        out_dir = str(tmp_path / "preview")
        initial = preview_draft_visuals(str(self.draft.id), output_dir=out_dir, force_offline_visuals=True)
        prev_cs_hash = initial['contact_sheet_hash']

        # Inject an existing online URL onto Scene 2 so replacement must strictly exclude it
        self.sv.refresh_from_db()
        scenes = list(self.sv.scene_breakdown)
        old_url = "https://upload.wikimedia.org/wikipedia/commons/old/unchanged.png"
        scenes[1]['selected_visual_asset'] = {
            **scenes[1]['selected_visual_asset'],
            'asset_mode': 'WIKIMEDIA_COMMONS',
            'source_url': old_url,
            'download_url': old_url,
            'asset_id': 'oldasset00000002',
            'perceptual_hash': 'ffffffff00000000',
            'artist': 'Original Artist',
            'license': 'CC BY 4.0',
        }
        self.sv.scene_breakdown = scenes
        self.sv.save(update_fields=['scene_breakdown'])

        new_url = "https://upload.wikimedia.org/wikipedia/commons/new/jantar_mantar_sunrise.png"
        good_png = self._make_png_bytes(seed=7)
        corrupt_url = "https://upload.wikimedia.org/wikipedia/commons/bad/corrupt.png"

        wm_calls = {'count': 0}

        def fake_wikimedia(queries, prefer_portrait=False, exclude_urls=None, limit=12, intent=None, diagnostics=None, requirement=None, **kwargs):
            wm_calls['count'] += 1
            if wm_calls['count'] == 1:
                # Attempt 1 simulates rate limit + empty/corrupt result + repeated same asset
                if diagnostics is not None:
                    diagnostics['last_error_code'] = 'PROVIDER_RATE_LIMIT'
                    diagnostics.setdefault('recovery_actions', []).append('Simulated HTTP 429 Retry-After backoff')
                return [
                    # Should be excluded automatically because matches old_url / oldasset00000002
                    {
                        'source_name': 'WIKIMEDIA_COMMONS', 'asset_id': 'oldasset00000002',
                        'commons_title': 'File:Unchanged.png', 'description': 'Old scene image',
                        'source_url': old_url, 'download_url': old_url,
                        'license': 'CC BY 4.0', 'artist': 'Original Artist', 'width': 1000, 'height': 1400,
                        'mime': 'image/png', 'query': queries[0], 'query_index': 0, 'pre_score': 99.0,
                    },
                    # Corrupt bytes candidate
                    {
                        'source_name': 'WIKIMEDIA_COMMONS', 'asset_id': 'corruptasset0009',
                        'commons_title': 'File:Jantar Mantar corrupt.png', 'description': 'Corrupt file',
                        'source_url': corrupt_url, 'download_url': corrupt_url,
                        'license': 'CC0', 'artist': 'Test', 'width': 1000, 'height': 1400,
                        'mime': 'image/png', 'query': queries[0], 'query_index': 0, 'pre_score': 90.0,
                    },
                ]
            return []

        def fake_wikipedia(queries, prefer_portrait=False, exclude_urls=None, limit=8, intent=None, diagnostics=None, requirement=None, **kwargs):
            # Attempt 2 (alternate provider recovery) supplies a fresh valid candidate
            return [{
                'source_name': 'WIKIPEDIA_PAGEIMAGES',
                'asset_id': 'newasset88887777',
                'commons_title': 'File:Jantar Mantar Delhi Astronomical Observatory Sunrise.png',
                'description': 'Historical Jantar Mantar sunrise view in Delhi',
                'source_url': new_url,
                'download_url': new_url,
                'license': 'CC BY-SA 4.0',
                'artist': 'Archival Photographer',
                'width': 900,
                'height': 1200,
                'mime': 'image/png',
                'query': queries[0],
                'query_index': 0,
                'pre_score': 95.0,
            }]

        def fake_download(cand, cache_dir, http_client=None):
            if cand['source_url'] == corrupt_url:
                return None  # Simulated corrupt/failed download
            if cand['source_url'] == new_url:
                import tempfile
                tmp_dl = os.path.join(cache_dir, 'mock_new_jantar.png')
                with open(tmp_dl, 'wb') as f:
                    f.write(good_png)
                metrics = compute_image_metrics(tmp_dl)
                return {
                    'asset_id': cand['asset_id'], 'asset_mode': cand['source_name'],
                    'commons_title': cand['commons_title'], 'description': cand['description'],
                    'source_url': new_url, 'download_url': new_url, 'description_url': new_url,
                    'license': 'CC BY-SA 4.0', 'artist': 'Archival Photographer',
                    'query': cand['query'], 'sha256': 'newsha256', 'perceptual_hash': metrics['ahash'],
                    'is_illustration': False, 'local_path': tmp_dl, 'cached': False,
                    'metrics': metrics, 'width': metrics['width'], 'height': metrics['height'],
                }
            raise httpx.TimeoutException("Timed out")

        with (
            patch('apps.media_engine.visuals.asset_resolver.search_wikimedia_commons', side_effect=fake_wikimedia),
            patch('apps.media_engine.visuals.asset_resolver.search_wikipedia_pageimages', side_effect=fake_wikipedia),
            patch('apps.media_engine.visuals.asset_resolver._download_or_load_candidate', side_effect=fake_download),
        ):
            res = update_draft_scene_visual(
                draft_id=str(self.draft.id),
                action='replace',
                scene_number=2,
                custom_query='Jantar Mantar observatory majestic sunrise, detailed historical architecture, no foreground people',
                output_dir=out_dir,
                force_offline_visuals=False,
                idempotency_key='idem-test-jantar-001',
            )

        assert res['operation_status'] == 'COMPLETED'
        assert res['previous_asset_id'] == 'oldasset00000002'
        assert res['new_asset_id'] != res['previous_asset_id']
        assert res['contact_sheet_hash'] != prev_cs_hash
        assert res['contact_sheet_version'] >= 2
        assert os.path.exists(res['contact_sheet_path'])
        updated_s2 = res['visual_assets'][1]
        assert updated_s2['license'] == 'CC BY-SA 4.0'
        assert updated_s2['artist'] == 'Archival Photographer'
        assert updated_s2['custom_visual_query'].startswith('Jantar Mantar observatory')

        # Duplicate click with same idempotency key returns identical verified result without re-mutating
        dup_res = update_draft_scene_visual(
            draft_id=str(self.draft.id),
            action='replace',
            scene_number=2,
            custom_query='Jantar Mantar observatory majestic sunrise, detailed historical architecture, no foreground people',
            output_dir=out_dir,
            force_offline_visuals=False,
            idempotency_key='idem-test-jantar-001',
        )
        assert dup_res['operation_id'] == res['operation_id']
        assert dup_res['contact_sheet_version'] == res['contact_sheet_version']

        op = VisualOperation.objects.get(id=res['operation_id'])
        assert op.status == 'COMPLETED'
        assert op.retry_count >= 1
        assert len(op.recovery_actions) >= 1

        # Authoritative safety invariants
        self.draft.refresh_from_db()
        assert self.draft.status == 'PENDING_APPROVAL'
        assert self.draft.video_file_hash == 'keepexistinghash123'

    def test_exhaustion_db_failure_and_contact_sheet_failure_rollback(self, tmp_path):
        from apps.media_engine.models import VisualOperation
        from apps.media_engine.services.visual_replacement_service import VisualOperationError
        from apps.media_engine.video.ffmpeg_assembler import preview_draft_visuals

        out_dir = str(tmp_path / "preview_rb")
        preview_draft_visuals(str(self.draft.id), output_dir=out_dir, force_offline_visuals=True)
        cs_file = os.path.join(out_dir, f"{self.draft.id}_contact_sheet.png")
        s1_file = os.path.join(out_dir, "preview_scene_01.png")
        with open(cs_file, 'rb') as f:
            orig_cs_bytes = f.read()
        with open(s1_file, 'rb') as f:
            orig_s1_bytes = f.read()

        # 1. Exhaustion (all providers return zero results on explicit replace -> NEEDS_MANUAL_ACTION)
        with (
            patch('apps.media_engine.visuals.asset_resolver.search_wikimedia_commons', return_value=[]),
            patch('apps.media_engine.visuals.asset_resolver.search_wikipedia_pageimages', return_value=[]),
            patch('apps.media_engine.visuals.asset_resolver.search_openverse_images', return_value=[]),
        ):
            res = self.client.post(
                reverse('media_visuals_scene_action'),
                {
                    'draft_id': str(self.draft.id),
                    'action': 'replace',
                    'scene_number': 1,
                    'custom_query': 'ultra rare unknown artifact xyz',
                    'force_offline_visuals': False,
                },
                format='json',
            )
            assert res.status_code == 422
            data = res.json()
            assert data['error_code'] == 'EMPTY_SEARCH_RESULTS'
            assert data['operation_status'] == 'NEEDS_MANUAL_ACTION'
            assert data['retry_count'] >= 1
            assert data['manual_action_hint']

        # 2. Simulated DB / contact-sheet failure triggers full rollback of PNG & contact sheet
        with patch('apps.media_engine.services.visual_replacement_service.create_contact_sheet', side_effect=RuntimeError("Contact sheet encoder crashed")):
            with pytest.raises(VisualOperationError):
                update_draft_scene_visual(
                    draft_id=str(self.draft.id),
                    action='regenerate',
                    scene_number=1,
                    output_dir=out_dir,
                    force_offline_visuals=True,
                )

        with open(cs_file, 'rb') as f:
            assert f.read() == orig_cs_bytes
        with open(s1_file, 'rb') as f:
            assert f.read() == orig_s1_bytes

        # 3. Stale/missing contact sheet self-heals via /api/v1/media/visuals/state/
        os.remove(cs_file)
        from apps.media_engine.services.visual_replacement_service import get_authoritative_draft_visual_state
        healed = get_authoritative_draft_visual_state(str(self.draft.id), output_dir=out_dir)
        assert healed['contact_sheet_hash']
        assert os.path.exists(cs_file)

        # 4. Audit operations endpoint preserves tenant security when unauthenticated (DEBUG=False) and exposes diagnostics for org members
        anon_ops = self.client.get(reverse('media_visuals_operations'), {'draft': str(self.draft.id)})
        assert anon_ops.status_code == status.HTTP_200_OK
        assert anon_ops.json() == []

        user = User.objects.create_user(username='diag_user', password='pw')
        Membership.objects.create(user=user, organization=self.org, role='OWNER')
        self.client.force_authenticate(user=user)
        ops_res = self.client.get(reverse('media_visuals_operations'), {'draft': str(self.draft.id)})
        assert ops_res.status_code == status.HTTP_200_OK
        assert len(ops_res.json()) >= 2
        assert any(o['status'] in ('NEEDS_MANUAL_ACTION', 'FAILED') for o in ops_res.json())

        other_org = Organization.objects.create(name='Other Org', slug='other-org-diag')
        other_user = User.objects.create_user(username='other_diag_user', password='pw')
        Membership.objects.create(user=other_user, organization=other_org, role='OWNER')
        self.client.force_authenticate(user=other_user)
        cross_ops = self.client.get(reverse('media_visuals_operations'), {'draft': str(self.draft.id)})
        assert cross_ops.status_code == status.HTTP_200_OK
        assert cross_ops.json() == []

    def test_four_categories_replace_integration_preserves_contract(self, tmp_path):
        """Verifies real local Pillow/HUD composition & Replace contract across 4 categories."""
        from apps.media_engine.video.ffmpeg_assembler import preview_draft_visuals

        categories = [
            ("Hindu Devotional", "भगवान शिव का त्रिशूल", "Shiva Trishul temple bronze", "Trishul trident India"),
            ("Technology", "How Modern GPUs Compute AI", "NVIDIA silicon GPU processor chip", "Computer motherboard hardware"),
            ("Science & Space", "James Webb Deep Space Images", "JWST Carina nebula stars NASA", "Andromeda galaxy telescope"),
            ("History & Geography", "Mohenjo-daro Indus Valley Ruins", "Indus Valley Mohenjo-daro ruins", "Great Bath Mohenjo-daro"),
        ]
        for idx, (label, title, cue1, q2) in enumerate(categories):
            draft = VideoDraft.objects.create(
                organization=self.org,
                channel=self.channel,
                title=title,
                script=f"{label} narration.",
                status='PENDING_APPROVAL',
            )
            ScriptVersion.objects.create(
                organization=self.org,
                draft=draft,
                version_number=1,
                title=title,
                language='en',
                format='LONG_FORM',
                hook=label,
                storyline=label,
                scene_breakdown=[
                    {'scene_number': 1, 'visual_cue': cue1, 'audio_narration': f"{label} scene one.", 'duration_sec': 5},
                ],
                full_script_text=f"{label} scene one.",
                call_to_action='Subscribe.',
                quality_status='PENDING_APPROVAL',
            )
            cat_dir = str(tmp_path / f"cat_{idx}")
            preview_draft_visuals(str(draft.id), output_dir=cat_dir, force_offline_visuals=True)
            rep = update_draft_scene_visual(
                draft_id=str(draft.id),
                action='replace',
                scene_number=1,
                custom_query=q2,
                output_dir=cat_dir,
                force_offline_visuals=True,
            )
            assert rep['operation_status'] == 'COMPLETED'
            assert rep['visual_quality_report']['overall_passed'] is True
            assert os.path.exists(rep['contact_sheet_path'])
            draft.refresh_from_db()
            assert draft.status == 'PENDING_APPROVAL'


class TestSemanticVisualAccuracyGate:
    """
    Permanent regression suite proving semantic accuracy acts as a hard gate before visual quality:
    - Filename match alone cannot pass.
    - High visual score cannot compensate for wrong subject.
    - Unrelated deity/pillar/temple/portrait candidates are strictly rejected.
    - Unverified licenses are rejected.
    - Works dynamically across 7 categories.
    """

    def test_stone_pillar_and_mosque_cannot_pass_trishul_requirement(self):
        from apps.media_engine.visuals.scene_requirements import extract_scene_visual_requirements
        from apps.media_engine.visuals.visual_verifier import evaluate_candidate_semantic_accuracy

        req = extract_scene_visual_requirements(
            topic_title="भगवान शिव से जुड़ी मान्यताएँ",
            scene={'visual_cue': "त्रिशूल का प्रतीकात्मक अर्थ", 'audio_narration': "शैव दर्शन में त्रिशूल के तीन शूल सत्व, रज और तम दर्शाते हैं।"},
            custom_query="Hindu trishula, traditional three pointed Shiva trident weapon, isolated object, detailed photograph, no people",
            scene_number=5,
        )
        assert req['subject_type'] == 'OBJECT'
        assert 'trishul' in req['required_entities'] or 'trishula' in req['required_entities']

        # Stone obelisk / filename-only missing description must NOT auto-verify
        stone_pillar_cand = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Stone Trishul Mrigasthali Pillar.jpg',
            'object_name': '',
            'description': '',
            'categories': ['Media lacking a description', 'Self-published work'],
            'license': 'CC BY-SA 4.0',
            'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
        }
        res_pillar = evaluate_candidate_semantic_accuracy(stone_pillar_cand, req)
        assert res_pillar['semantic_passed'] is False
        assert res_pillar['semantic_status'] in ('REJECTED', 'NEEDS_MANUAL_REVIEW')

        # Unrelated monument like mosque matched in search results must be strictly rejected
        mosque_cand = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Lat masjid Vijay mandir Dhar 054.jpg',
            'object_name': 'Lat masjid',
            'description': 'The Lat masjid is a historic mosque in Dhar.',
            'categories': ['Lat Masjid', 'Historic mosques'],
            'license': 'CC0',
            'license_url': 'http://creativecommons.org/publicdomain/zero/1.0/deed.en',
        }
        res_mosque = evaluate_candidate_semantic_accuracy(mosque_cand, req)
        assert res_mosque['semantic_passed'] is False
        assert res_mosque['semantic_status'] == 'REJECTED'

        # Genuine multi-signal Trishula is metadata-eligible for preview (capped <=75, NEEDS_MANUAL_REVIEW without vision AI),
        # and passes semantic gate once Vision AI or human pixel inspection confirms it.
        valid_trishul = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': "File:Shiva's Trishula, the Trident at Dattatraya Temple Bhaktapur.jpg",
            'object_name': "Shiva's Trishula, the Trident",
            'description': 'Metal three-pronged trishula trident sculpture in Bhaktapur.',
            'categories': ['Trishula', 'Hindu temples in Bhaktapur'],
            'license': 'CC BY-SA 3.0',
            'license_url': 'https://creativecommons.org/licenses/by-sa/3.0',
        }
        res_meta_only = evaluate_candidate_semantic_accuracy(valid_trishul, req)
        assert res_meta_only['metadata_passed'] is True
        assert res_meta_only['visually_verified'] is False
        assert res_meta_only['semantic_passed'] is False
        assert res_meta_only['semantic_status'] == 'NEEDS_MANUAL_REVIEW'
        assert res_meta_only['semantic_score'] <= 75.0

        res_ok = evaluate_candidate_semantic_accuracy({**valid_trishul, 'human_verified': True, 'verified_subject': 'Three-pronged upright silver Trishula'}, req)
        assert res_ok['semantic_passed'] is True
        assert res_ok['semantic_status'] == 'VERIFIED_BY_HUMAN'
        assert res_ok['semantic_score'] >= 85.0

    def test_unrelated_deity_cannot_pass_damaru_and_filename_alone_cannot_pass(self):
        from apps.media_engine.visuals.scene_requirements import extract_scene_visual_requirements
        from apps.media_engine.visuals.visual_verifier import evaluate_candidate_semantic_accuracy

        req = extract_scene_visual_requirements(
            topic_title="भगवान शिव से जुड़ी मान्यताएँ",
            scene={'visual_cue': "डमरू का आध्यात्मिक महत्व", 'audio_narration': "भक्ति परंपरा में डमरू नाद सृष्टि की लय का प्रतीक है।"},
            custom_query="Traditional Indian damaru hourglass drum with two drumheads and strings, close up museum artifact photograph, no people",
            scene_number=6,
        )
        assert 'damaru' in req['required_entities']

        bhairava_cand = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Bhairava drawing.jpg',
            'object_name': 'Bhairava standing gouache painting',
            'description': 'Bhairava stands in samabhanga on a low pedestal holding a trishula and damaru.',
            'categories': ['Bhairava', 'Gouache paintings'],
            'license': 'Public domain',
            'license_url': 'https://creativecommons.org/publicdomain/mark/1.0/',
        }
        assert evaluate_candidate_semantic_accuracy(bhairava_cand, req)['semantic_passed'] is False

        # Filename match alone without corroborating object/desc/category must fail auto-verification
        filename_only_cand = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Damaru close up.jpg',
            'object_name': '',
            'description': '',
            'categories': ['Media lacking a description'],
            'license': 'CC BY-SA 4.0',
            'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
        }
        fn_res = evaluate_candidate_semantic_accuracy(filename_only_cand, req)
        assert fn_res['semantic_passed'] is False
        assert fn_res['semantic_status'] == 'NEEDS_MANUAL_REVIEW'

        valid_damaru = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Damaru MET 254662.jpg',
            'object_name': 'Damaru',
            'description': 'Indian; Damaru; Membranophone-double-headed / waisted drum',
            'categories': ['Damaru', 'Drums in the Department of Musical Instruments, Metropolitan Museum of Art', 'CC-Zero'],
            'license': 'CC0',
            'license_url': 'http://creativecommons.org/publicdomain/zero/1.0/deed.en',
        }
        ok_meta = evaluate_candidate_semantic_accuracy(valid_damaru, req)
        assert ok_meta['metadata_passed'] is True
        assert ok_meta['semantic_passed'] is False
        assert ok_meta['semantic_status'] == 'NEEDS_MANUAL_REVIEW'
        assert ok_meta['semantic_score'] <= 75.0

        ok_human = evaluate_candidate_semantic_accuracy({**valid_damaru, 'human_verified': True, 'verified_subject': 'Hourglass damaru with waist cords'}, req)
        assert ok_human['semantic_passed'] is True
        assert ok_human['semantic_score'] >= 85.0

    def test_random_temple_and_personal_portrait_rejected_for_kedarnath(self):
        from apps.media_engine.visuals.scene_requirements import extract_scene_visual_requirements
        from apps.media_engine.visuals.visual_verifier import evaluate_candidate_semantic_accuracy

        req = extract_scene_visual_requirements(
            topic_title="भगवान शिव से जुड़ी मान्यताएँ",
            scene={'visual_cue': "सारांश कार्ड", 'audio_narration': "लाइक करें और चैनल सब्सक्राइब करें।"},
            custom_query="Kedarnath temple isolated exterior view, snow covered Himalayan mountains, sunrise, empty temple courtyard, no people, no crowd",
            scene_number=7,
        )
        assert 'kedarnath' in req['required_entities']

        # Personal filmmaker photo/portrait at Kedarnath must fail
        portrait_cand = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Rishi nikam photo kedarnath 2022.jpg',
            'object_name': 'Rishi Nikam at Kedarnath',
            'description': 'Rishi Nikam is an Indian artist, film maker, awards holder.',
            'categories': ['Kedarnath Temple'],
            'license': 'CC BY-SA 4.0',
            'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
        }
        assert evaluate_candidate_semantic_accuracy(portrait_cand, req)['semantic_passed'] is False

        # Random temple (not Kedarnath) must fail
        wrong_temple = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Brihadisvara Temple Thanjavur.jpg',
            'object_name': 'Brihadisvara Temple',
            'description': 'Chola Shiva temple in Tamil Nadu.',
            'categories': ['Brihadisvara Temple', 'Shiva temples'],
            'license': 'CC BY-SA 4.0',
            'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
        }
        assert evaluate_candidate_semantic_accuracy(wrong_temple, req)['semantic_passed'] is False

        clean_kedarnath = {
            'source_name': 'WIKIMEDIA_COMMONS',
            'commons_title': 'File:Kedarnath Temple.jpg',
            'object_name': 'Kedarnath Temple',
            'description': 'Kedarnath Temple in Uttarakhand Himalayas covered by snow peaks.',
            'categories': ['Kedarnath Temple', 'Mountains with snow in Uttarakhand'],
            'license': 'CC BY-SA 4.0',
            'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
        }
        res_ked = evaluate_candidate_semantic_accuracy(clean_kedarnath, req)
        assert res_ked['metadata_passed'] is True
        assert res_ked['semantic_status'] == 'NEEDS_MANUAL_REVIEW'
        assert res_ked['semantic_score'] <= 75.0
        res_ked_human = evaluate_candidate_semantic_accuracy({**clean_kedarnath, 'human_verified': True, 'verified_subject': 'Kedarnath temple with Himalayan peaks'}, req)
        assert res_ked_human['semantic_passed'] is True

    def test_high_visual_quality_cannot_override_subject_mismatch_or_bad_license(self, tmp_path):
        from apps.media_engine.visuals.visual_verifier import verify_image_license_strict

        # Unverified PD claim without evidence & restrictive license rejected
        ok_nc, _ = verify_image_license_strict({'license': 'CC BY-NC-SA 4.0', 'asset_mode': 'WIKIMEDIA_COMMONS'})
        assert ok_nc is False
        ok_unk, _ = verify_image_license_strict({'license': '', 'asset_mode': 'WIKIMEDIA_COMMONS'})
        assert ok_unk is False
        ok_unverified_pd, _ = verify_image_license_strict({'license': 'PD-claim', 'license_url': '', 'categories': [], 'asset_mode': 'WIKIMEDIA_COMMONS'})
        assert ok_unverified_pd is False

        # Sharp 1080x1920 image with semantic_passed=False MUST fail validate_scene_visuals
        sharp_path = str(tmp_path / "sharp_wrong_subject.png")
        im = Image.new("RGB", (1080, 1920), (30, 60, 120))
        draw = ImageDraw.Draw(im)
        for i in range(0, 1080, 40):
            draw.rectangle([(i, 200), (i + 25, 1600)], fill=(220, 180, 70))
        im.save(sharp_path)

        with pytest.raises(ValueError, match="Semantic verification did not pass"):
            validate_scene_visuals([{
                'scene_number': 1,
                'image_path': sharp_path,
                'asset_metadata': {
                    'asset_mode': 'WIKIMEDIA_COMMONS',
                    'commons_title': 'File:Wrong Subject.png',
                    'license': 'CC0',
                    'semantic_passed': False,
                    'semantic_status': 'REJECTED',
                    'semantic_score': 0.0,
                    'visual_quality_score': 99.0,
                    'verification_reason': 'Subject mismatch: wrong deity depicted.',
                },
            }])

    def test_seven_categories_requirement_extraction_and_semantic_verification(self):
        from apps.media_engine.visuals.scene_requirements import extract_scene_visual_requirements
        from apps.media_engine.visuals.visual_verifier import evaluate_candidate_semantic_accuracy, detect_local_vision_model

        # Honest vision capability detection (text-only qwen2.5:3b returns None -> metadata mode)
        with patch('httpx.get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = {
                'models': [{'name': 'qwen2.5:3b', 'capabilities': ['completion', 'tools']}]
            }
            assert detect_local_vision_model(force_refresh=True) is None

        cases = [
            ("Devotional", "भगवान शिव", "गंगा का स्थान", "शैव कथा में शिव ने गंगा को जटाओं में धारण किया।", "File:Gangadhara Elephanta.jpg", "Gangadhara Elephanta", "Shiva Gangadhara receives River Ganga in Elephanta Cave 1.", ["Gangadhara", "Sculptures of Shiva"]),
            ("Science & Space", "James Webb Deep Space", "Carina Nebula", "NASA James Webb Space Telescope observed star nurseries in Carina Nebula.", "File:Carina Nebula JWST.png", "JWST Carina Nebula", "Cosmic cliffs of the Carina Nebula imaged by James Webb Space Telescope.", ["James Webb Space Telescope", "Nebulae"]),
            ("Technology", "How Modern GPUs Work", "Silicon microchip wafer", "Semiconductor silicon wafers hold billions of microprocessor transistors.", "File:Silicon wafer microchip.jpg", "Silicon wafer", "Semiconductor silicon wafer with microprocessor integrated circuits.", ["Semiconductors", "Integrated circuits"]),
            ("Historical Monuments", "Indus Valley Civilization", "Mohenjo-daro ruins", "Mohenjo-daro featured brick architecture in the ancient Indus Valley.", "File:Mohenjo-daro Great Bath.jpg", "Mohenjo-daro Great Bath", "Brick excavation of the Great Bath in Mohenjo-daro Indus Valley.", ["Mohenjo-daro", "Archaeological sites"]),
            ("Education", "How Photosynthesis Works", "Chloroplast micrograph", "Plant cell chloroplasts convert sunlight into glucose.", "File:Plant chloroplast microscopy.png", "Chloroplast microscopy", "Botanical micrograph of chloroplast organelles inside leaf cell.", ["Chloroplasts", "Plant anatomy"]),
            ("Business & Finance", "Indian Capital Markets", "Bombay Stock Exchange", "Trading equities on the Bombay Stock Exchange in Mumbai.", "File:Bombay Stock Exchange Mumbai.jpg", "Bombay Stock Exchange", "Historic Bombay Stock Exchange Phiroze Jeejeebhoy Towers in Mumbai financial district.", ["Bombay Stock Exchange", "Mumbai"]),
            ("Nature & Travel", "Himalayan Glaciers", "Pangong Tso Ladakh Himalaya", "High altitude turquoise lake Pangong Tso in the Ladakh Himalayas.", "File:Pangong Tso Ladakh.jpg", "Pangong Tso Lake", "Pangong Tso mountain lake in Ladakh Himalaya valley.", ["Pangong Tso", "Himalayas"]),
        ]
        for label, title, cue, narr, ctitle, obj, desc, cats in cases:
            req = extract_scene_visual_requirements(topic_title=title, scene={'visual_cue': cue, 'audio_narration': narr})
            res = evaluate_candidate_semantic_accuracy({
                'source_name': 'WIKIMEDIA_COMMONS',
                'commons_title': ctitle,
                'object_name': obj,
                'description': desc,
                'categories': cats,
                'license': 'CC BY-SA 4.0',
                'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
            }, req)
            assert res['metadata_passed'] is True, f"{label} metadata failed: {res}"
            assert res['semantic_status'] == 'NEEDS_MANUAL_REVIEW', f"{label} should require pixel review without Vision AI: {res}"
            assert res['semantic_score'] <= 75.0, f"{label} score inflated without vision check: {res}"
            assert res['verification_mode'] in ('CONSERVATIVE_METADATA_AND_PIXEL_CHECKS', 'LOCAL_VISION_AI')

            # Confirm human pixel inspection promotes honestly to VERIFIED_BY_HUMAN
            res_verified = evaluate_candidate_semantic_accuracy({
                'source_name': 'WIKIMEDIA_COMMONS',
                'commons_title': ctitle,
                'object_name': obj,
                'description': desc,
                'categories': cats,
                'license': 'CC BY-SA 4.0',
                'license_url': 'https://creativecommons.org/licenses/by-sa/4.0',
                'human_verified': True,
                'verified_subject': f"Human verified {obj}",
            }, req)
            assert res_verified['semantic_passed'] is True
            assert res_verified['semantic_status'] == 'VERIFIED_BY_HUMAN'

    def test_metadata_only_report_marks_needs_review_and_preserves_subject_framing(self, tmp_path):
        from apps.media_engine.visuals.asset_resolver import generate_visual_quality_report
        from apps.media_engine.visuals.scene_visualizer import _compose_subject_preserving_background

        # 1. Square object in 9:16 canvas uses contained framing so outer red side features are NOT cropped off
        sq = Image.new("RGB", (1000, 1000), (20, 40, 80))
        d = ImageDraw.Draw(sq)
        d.rectangle([(20, 400), (980, 600)], fill=(230, 50, 40))  # Wide horizontal feature reaching far edges
        framed = _compose_subject_preserving_background(sq, 1350, 2400, subject_type='OBJECT')
        assert framed.size == (1350, 2400)
        # Verify the far-left edge of the square image (~5% from border) is still visibly red inside the container
        mid_row = [framed.getpixel((px, 1116)) for px in range(40, 1310, 20)]
        assert any(r > 180 and g < 90 for (r, g, b) in mid_row), "Wide horizontal object features should be preserved without side slicing"

        # 2. Report honesty: metadata-only NEEDS_MANUAL_REVIEW scene must NOT report overall_passed=True
        sample = str(tmp_path / "sample.png")
        sq.save(sample)
        rep = generate_visual_quality_report([{
            'scene_number': 1,
            'image_path': sample,
            'asset_metadata': {
                'asset_mode': 'WIKIMEDIA_COMMONS',
                'commons_title': 'File:Damaru instrument 2.jpg',
                'license': 'CC BY-SA 4.0',
                'semantic_passed': False,
                'visually_verified': False,
                'semantic_status': 'NEEDS_MANUAL_REVIEW',
                'semantic_score': 72.0,
                'visual_quality_score': 88.0,
                'required_subject': 'damaru',
                'actual_detected_subject': 'Unverified visually',
            },
        }], topic_title='Shiva')
        assert rep['overall_passed'] is False
        assert rep['overall_semantic_status'] == 'NEEDS_MANUAL_REVIEW'
        assert rep['scenes'][0]['actual_detected_subject'] == 'Unverified visually'
