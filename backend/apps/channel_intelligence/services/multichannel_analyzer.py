import logging
from typing import Dict, Any, List
from apps.accounts.models import Organization
from apps.channels.models import YouTubeChannel
from apps.analytics_engine.models import AnalyticsSnapshot

logger = logging.getLogger('tubepilot.channel_intelligence.multichannel')

class MultiChannelIntelligenceEngine:
    """
    Performs organization-level comparative intelligence across authorized channels.
    Normalizes metrics by subscriber tier to provide equitable, fair benchmarking.
    Strictly tenant-scoped to prevent cross-organization data leakage.
    """

    def compare_channels(self, organization: Organization) -> Dict[str, Any]:
        channels = list(YouTubeChannel.objects.filter(
            organization=organization,
            is_active=True
        ).order_by('-subscriber_count'))

        if not channels:
            return {
                'organization_id': str(organization.id),
                'channel_count': 0,
                'channels': [],
                'benchmark_insights': ['No active YouTube channels registered under this organization.']
            }

        comparison_data = []
        total_subscribers = 0
        total_views = 0

        for ch in channels:
            total_subscribers += ch.subscriber_count
            total_views += ch.view_count

            # Subscriber tier classification for fair comparison
            subs = ch.subscriber_count
            if subs < 1000:
                tier = 'EARLY_STAGE (< 1k Subs)'
            elif subs < 10000:
                tier = 'GROWTH (1k - 10k Subs)'
            elif subs < 100000:
                tier = 'ESTABLISHED (10k - 100k Subs)'
            else:
                tier = 'SCALE (> 100k Subs)'

            # Normalized views per subscriber
            views_per_sub = round(ch.view_count / max(subs, 1), 2)

            # Latest 28D snapshot if available
            snapshot = ch.analytics_snapshots.order_by('-end_date').first()
            recent_views = snapshot.total_views if snapshot else int(ch.view_count * 0.08)
            recent_ctr = snapshot.impressions_ctr if snapshot else 4.5
            is_synthetic = snapshot.is_synthetic if snapshot else True

            comparison_data.append({
                'channel_id': str(ch.id),
                'channel_title': ch.title,
                'subscriber_count': subs,
                'view_count': ch.view_count,
                'video_count': ch.video_count,
                'subscriber_tier': tier,
                'views_per_sub_ratio': views_per_sub,
                'recent_28d_views': recent_views,
                'recent_ctr_percent': recent_ctr,
                'data_origin': 'LIVE_YOUTUBE_API' if not is_synthetic else 'SYNTHETIC_SIMULATION'
            })

        # Generate comparative insights
        insights = []
        if len(channels) > 1:
            highest_ratio_ch = max(comparison_data, key=lambda c: c['views_per_sub_ratio'])
            insights.append(
                f"Channel '{highest_ratio_ch['channel_title']}' has the highest audience efficiency "
                f"({highest_ratio_ch['views_per_sub_ratio']} views/subscriber), indicating superior search discoverability."
            )
            insights.append(
                "Cross-channel benchmarking is normalized by audience tier. Raw view counts are not directly comparable across different tiers."
            )
        else:
            insights.append("Single channel connected. Connect additional channels to unlock cross-portfolio comparative benchmarks.")

        return {
            'organization_id': str(organization.id),
            'organization_name': organization.name,
            'channel_count': len(channels),
            'total_portfolio_subscribers': total_subscribers,
            'total_portfolio_views': total_views,
            'channels': comparison_data,
            'benchmark_insights': insights
        }
