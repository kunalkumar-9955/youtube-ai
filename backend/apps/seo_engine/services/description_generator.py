from typing import List, Dict, Optional

class DescriptionGenerator:
    """
    Generates YouTube video descriptions following best practices:
    - Contextual opening hook in matching language
    - Transparent summary of script content
    - Real timestamps ONLY when explicit scene cues exist (Never invented)
    - Verified source references when available
    - Domain-appropriate hashtags and CTA
    """

    def generate_description(
        self,
        topic: str,
        script_summary: str,
        target_keywords: List[str],
        channel_name: str = "TubePilot AI Channel",
        timestamps: Optional[List[Dict[str, str]]] = None,
        hashtags: Optional[List[str]] = None,
        source_references: Optional[List[str]] = None,
        language: str = "en"
    ) -> str:
        is_hi = language == 'hi' or any('\u0900' <= c <= '\u097F' for c in topic)
        kw_list = ", ".join(target_keywords[:5]) if target_keywords else topic
        clean_summary = (script_summary or '').strip()

        if is_hi:
            clean_summary = clean_summary or f"इस वीडियो में हम {topic} से जुड़े महत्वपूर्ण पहलुओं और संदर्भों की सरल व्याख्या कर रहे हैं।"
            description_parts = [
                f"📌 इस वीडियो में जानिए: {topic}",
                "",
                clean_summary,
                "",
                f"मुख्य विषय: {kw_list}",
            ]
            if timestamps and len(timestamps) > 0:
                description_parts.extend(["", "⏳ समय-चिह्न (TIMESTAMPS):"])
                for item in timestamps:
                    description_parts.append(f"{item.get('time', '0:00')} - {item.get('title', 'भाग')}")
            if source_references and len(source_references) > 0:
                description_parts.extend(["", "📚 संदर्भ और स्रोत (REFERENCES):"])
                for ref in source_references:
                    description_parts.append(f"• {ref}")
            description_parts.extend([
                "",
                "🔔 सदस्यता एवं संवाद:",
                f"यदि यह वीडियो जानकारीपूर्ण लगा, तो इसे लाइक करें और अधिक ज्ञानवर्धक वीडियो के लिए {channel_name} को सब्सक्राइब करें।",
                "💬 अपने विचार और प्रश्न नीचे कमेंट बॉक्स में अवश्य साझा करें।",
            ])
        else:
            clean_summary = clean_summary or f"In this video, we explore {topic} in depth with structured, source-aware insights."
            description_parts = [
                f"📌 In this video, we break down {topic} clearly and accurately.",
                "",
                clean_summary,
                "",
                "Key topics covered in this video include: " + kw_list + ".",
            ]
            if timestamps and len(timestamps) > 0:
                description_parts.extend(["", "⏳ TIMESTAMPS:"])
                for item in timestamps:
                    description_parts.append(f"{item.get('time', '0:00')} - {item.get('title', 'Chapter')}")
            if source_references and len(source_references) > 0:
                description_parts.extend(["", "📚 RESOURCES & REFERENCES:"])
                for ref in source_references:
                    description_parts.append(f"• {ref}")
            description_parts.extend([
                "",
                "🔔 SUBSCRIBE & ENGAGE:",
                f"If you found this breakdown helpful, like this video and subscribe to {channel_name} for more informative videos.",
                "",
                "💬 Have questions or insights? Drop a comment below!",
            ])

        tags_to_use = hashtags or ([f"#{topic.replace(' ', '')}", "#HindiKnowledge"] if is_hi else [f"#{topic.replace(' ', '')}", "#Explained"])
        formatted_hashtags = " ".join([tag if tag.startswith('#') else f"#{tag}" for tag in tags_to_use[:6]])
        description_parts.extend(["", formatted_hashtags])

        return "\n".join(description_parts)
