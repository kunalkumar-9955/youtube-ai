from typing import List, Dict, Optional

class DescriptionGenerator:
    """
    Generates YouTube video descriptions following best practices:
    - Contextual opening hook
    - Transparent summary of script content
    - Real timestamps ONLY when explicit scene cues exist (Never invented)
    - Clean hashtags and calls to action
    """

    def generate_description(
        self,
        topic: str,
        script_summary: str,
        target_keywords: List[str],
        channel_name: str = "TubePilot AI Channel",
        timestamps: Optional[List[Dict[str, str]]] = None,
        hashtags: Optional[List[str]] = None,
        source_references: Optional[List[str]] = None
    ) -> str:
        kw_list = ", ".join(target_keywords[:5]) if target_keywords else topic
        clean_summary = script_summary.strip() or f"In this video, we explore {topic} in depth, covering practical concepts and real-world techniques."

        # 1. Opening Hook & Context
        description_parts = [
            f"📌 In this video, we break down {topic} with a complete, practical walkthrough.",
            "",
            clean_summary,
            "",
            "Key topics covered in this video include: " + kw_list + ".",
        ]

        # 2. Verified Timestamps (ONLY if explicitly provided)
        if timestamps and len(timestamps) > 0:
            description_parts.extend([
                "",
                "⏳ TIMESTAMPS:",
            ])
            for item in timestamps:
                time_code = item.get('time', '0:00')
                label = item.get('title', 'Chapter')
                description_parts.append(f"{time_code} - {label}")

        # 3. Source References (if provided)
        if source_references and len(source_references) > 0:
            description_parts.extend([
                "",
                "📚 RESOURCES & REFERENCES:",
            ])
            for ref in source_references:
                description_parts.append(f"• {ref}")

        # 4. Channel Info & CTA
        description_parts.extend([
            "",
            "🔔 SUBSCRIBE & ENGAGE:",
            f"If you found this breakdown helpful, like this video and subscribe to {channel_name} for more in-depth tutorials and automation guides.",
            "",
            "💬 Have questions or insights? Drop a comment below!",
        ])

        # 5. Hashtags (Clean and relevant)
        tags_to_use = hashtags or [f"#{topic.replace(' ', '')}", "#YouTubeAutomation", "#Tutorial"]
        formatted_hashtags = " ".join([tag if tag.startswith('#') else f"#{tag}" for tag in tags_to_use[:6]])
        description_parts.extend([
            "",
            formatted_hashtags
        ])

        return "\n".join(description_parts)

