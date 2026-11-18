from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment, ReplyDraft
from apps.community_manager.serializers import CommunityCommentSerializer, ReplyDraftSerializer
from apps.community_manager.services.comment_collector import CommentCollectionService
from apps.community_manager.services.comment_classifier import CommentClassificationService
from apps.community_manager.services.reply_generator import SmartReplyGeneratorService
from apps.community_manager.services.reply_approval_gateway import ReplyApprovalGateway

class CommunityCommentListView(generics.ListAPIView):
    serializer_class = CommunityCommentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        qs = CommunityComment.objects.filter(organization=org).select_related('channel', 'classification').prefetch_related('replies')
        
        channel_id = self.request.query_params.get('channel_id')
        if channel_id:
            qs = qs.filter(channel_id=channel_id)
            
        category = self.request.query_params.get('category')
        if category:
            qs = qs.filter(classification__category=category)
            
        spam = self.request.query_params.get('spam')
        if spam == 'true':
            qs = qs.filter(is_spam_detected=True)
            
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(text__icontains=search)
            
        return qs


class SyncCommentsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        org = get_request_organization(self.request)
        channel_id = request.data.get('channel_id')
        if not channel_id:
            return Response({'error': 'channel_id is required'}, status=status.HTTP_400_BAD_REQUEST)
            
        channel = get_object_or_404(YouTubeChannel, id=channel_id, organization=org)
        collector = CommentCollectionService()
        result = collector.collect_channel_comments(channel, max_results=20)
        return Response(result, status=status.HTTP_200_OK)


class ClassifyCommentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, comment_id):
        org = get_request_organization(self.request)
        comment = get_object_or_404(CommunityComment, id=comment_id, organization=org)
        classifier = CommentClassificationService()
        classification = classifier.classify_comment(comment)
        return Response({
            'comment_id': str(comment.id),
            'category': classification.category,
            'confidence': classification.confidence,
            'explanation': classification.explanation,
            'recommended_action': classification.recommended_action,
            'is_spam_or_abuse': classification.is_spam_or_abuse,
            'spam_reasons': classification.spam_reasons
        }, status=status.HTTP_200_OK)


class GenerateRepliesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, comment_id):
        org = get_request_organization(self.request)
        comment = get_object_or_404(CommunityComment, id=comment_id, organization=org)
        generator = SmartReplyGeneratorService()
        drafts = generator.generate_reply_candidates(comment)
        serializer = ReplyDraftSerializer(drafts, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ApproveReplyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, reply_id):
        org = get_request_organization(self.request)
        reply = get_object_or_404(ReplyDraft, id=reply_id, organization=org)
        notes = request.data.get('notes', 'Approved by reviewer')
        gateway = ReplyApprovalGateway()
        approval = gateway.grant_approval(reply, request.user, notes=notes)
        return Response(ReplyDraftSerializer(reply).data, status=status.HTTP_200_OK)


class RejectReplyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, reply_id):
        org = get_request_organization(self.request)
        reply = get_object_or_404(ReplyDraft, id=reply_id, organization=org)
        reason = request.data.get('reason', 'Rejected by reviewer')
        gateway = ReplyApprovalGateway()
        approval = gateway.reject_reply(reply, request.user, reason=reason)
        return Response(ReplyDraftSerializer(reply).data, status=status.HTTP_200_OK)


class PostReplyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, reply_id):
        org = get_request_organization(self.request)
        reply = get_object_or_404(ReplyDraft, id=reply_id, organization=org)
        gateway = ReplyApprovalGateway()
        result = gateway.post_reply_to_youtube(reply)
        return Response(result, status=status.HTTP_200_OK if result.get('status') != 'FAILED' else status.HTTP_400_BAD_REQUEST)


class EditReplyTextView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, reply_id):
        org = get_request_organization(self.request)
        reply = get_object_or_404(ReplyDraft, id=reply_id, organization=org)
        new_text = request.data.get('reply_text')
        if not new_text:
            return Response({'error': 'reply_text is required'}, status=status.HTTP_400_BAD_REQUEST)
        reply.reply_text = new_text
        reply.save()  # Auto-invalidates if previously approved
        return Response(ReplyDraftSerializer(reply).data, status=status.HTTP_200_OK)

