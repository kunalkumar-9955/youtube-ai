from typing import List, Dict, Tuple
import re

class TagsHashtagsGenerator:
    """
    Generates structured, non-spammy YouTube tags and hashtags:
    - Primary keywords (exact match)
    - Secondary keywords (contextual modifiers)
    - Long-tail phrases (viewer search intent)
    - Clean hashtags (up to 5-8 max)
    Guarantees no keyword stuffing or spam repetition.
    """

    STOP_WORDS = {
        'the', 'a', 'an', 'and', 'or', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by',
        'is', 'are', 'was', 'were', 'it', 'this', 'that', 'from', 'as', 'into', 'about'
    }

    def generate_tags_and_hashtags(
        self,
        topic: str,
        script_text: str = "",
        category: str = "Technology",
        max_tags: int = 15
    ) -> Tuple[List[str], List[str]]:
        clean_topic = topic.strip()
        words = [w.lower() for w in re.findall(r'\b[A-Za-z0-9_-]+\b', clean_topic) if w.lower() not in self.STOP_WORDS]
        
        tags = []
        # 1. Primary tags (Exact topic and base terms)
        tags.append(clean_topic)
        if len(words) > 1:
            tags.append(" ".join(words))

        # 2. Secondary tags (Common intent modifiers)
        modifiers = ["Tutorial", "Guide", "Explained", "Architecture", "Best Practices", "2026"]
        for mod in modifiers:
            tag = f"{clean_topic} {mod}"
            if tag not in tags:
                tags.append(tag)

        # 3. Category & Long-tail terms from script
        if category and category not in tags:
            tags.append(category)

        script_words = [w.lower() for w in re.findall(r'\b[A-Za-z0-9_-]+\b', script_text[:1000]) if w.lower() not in self.STOP_WORDS]
        for sw in set(script_words):
            if len(sw) > 4 and sw not in [t.lower() for t in tags] and len(tags) < max_tags:
                tags.append(sw.capitalize())

        # Ensure total character count under YouTube 500 char limit
        final_tags = []
        total_len = 0
        for t in tags[:max_tags]:
            if total_len + len(t) + 1 <= 480:
                final_tags.append(t)
                total_len += len(t) + 1

        # 4. Hashtags generation (Clean, camelCase or unspaced, max 5)
        raw_slug = "".join([w.capitalize() for w in words])
        hashtags = [
            f"#{raw_slug}" if raw_slug else f"#{clean_topic.replace(' ', '')}",
            f"#{category.replace(' ', '')}" if category else "#YouTube",
            "#Tutorial",
            "#TechGuide",
            "#TubePilotAI"
        ]
        # Deduplicate while preserving order
        unique_hashtags = []
        for h in hashtags:
            if h.lower() not in [x.lower() for x in unique_hashtags]:
                unique_hashtags.append(h)

        return final_tags, unique_hashtags[:5]

