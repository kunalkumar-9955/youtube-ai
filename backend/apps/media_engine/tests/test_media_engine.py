import os
import wave
import pytest
from django.urls import reverse
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.research.models import ScriptVersion
from apps.media_engine.models import MediaAsset
from apps.media_engine.audio.factory import get_audio_engine
from apps.media_engine.visuals.thumbnail_generator import generate_thumbnail
from apps.media_engine.visuals.scene_visualizer import generate_scene_card
from apps.media_engine.video.ffmpeg_assembler import (
    assemble_video_from_scenes,
    assemble_draft_video,
    calculate_file_sha256
)

@pytest.mark.django_db
class TestMediaEngine:
    def setup_method(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='media_admin', password='testpassword123')
        self.org = Organization.objects.create(name='Media Production Studio')
        self.membership = Membership.objects.create(
            user=self.user,
            organization=self.org,
            role='OWNER',
            can_approve_videos=True
        )
        self.channel = YouTubeChannel.objects.create(
            organization=self.org,
            channel_id='UC_media_test_01',
            title='Production Channel'
        )
        self.draft = VideoDraft.objects.create(
            organization=self.org,
            channel=self.channel,
            title='Zero Cost Video Production Guide',
            script='Scene 1: Introduction to autonomous synthesis. Scene 2: Production output verified.',
            status='DRAFT'
        )
        self.script_ver = ScriptVersion.objects.create(
            organization=self.org,
            draft=self.draft,
            version_number=1,
            language='en',
            format='LONG_FORM',
            hook='Stop wasting days rendering video cuts.',
            storyline='How to assemble production videos with FFmpeg and EdgeTTS for ₹0.',
            scene_breakdown=[
                {
                    'scene_number': 1,
                    'visual_cue': 'High-contrast terminal showing FFmpeg assembly pipeline.',
                    'audio_narration': 'Today we are exploring automated video synthesis without paid cloud tools.',
                    'duration_sec': 2.5
                },
                {
                    'scene_number': 2,
                    'visual_cue': 'Architecture slide showing multi-tenant isolation and PostgreSQL 18.',
                    'audio_narration': 'Every single frame and voiceover track is verified before creator approval.',
                    'duration_sec': 3.0
                }
            ],
            full_script_text='Full script content here.',
            call_to_action='Subscribe for more free-first software engineering guides.'
        )

    def test_offline_audio_synthesis(self, tmp_path):
        """Verify that offline audio engine generates valid PCM WAV file with sound headers."""
        engine = get_audio_engine(language='en', force_offline=True)
        out_wav = str(tmp_path / 'test_speech.wav')
        res = engine.synthesize("Welcome to TubePilot AI audio engine.", out_wav)

        assert res['success'] is True
        assert res['is_simulated'] is True
        assert os.path.exists(res['file_path'])
        assert res['file_size_bytes'] > 1000

        # Verify WAV integrity via wave module
        with wave.open(res['file_path'], 'rb') as wf:
            assert wf.getnchannels() == 1
            assert wf.getsampwidth() == 2
            assert wf.getframerate() == 22050
            frames = wf.getnframes()
            assert frames > 0

    def test_thumbnail_generation(self, tmp_path):
        """Verify Long-form (1280x720) and Shorts (1080x1920) thumbnail generation."""
        out_16_9 = str(tmp_path / 'thumb_16_9.png')
        res_16_9 = generate_thumbnail(
            title="Next.js 15 vs Django 6.0: Full Stack Benchmark",
            output_path=out_16_9,
            format_type='LONG_FORM',
            theme_name='RED_CYBER'
        )
        assert res_16_9['success'] is True
        assert res_16_9['resolution'] == '1280x720'
        assert os.path.exists(out_16_9)
        assert os.path.getsize(out_16_9) > 5000

        out_9_16 = str(tmp_path / 'thumb_9_16.png')
        res_9_16 = generate_thumbnail(
            title="3 Local AI Tools You Must Know",
            output_path=out_9_16,
            format_type='SHORTS',
            theme_name='ELECTRIC_BLUE'
        )
        assert res_9_16['success'] is True
        assert res_9_16['resolution'] == '1080x1920'
        assert os.path.exists(out_9_16)

    def test_scene_visualizer(self, tmp_path):
        """Verify generation of rich full-screen visual scene composition with clean overlays."""
        out_card = str(tmp_path / 'scene_01.png')
        res = generate_scene_card(
            scene_number=1,
            total_scenes=3,
            visual_cue="Architecture breakdown showing Celery solo pool and Redis broker.",
            audio_narration="Here is how the asynchronous task queue operates on Windows.",
            duration_sec=4.5,
            output_path=out_card,
            format_type='LONG_FORM',
            force_offline=True,
        )
        assert res['scene_number'] == 1
        assert res['resolution'] == '1280x720'
        assert os.path.exists(out_card)
        assert os.path.exists(res['artwork_path'])
        assert os.path.exists(res['overlay_path'])
        assert res['badge_title']
        assert 'DIRECTOR' not in res['badge_title']

    def test_ffmpeg_video_assembly(self, tmp_path):
        """Verify that FFmpeg stitches visual cards and audio tracks into a valid MP4."""
        engine = get_audio_engine(language='en', force_offline=True)

        # Scene 1
        aud1 = str(tmp_path / 'aud1.wav')
        engine.synthesize("Scene one opening hook.", aud1)
        img1 = str(tmp_path / 'img1.png')
        vis1 = generate_scene_card(1, 2, "Visual cue 1", "Narration 1", 2.0, img1, force_offline=True)

        # Scene 2
        aud2 = str(tmp_path / 'aud2.wav')
        engine.synthesize("Scene two outro explanation.", aud2)
        img2 = str(tmp_path / 'img2.png')
        vis2 = generate_scene_card(2, 2, "Visual cue 2", "Narration 2", 2.0, img2, force_offline=True)

        out_mp4 = str(tmp_path / 'final_cut.mp4')
        scenes = [
            {'image_path': img1, 'artwork_path': vis1['artwork_path'], 'overlay_path': vis1['overlay_path'], 'audio_path': aud1, 'duration_sec': 2.0},
            {'image_path': img2, 'artwork_path': vis2['artwork_path'], 'overlay_path': vis2['overlay_path'], 'audio_path': aud2, 'duration_sec': 2.0},
        ]

        res = assemble_video_from_scenes(scenes, out_mp4, width=1280, height=720, temp_dir=str(tmp_path / 'temp_clips'))
        assert res['success'] is True
        assert os.path.exists(out_mp4)
        assert res['file_size_bytes'] > 1000
        assert res['sha256_hash'] == calculate_file_sha256(out_mp4)
        assert res['scenes_count'] == 2

    def test_full_draft_video_synthesis_and_approval_binding(self, tmp_path):
        """Verify end-to-end assemble_draft_video binds SHA-256 hash and enforces human approval."""
        out_dir = str(tmp_path / 'draft_media')
        res = assemble_draft_video(
            draft_id=str(self.draft.id),
            output_dir=out_dir,
            force_offline_audio=True,
            force_offline_visuals=True,
        )

        assert res['status'] == 'PENDING_APPROVAL'
        assert res['is_motion_video'] is True
        assert len(res['visual_assets']) == 2
        self.draft.refresh_from_db()
        assert self.draft.status == 'PENDING_APPROVAL'
        assert self.draft.video_file_path == res['video_file_path']
        assert self.draft.video_file_hash == res['video_file_hash']
        assert self.draft.approved_script_version == 1
        assert os.path.exists(res['video_file_path'])

    def test_visual_license_validation_and_blank_frame_rejection(self, tmp_path):
        """Verify copyrighted licenses and blank dark frames are strictly rejected before rendering."""
        from PIL import Image
        from apps.media_engine.visuals.asset_resolver import (
            is_permissive_license,
            validate_scene_visuals,
            create_contact_sheet,
        )

        assert is_permissive_license("Public domain") is True
        assert is_permissive_license("CC0") is True
        assert is_permissive_license("CC BY-SA 4.0") is True
        assert is_permissive_license("CC BY 2.0") is True
        assert is_permissive_license("All rights reserved") is False
        assert is_permissive_license("CC BY-NC-SA 4.0") is False
        assert is_permissive_license("Fair use") is False

        # Solid blank dark card must be rejected
        blank_path = str(tmp_path / "blank_dark.png")
        Image.new("RGB", (1080, 1920), (14, 16, 24)).save(blank_path)
        with pytest.raises(ValueError, match="blank/(solid|flat)"):
            validate_scene_visuals([{'image_path': blank_path, 'artwork_path': blank_path}])

        # Missing file must be rejected
        with pytest.raises(ValueError, match="missing"):
            validate_scene_visuals([{'image_path': str(tmp_path / "does_not_exist.png")}])

        # Valid procedural visual + contact sheet succeeds
        scene_out = str(tmp_path / "shiva_scene.png")
        generate_scene_card(
            scene_number=2,
            total_scenes=7,
            visual_cue="बिंदु 1: 'तीसरा नेत्र (त्रिनेत्र)' का प्रतीकात्मक चित्रण",
            audio_narration="1. तीसरा नेत्र (त्रिनेत्र): परंपरा में यह ज्ञान और विवेक का प्रतीक है।",
            duration_sec=8.0,
            output_path=scene_out,
            format_type='SHORTS',
            topic_title="भगवान शिव से जुड़ी 5 मान्यताएँ",
            force_offline=True,
        )
        validate_scene_visuals([{'image_path': scene_out}])
        sheet_out = str(tmp_path / "contact_sheet.png")
        create_contact_sheet([scene_out], sheet_out, labels=["Scene 2"])
        assert os.path.exists(sheet_out) and os.path.getsize(sheet_out) > 5000

    def test_media_api_status(self):
        """Verify /api/v1/media/status/ endpoint returns FFmpeg and speech engine status."""
        url = reverse('media_status')
        res = self.client.get(url)
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data['status'] == 'healthy'
        assert data['ffmpeg']['available'] is True
        assert data['ffmpeg']['version'] == '9.0.2'
        assert 'en' in data['audio_engine']['languages_supported']
        assert 'hi' in data['audio_engine']['languages_supported']

