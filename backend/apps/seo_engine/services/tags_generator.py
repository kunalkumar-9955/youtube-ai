from typing import List, Dict, Tuple
import re


class TagsHashtagsGenerator:
    """
    Generates structured, non-spammy YouTube tags and hashtags in English or Hindi:
    - Primary keywords (exact match)
    - Secondary keywords (contextual modifiers appropriate to language & category)
    - Long-tail phrases (viewer search intent)
    - Clean hashtags (up to 5 max)
    """

    STOP_WORDS = {
        'the', 'a', 'an', 'and', 'or', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by',
        'is', 'are', 'was', 'were', 'it', 'this', 'that', 'from', 'as', 'into', 'about',
        'से', 'जुड़ी', 'जुड़े', 'और', 'उनके', 'का', 'के', 'की', 'में', 'पर', 'को', 'एक', 'है', 'हैं',
        'अर्थ', 'क्या', 'आप', 'जानते', 'पीछे', 'छिपे', 'आइए', 'इन्हें', 'करते', 'करें', 'लिया',
        'गया', 'जिससे', 'रूप', 'माना', 'जाता', 'कहलाए', 'होने', 'सकते', 'लिए', 'केवल', 'बल्कि',
        'अगर', 'लगी', 'वीडियो', 'लाइक', 'चैनल', 'सब्सक्राइब', 'होंगे', 'होती', 'होता', 'कथा', 'अनुसार',
        'वास्तविक', 'सरल', 'शब्दों', 'संदर्भ', 'प्रस्तुति', 'उपयोगी', 'ऐसी', 'सटीक', 'जानकारी'
    }

    def generate_tags_and_hashtags(
        self,
        topic: str,
        script_text: str = "",
        category: str = "Education",
        max_tags: int = 15,
        language: str = "en",
    ) -> Tuple[List[str], List[str]]:
        clean_topic = topic.strip()
        is_hi = language == 'hi' or any('\u0900' <= c <= '\u097F' for c in clean_topic)

        # Unicode word extraction supporting both Devanagari and Latin terms
        words = [
            w.lower() if w.isascii() else w
            for w in re.findall(r'[\u0900-\u097FA-Za-z0-9_-]{2,}', clean_topic)
            if w.lower() not in self.STOP_WORDS and w not in self.STOP_WORDS
        ]

        tags: List[str] = [clean_topic]
        if len(words) > 1:
            joined = " ".join(words)
            if joined not in tags:
                tags.append(joined)

        for w in words[:4]:
            if w not in tags:
                tags.append(w)

        if is_hi:
            modifiers = ["हिंदी में", "संपूर्ण जानकारी", "मुख्य तथ्य"]
        else:
            modifiers = ["Explained", "Overview", "Guide", "Key Facts"]

        for mod in modifiers:
            tag = f"{clean_topic} {mod}"
            if tag not in tags and len(tag) <= 65:
                tags.append(tag)

        if category and category not in tags:
            tags.append(category)

        script_words = [
            w for w in re.findall(r'[\u0900-\u097FA-Za-z0-9_-]{4,}', script_text[:1000])
            if w.lower() not in self.STOP_WORDS and w not in self.STOP_WORDS
        ]
        for sw in dict.fromkeys(script_words):
            formatted_sw = sw.capitalize() if sw.isascii() else sw
            if formatted_sw.lower() not in [t.lower() for t in tags] and len(tags) < max_tags:
                tags.append(formatted_sw)

        final_tags: List[str] = []
        total_len = 0
        for t in tags[:max_tags]:
            if total_len + len(t) + 1 <= 480:
                final_tags.append(t)
                total_len += len(t) + 1

        # Clean hashtags without hardcoded #YouTubeAutomation or #Tutorial unless tech category
        cat_clean = re.sub(r'[^\u0900-\u097FA-Za-z0-9]', '', category or '')
        topic_slug = "".join([w.capitalize() if w.isascii() else w for w in words[:3]])
        hashtags = [
            f"#{topic_slug}" if topic_slug else f"#{re.sub(r'[^A-Za-z0-9]', '', clean_topic)[:25] or 'YouTube'}",
        ]
        if cat_clean:
            hashtags.append(f"#{cat_clean}")
        if is_hi:
            hashtags.extend(["#HindiKnowledge", "#YouTubeIndia", "#Shorts"])
        else:
            hashtags.extend(["#Explained", "#YouTube"])

        unique_hashtags: List[str] = []
        for h in hashtags:
            if len(h) > 1 and h.lower() not in [x.lower() for x in unique_hashtags]:
                unique_hashtags.append(h)

        return final_tags, unique_hashtags[:5]
