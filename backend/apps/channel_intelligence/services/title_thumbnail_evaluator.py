import os
import re
import math
import logging
from typing import Dict, Any, List, Optional
from PIL import Image, ImageStat
from django.utils import timezone
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.channel_intelligence.models import (
    OptimizationExperiment,
    ExperimentVariant
)

logger = logging.getLogger('tubepilot.channel_intelligence.title_thumb')

class TitleThumbnailIntelligenceEngine:
    """
    Evaluates linguistic title packaging, performs local image analysis on thumbnails,
    and manages controlled variant experiments to optimize CTR without clickbait.
    """

    def analyze_title(self, title: str, category: str = "Technology") -> Dict[str, Any]:
        """
        Linguistic clarity, keyword prominence, readability, and alternative generation.
        """
        char_count = len(title)
        word_count = len(title.split())

        # Clarity & length scoring
        # Ideal YouTube title length: 50 - 70 characters
        if 40 <= char_count <= 70:
            length_score = 95.0
            length_feedback = "Optimal length for desktop and mobile search visibility."
        elif char_count < 40:
            length_score = 75.0
            length_feedback = "Short title; consider adding secondary keyword or specific benefit."
        else:
            length_score = 70.0
            length_feedback = "Long title; may truncate on mobile displays (>60 chars)."

        # Clickbait / Misleading claim check
        clickbait_patterns = [r'\byou won\'t believe\b', r'\bshocking\b', r'\bsecret trick\b', r'\b100% guaranteed\b']
        is_misleading = any(re.search(pat, title, re.IGNORECASE) for pat in clickbait_patterns)

        # Generate 3 alternative title angles
        clean_core = re.sub(r'^(how to|build|create)\s+', '', title, flags=re.IGNORECASE).strip()
        alternatives = [
            {
                'title': f"How to {clean_core.title()}: Complete Step-by-Step Blueprint",
                'angle': 'Search-Optimized / Tutorial',
                'rationale': 'Targets high-intent searchers looking for an exhaustive, trusted guide.'
            },
            {
                'title': f"I Built {clean_core.title()} (Here is What I Learned)",
                'angle': 'Curiosity / Narrative Outcome',
                'rationale': 'Drives browse clicks through personal experience and case-study framing.'
            },
            {
                'title': f"Stop Overcomplicating {clean_core.title()} (Free Architecture)",
                'angle': 'Pain-Point / Cost Reduction',
                'rationale': 'Resonates with indie developers experiencing subscription and complexity fatigue.'
            }
        ]

        return {
            'original_title': title,
            'character_count': char_count,
            'word_count': word_count,
            'length_score': length_score,
            'length_feedback': length_feedback,
            'has_misleading_phrases': is_misleading,
            'estimated_mobile_truncation': char_count > 60,
            'alternative_titles': alternatives
        }

    def analyze_thumbnail_image(self, image_path: str) -> Dict[str, Any]:
        """
        Local image analysis evaluating contrast, resolution, visual balance, and mobile readability.
        """
        if not image_path or not os.path.exists(image_path):
            return {
                'available': False,
                'error': 'Thumbnail file does not exist locally.',
                'recommendation': 'Generate or upload a high-resolution 1280x720 PNG thumbnail.'
            }

        try:
            with Image.open(image_path) as img:
                width, height = img.size
                aspect_ratio = round(width / max(height, 1), 2)
                is_16_9 = abs(aspect_ratio - 1.78) < 0.05

                # Luminance and contrast analysis
                grayscale = img.convert('L')
                stat = ImageStat.Stat(grayscale)
                mean_luminance = stat.mean[0]  # 0 (black) to 255 (white)
                std_dev_contrast = stat.stddev[0]  # Higher means higher contrast

                # Clutter and entropy estimate
                contrast_rating = 'HIGH' if std_dev_contrast > 60 else ('MEDIUM' if std_dev_contrast > 35 else 'LOW')
                brightness_rating = 'DARK' if mean_luminance < 70 else ('BRIGHT' if mean_luminance > 180 else 'BALANCED')

                # Mobile readability estimate
                mobile_friendly = is_16_9 and std_dev_contrast >= 40 and width >= 1280

                findings = []
                if not is_16_9:
                    findings.append(f"Image ratio is {aspect_ratio}:1. Standard YouTube 16:9 (1.78:1) required.")
                if std_dev_contrast < 40:
                    findings.append("Low contrast detected. Increase brightness contrast between text and background.")
                else:
                    findings.append("Good visual contrast between foreground and background elements.")

                if width < 1280:
                    findings.append(f"Resolution is {width}x{height}. Minimum recommended is 1280x720 (HD).")

                return {
                    'available': True,
                    'dimensions': f"{width}x{height}",
                    'is_standard_16_9': is_16_9,
                    'contrast_score': round(std_dev_contrast, 1),
                    'contrast_rating': contrast_rating,
                    'brightness_rating': brightness_rating,
                    'mobile_readability_passed': mobile_friendly,
                    'findings': findings,
                    'recommendation': (
                        "Keep focal subjects on the left two-thirds to avoid YouTube timestamp overlay in bottom-right. "
                        "Ensure key text is legible at 150px thumbnail scale."
                    )
                }
        except Exception as e:
            logger.error("Thumbnail image analysis failed: %s", e)
            return {'available': False, 'error': str(e)}

    def create_title_experiment(
        self,
        channel: YouTubeChannel,
        draft: Optional[VideoDraft],
        control_title: str,
        variant_titles: List[str],
        hypothesis: str = "Clear benefit phrasing will outperform descriptive titling in click-through rate."
    ) -> OptimizationExperiment:
        """
        Provisions a controlled experiment comparing title options.
        """
        exp = OptimizationExperiment.objects.create(
            organization=channel.organization,
            channel=channel,
            video_draft=draft,
            experiment_type='TITLE_VARIANT',
            hypothesis=hypothesis,
            success_metric='CTR',
            start_date=timezone.now().date(),
            measurement_period_days=14,
            status='DRAFT'
        )

        # Control Variant
        ExperimentVariant.objects.create(
            organization=channel.organization,
            experiment=exp,
            variant_label='Control A',
            title_text=control_title,
            is_control=True
        )

        # Candidate Variants
        for idx, alt_title in enumerate(variant_titles):
            label = f"Candidate {chr(66 + idx)}"  # Candidate B, Candidate C...
            ExperimentVariant.objects.create(
                organization=channel.organization,
                experiment=exp,
                variant_label=label,
                title_text=alt_title,
                is_control=False
            )

        logger.info("Created title OptimizationExperiment %s with %d variants", exp.id, len(variant_titles) + 1)
        return exp

    def conclude_experiment(self, experiment_id: str) -> OptimizationExperiment:
        """
        Evaluates measured metrics across variants and records the winning candidate.
        """
        exp = OptimizationExperiment.objects.get(id=experiment_id)
        variants = list(exp.variants.all())

        if not variants:
            exp.status = 'CONCLUDED'
            exp.conclusion = "No variants found to evaluate."
            exp.save()
            return exp

        # Sort variants by measured CTR
        best_variant = max(variants, key=lambda v: (v.measured_ctr, v.measured_views))
        exp.status = 'CONCLUDED'
        exp.winning_variant = best_variant.variant_label
        exp.conclusion = (
            f"Winner: '{best_variant.variant_label}' ({best_variant.title_text}) "
            f"with measured CTR of {best_variant.measured_ctr}% across {best_variant.measured_impressions} impressions."
        )
        exp.end_date = timezone.now().date()
        exp.save()

        logger.info("Concluded OptimizationExperiment %s. Winner: %s", exp.id, exp.winning_variant)
        return exp
