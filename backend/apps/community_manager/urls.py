from django.urls import path
from apps.community_manager.views import (
    CommunityCommentListView, SyncCommentsView, ClassifyCommentView,
    GenerateRepliesView, ApproveReplyView, RejectReplyView, PostReplyView,
    EditReplyTextView
)

urlpatterns = [
    path('comments/', CommunityCommentListView.as_view(), name='community_comments_list'),
    path('comments/sync/', SyncCommentsView.as_view(), name='community_comments_sync'),
    path('comments/<uuid:comment_id>/classify/', ClassifyCommentView.as_view(), name='community_comment_classify'),
    path('comments/<uuid:comment_id>/generate-replies/', GenerateRepliesView.as_view(), name='community_generate_replies'),
    path('replies/<uuid:reply_id>/approve/', ApproveReplyView.as_view(), name='community_reply_approve'),
    path('replies/<uuid:reply_id>/reject/', RejectReplyView.as_view(), name='community_reply_reject'),
    path('replies/<uuid:reply_id>/post/', PostReplyView.as_view(), name='community_reply_post'),
    path('replies/<uuid:reply_id>/edit/', EditReplyTextView.as_view(), name='community_reply_edit'),
]

