from typing import Dict, Any, List, Optional
from apps.seo_engine.models import SEOAnalysis
from .title_generator import AITitleGenerator
from .description_generator import DescriptionGenerator
from .tags_generator import TagsHashtagsGenerator
from .seo_scorer import SEOQualityScorer

class SEOOrchestrator:
    """
    Coordinates title generation, description synthesis, tag discovery,
    and transparent quality evaluation for a video draft or topic.
    """

    def __init__(self):
        self.title_gen = AITitleGenerator()
        self.desc_gen = DescriptionGenerator()
        self.tags_gen = TagsHashtagsGenerator()
        self.scorer = SEOQualityScorer()

    def generate_full_seo_package(
        self,
        topic: str,
        script_summary: str = "",
        language: str = "en",
        video_format: str = "LONG_FORM",
        channel_name: str = "TubePilot AI Channel",
        category: str = "Technology",
        timestamps: Optional[List[Dict[str, str]]] = None,
        source_references: Optional[List[str]] = None,
        organization=None,
        draft=None
    ) -> Dict[str, Any]:
        # 1. Generate Title Suggestions
        title_suggestions = self.title_gen.generate_titles(
            topic=topic,
            script_summary=script_summary,
            language=language,
            video_format=video_format,
            channel_name=channel_name
        )
        primary_title = title_suggestions[0]['title'] if title_suggestions else topic

        # 2. Generate Tags & Hashtags
        tags, hashtags = self.tags_gen.generate_tags_and_hashtags(
            topic=topic,
            script_text=script_summary,
            category=category
        )

        # 3. Generate Description
        target_kws = [t['main_keyword'] for t in title_suggestions if 'main_keyword' in t]
        description = self.desc_gen.generate_description(
            topic=topic,
            script_summary=script_summary,
            target_keywords=target_kws or [topic],
            channel_name=channel_name,
            timestamps=timestamps,
            hashtags=hashtags,
            source_references=source_references
        )

        # 4. Evaluate SEO Quality Score
        score_data = self.scorer.evaluate(
            title=primary_title,
            description=description,
            tags=tags,
            hashtags=hashtags,
            focus_keyword=topic
        )

        # 5. Persist record if organization is provided
        analysis_record = None
        if organization:
            analysis_record = SEOAnalysis.objects.create(
                organization=organization,
                draft=draft,
                topic_title=topic,
                target_keywords=target_kws or [topic],
                language=language,
                video_format=video_format,
                title_suggestions=title_suggestions,
                generated_description=description,
                tags=tags,
                hashtags=hashtags,
                seo_score=score_data['overall_score'],
                score_breakdown=score_data['breakdown'],
                is_ai_generated=True
            )

        return {
            "id": analysis_record.id if analysis_record else None,
            "topic": topic,
            "language": language,
            "video_format": video_format,
            "title_suggestions": title_suggestions,
            "selected_title": primary_title,
            "description": description,
            "tags": tags,
            "hashtags": hashtags,
            "seo_score": score_data['overall_score'],
            "rating": score_data['rating'],
            "score_breakdown": score_data['breakdown'],
            "suggestions": score_data['suggestions'],
            "disclaimer": score_data['disclaimer']
        }

