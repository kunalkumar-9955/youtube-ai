from rest_framework import serializers
from apps.community_manager.models import (
    CommunityComment, CommentClassification, ReplyDraft, ReplyApproval
)

class CommentClassificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommentClassification
        fields = [
            'id', 'category', 'confidence', 'explanation',
            'recommended_action', 'is_spam_or_abuse', 'spam_reasons', 'classified_at'
        ]


class ReplyApprovalSerializer(serializers.ModelSerializer):
    approver_name = serializers.CharField(source='approver.username', read_only=True)

    class Meta:
        model = ReplyApproval
        fields = [
            'id', 'approver', 'approver_name', 'from_state', 'to_state',
            'reply_text_hash', 'notes', 'created_at'
        ]


class ReplyDraftSerializer(serializers.ModelSerializer):
    approver_name = serializers.CharField(source='approved_by.username', read_only=True)
    approval_history = ReplyApprovalSerializer(many=True, read_only=True)

    class Meta:
        model = ReplyDraft
        fields = [
            'id', 'comment', 'reply_text', 'tone', 'language', 'status',
            'approved_by', 'approver_name', 'approved_at', 'scheduled_time_utc',
            'posted_at', 'posted_reply_id', 'error_message', 'content_hash',
            'approval_history', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'status', 'approved_by', 'approved_at', 'posted_at', 'posted_reply_id', 'content_hash']


class CommunityCommentSerializer(serializers.ModelSerializer):
    classification = CommentClassificationSerializer(read_only=True)
    replies = ReplyDraftSerializer(many=True, read_only=True)
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = CommunityComment
        fields = [
            'id', 'channel', 'channel_title', 'video', 'youtube_video_id',
            'comment_id', 'parent_comment_id', 'author_name', 'author_profile_image',
            'text', 'like_count', 'published_at', 'moderation_status', 'is_spam_detected',
            'classification', 'replies', 'created_at'
        ]

