from django.urls import path
from .views import (
    MediaEngineStatusView,
    MediaAssetListView,
    SynthesizeAudioView,
    GenerateThumbnailView,
    RenderVideoView,
    PreviewDraftVisualsView,
    PreviewVisualsTaskStatusView,
    SceneVisualActionView,
    DraftVisualStateView,
    VisualOperationListView,
    MediaPreviewFileView,
)

urlpatterns = [
    path('status/', MediaEngineStatusView.as_view(), name='media_status'),
    path('assets/', MediaAssetListView.as_view(), name='media_assets_list'),
    path('audio/synthesize/', SynthesizeAudioView.as_view(), name='media_audio_synthesize'),
    path('thumbnails/generate/', GenerateThumbnailView.as_view(), name='media_thumbnail_generate'),
    path('videos/render/', RenderVideoView.as_view(), name='media_video_render'),
    path('visuals/preview/', PreviewDraftVisualsView.as_view(), name='media_visuals_preview'),
    path('visuals/preview/<str:task_id>/status/', PreviewVisualsTaskStatusView.as_view(), name='media_visuals_preview_status'),
    path('visuals/scene-action/', SceneVisualActionView.as_view(), name='media_visuals_scene_action'),
    path('visuals/state/', DraftVisualStateView.as_view(), name='media_visuals_state'),
    path('visuals/operations/', VisualOperationListView.as_view(), name='media_visuals_operations'),
    path('files/', MediaPreviewFileView.as_view(), name='media_preview_file'),
]

