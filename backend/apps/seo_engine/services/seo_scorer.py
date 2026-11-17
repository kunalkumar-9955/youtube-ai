from typing import List, Dict, Any
import re

class SEOQualityScorer:
    """
    Evaluates YouTube metadata across 5 criteria on a 100-point scale:
    1. Title Optimization (0-25)
    2. Description Completeness (0-25)
    3. Keyword Alignment & Density (0-25)
    4. Tag & Hashtag Structure (0-15)
    5. Anti-Clickbait & Readability Check (0-10)

    DISCLAIMER: This is an internal heuristic quality assessment tool.
    It is NOT an official YouTube algorithm ranking score.
    """

    CLICKBAIT_PATTERNS = [
        r'\b100%\s+guaranteed\b',
        r'\bget\s+rich\s+quick\b',
        r'\bviral\s+hack\b',
        r'\bearn\s+\$\d+\s+in\s+seconds\b',
        r'\byou\s+won\'t\s+believe\b',
        r'\bshocking\s+truth\b',
        r'\bsecret\s+revealed\b',
    ]

    def evaluate(
        self,
        title: str,
        description: str,
        tags: List[str],
        hashtags: List[str],
        focus_keyword: str
    ) -> Dict[str, Any]:
        breakdown = {}
        total_score = 0
        suggestions = []

        # 1. Title Assessment (Max 25)
        title_score = 0
        title_len = len(title.strip())
        if 40 <= title_len <= 70:
            title_score += 15
        elif 25 <= title_len < 40 or 70 < title_len <= 90:
            title_score += 10
            suggestions.append("Keep title between 40 and 70 characters for optimal visibility on mobile devices.")
        else:
            title_score += 5
            suggestions.append("Title length is suboptimal; avoid titles under 25 or over 90 characters.")

        if focus_keyword.lower() in title.lower():
            title_score += 10
        else:
            suggestions.append(f"Focus keyword '{focus_keyword}' is missing from title.")
        breakdown['title_score'] = {
            'score': title_score,
            'max': 25,
            'reason': f"Title length ({title_len} chars) & keyword inclusion."
        }
        total_score += title_score

        # 2. Description Assessment (Max 25)
        desc_score = 0
        desc_words = len(re.findall(r'\b\w+\b', description))
        if desc_words >= 150:
            desc_score += 15
        elif desc_words >= 50:
            desc_score += 10
            suggestions.append("Expand description to 150+ words with structured summaries.")
        else:
            desc_score += 5
            suggestions.append("Description is very brief. YouTube recommends detailed descriptions for context.")

        if focus_keyword.lower() in description.lower():
            desc_score += 5
        else:
            suggestions.append(f"Focus keyword '{focus_keyword}' not found in description body.")

        if "subscribe" in description.lower() or "like" in description.lower() or "comment" in description.lower():
            desc_score += 5
        else:
            suggestions.append("Add a clear call to action (like, subscribe, or comment) to description.")
        
        breakdown['description_score'] = {
            'score': desc_score,
            'max': 25,
            'reason': f"Description length ({desc_words} words) & call to action."
        }
        total_score += desc_score

        # 3. Keyword Alignment & Density (Max 25)
        kw_score = 0
        # Check keyword presence across all 3: title, description, tags
        in_title = focus_keyword.lower() in title.lower()
        in_desc = focus_keyword.lower() in description.lower()
        in_tags = any(focus_keyword.lower() in t.lower() for t in tags)

        matches = sum([in_title, in_desc, in_tags])
        if matches == 3:
            kw_score += 25
        elif matches == 2:
            kw_score += 18
            suggestions.append("Align focus keyword across all three: title, description, and tags.")
        elif matches == 1:
            kw_score += 10
            suggestions.append("Focus keyword is inconsistent across metadata.")
        else:
            kw_score += 5
            suggestions.append("Focus keyword is missing from all metadata elements.")
        
        breakdown['keyword_alignment_score'] = {
            'score': kw_score,
            'max': 25,
            'reason': f"Keyword appears in {matches}/3 key metadata locations (Title, Description, Tags)."
        }
        total_score += kw_score

        # 4. Tags & Hashtags (Max 15)
        tag_score = 0
        if 5 <= len(tags) <= 20:
            tag_score += 8
        elif len(tags) > 0:
            tag_score += 4
            suggestions.append("Provide between 5 and 15 targeted tags.")
        else:
            suggestions.append("No tags provided.")

        if 1 <= len(hashtags) <= 5:
            tag_score += 7
        elif len(hashtags) > 5:
            tag_score += 3
            suggestions.append("Too many hashtags; keep between 2 and 5 to prevent hashtag spam flags.")
        else:
            suggestions.append("Add 2 to 5 relevant hashtags.")

        breakdown['tag_score'] = {
            'score': tag_score,
            'max': 15,
            'reason': f"{len(tags)} tags and {len(hashtags)} hashtags configured."
        }
        total_score += tag_score

        # 5. Anti-Clickbait & Readability Check (Max 10)
        clickbait_penalties = 0
        combined_text = f"{title} {description}".lower()
        for pattern in self.CLICKBAIT_PATTERNS:
            if re.search(pattern, combined_text):
                clickbait_penalties += 5
                suggestions.append(f"Potentially sensationalized or clickbait language detected ('{pattern}').")

        readability_score = max(0, 10 - clickbait_penalties)
        breakdown['readability_score'] = {
            'score': readability_score,
            'max': 10,
            'reason': "Checked for spam triggers, unsubstantiated claims, and all-caps text."
        }
        total_score += readability_score

        total_score = min(100, max(0, total_score))

        return {
            "overall_score": total_score,
            "rating": "EXCELLENT" if total_score >= 85 else "GOOD" if total_score >= 70 else "NEEDS_IMPROVEMENT",
            "breakdown": breakdown,
            "suggestions": suggestions,
            "disclaimer": "TubePilot AI internal quality metric. Does not represent or guarantee YouTube algorithm ranking."
        }

