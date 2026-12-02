import re
from typing import Any, Dict, List, Optional, Set, Tuple
from PIL import Image, ImageFilter, ImageStat


CATEGORIES = (
    'DEVOTIONAL_MYTHOLOGY',
    'SCIENCE_SPACE',
    'TECHNOLOGY',
    'HISTORY_GEOGRAPHY',
    'BUSINESS_FINANCE',
    'EDUCATION',
    'NEWS_CURRENT_AFFAIRS',
    'LIFESTYLE_TRAVEL_NATURE',
)

WATERMARK_KEYWORDS = (
    'shutterstock', 'gettyimages', 'getty', 'istockphoto', 'alamy',
    'dreamstime', '123rf', 'depositphotos', 'vecteezy', 'watermark',
    'stockphoto', 'adobe stock', 'pond5', 'agefotostock',
)

CATEGORY_RULES: Dict[str, Dict[str, Any]] = {
    'DEVOTIONAL_MYTHOLOGY': {
        'keywords': (
            'शिव', 'महादेव', 'कृष्ण', 'राम', 'रामायण', 'महाभारत', 'हनुमान', 'गणेश',
            'दुर्गा', 'लक्ष्मी', 'सनातन', 'पौराणिक', 'मंदिर', 'भक्ति', 'पुराण', 'वेद',
            'shiva', 'krishna', 'rama', 'hanuman', 'ganesha', 'hindu', 'temple',
            'mythology', 'purana', 'vedic', 'devotional', 'bhakti',
        ),
        'preferred_medium': 'ARTWORK_OR_SCULPTURE',
        'preferred_sources': ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('temple', 'sculpture', 'statue', 'painting', 'bronze', 'stone', 'india', 'sanctum', 'fresco', 'murti', 'deity'),
        'negative_hints': ('cartoon meme', 'advertisement', 'chart', 'screenshot', 'logo', 'diagram', 'modern skyscraper'),
        'accuracy_rule': 'Respectful culturally accurate depiction with verified deity/symbol objects; avoid unrelated religious art or commercial logos.',
    },
    'SCIENCE_SPACE': {
        'keywords': (
            'space', 'nasa', 'mars', 'moon', 'black hole', 'galaxy', 'quantum', 'physics',
            'biology', 'photosynthesis', 'chloroplast', 'cell', 'dna', 'chemistry',
            'planet', 'telescope', 'climate', 'neuroscience', 'vaccine', 'atom', 'star',
            'अंतरिक्ष', 'विज्ञान', 'ग्रह', 'मंगल', 'तारे', 'ब्लैक होल', 'प्रकाश संश्लेषण', 'कोशिका',
        ),
        'preferred_medium': 'SCIENTIFIC_OR_SPACE_PHOTO',
        'preferred_sources': ('NASA_IMAGES', 'WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('nasa', 'nebula', 'telescope', 'microscope', 'diagram', 'cell', 'planet', 'observatory', 'hubble', 'jwst', 'leaf', 'laboratory'),
        'negative_hints': ('astrology', 'zodiac', 'horoscope', 'mythology', 'fantasy art', 'tarot', 'sci-fi movie poster'),
        'accuracy_rule': 'Scientifically accurate photographs, observatory imagery, or labeled diagrams; never misrepresent fantasy/astrology art as science.',
    },
    'TECHNOLOGY': {
        'keywords': (
            'ai', 'artificial intelligence', 'machine learning', 'neural network', 'python',
            'software', 'programming', 'code', 'server', 'cloud', 'database', 'cpu', 'gpu',
            'semiconductor', 'cybersecurity', 'blockchain', 'robotics', 'nextjs', 'django',
            'तकनीक', 'कंप्यूटर', 'सॉफ्टवेयर', 'रोबोट', 'एआई', 'इंटरनेट', 'कोडिंग',
        ),
        'preferred_medium': 'TECHNICAL_DIAGRAM_OR_HARDWARE',
        'preferred_sources': ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('microchip', 'processor', 'server', 'circuit', 'robot', 'datacenter', 'computer', 'architecture', 'terminal', 'wafer', 'fiber'),
        'negative_hints': ('handshake', 'smiling businesspeople', 'ancient', 'temple', 'clipart icon'),
        'accuracy_rule': 'Real hardware, datacenter infrastructure, robotics, or technical architecture diagrams; avoid generic corporate stock poses.',
    },
    'HISTORY_GEOGRAPHY': {
        'keywords': (
            'history', 'empire', 'ancient', 'civilization', 'indus', 'harappa', 'mughal',
            'ashoka', 'maurya', 'roman', 'egypt', 'pyramids', 'world war', 'independence',
            'taj mahal', 'fort', 'archaeology', 'dynasty', 'revolution', 'geography',
            'इतिहास', 'सभ्यता', 'सिंधु घाटी', 'हड़प्पा', 'मौर्य', 'अशोक', 'मुगल', 'किला', 'प्राचीन',
        ),
        'preferred_medium': 'HISTORICAL_ARTIFACT_OR_PAINTING',
        'preferred_sources': ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('museum', 'artifact', 'ruins', 'excavation', 'inscription', 'manuscript', 'monument', 'historical', 'century', 'archival', 'map'),
        'negative_hints': ('3d sci-fi', 'neon', 'smartphone', 'anime', 'modern billboard'),
        'accuracy_rule': 'Period-appropriate archival photographs, museum artifacts, monuments, or paintings; avoid modern anachronisms.',
    },
    'BUSINESS_FINANCE': {
        'keywords': (
            'business', 'finance', 'stock', 'market', 'economy', 'startup', 'investment',
            'inflation', 'gdp', 'banking', 'trade', 'commerce', 'entrepreneur',
            'व्यापार', 'बाजार', 'अर्थव्यवस्था', 'निवेश', 'बैंक', 'स्टार्टअप',
        ),
        'preferred_medium': 'PHOTOGRAPH',
        'preferred_sources': ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('stock exchange', 'financial', 'currency', 'trading floor', 'port cargo', 'bank', 'skyline', 'reserve'),
        'negative_hints': ('cartoon bag of money', 'meme', 'blurry flyer'),
        'accuracy_rule': 'Authentic financial districts, currency, exchanges, trade infrastructure, or economic charts.',
    },
    'NEWS_CURRENT_AFFAIRS': {
        'keywords': (
            'news', 'election', 'policy', 'parliament', 'summit', 'diplomacy', 'un ',
            'regulation', 'treaty', 'government', 'energy transition', 'geopolitics',
            'समाचार', 'नीति', 'संसद', 'सरकार', 'विश्व',
        ),
        'preferred_medium': 'PHOTOGRAPH',
        'preferred_sources': ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('parliament', 'summit', 'building', 'press', 'solar', 'grid', 'capitol', 'diplomatic'),
        'negative_hints': ('cartoon', 'parody', 'clickbait arrow'),
        'accuracy_rule': 'Authentic civic institutions, public infrastructure, or documentary photography.',
    },
    'LIFESTYLE_TRAVEL_NATURE': {
        'keywords': (
            'nature', 'travel', 'mountain', 'ocean', 'forest', 'wildlife', 'tiger',
            'himalaya', 'national park', 'yoga', 'meditation', 'waterfall', 'river',
            'यात्रा', 'प्रकृति', 'हिमालय', 'पर्वत', 'नदी', 'वन्यजीव', 'योग',
        ),
        'preferred_medium': 'PHOTOGRAPH',
        'preferred_sources': ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('landscape', 'mountain', 'waterfall', 'forest', 'valley', 'wildlife', 'sunrise', 'national park'),
        'negative_hints': ('screenshot', 'text document', 'diagram'),
        'accuracy_rule': 'Authentic outdoor landscapes, wildlife, or serene travel photography.',
    },
    'EDUCATION': {
        'keywords': (
            'how to', 'explained', 'guide', 'tutorial', 'learn', 'education', 'lesson',
            'study', 'university', 'library', 'mathematics', 'geometry',
            'शिक्षा', 'अध्ययन', 'समझें', 'परिचय',
        ),
        'preferred_medium': 'ILLUSTRATION_OR_DIAGRAM',
        'preferred_sources': ('WIKIMEDIA_COMMONS', 'WIKIPEDIA_COMMONS'),
        'positive_hints': ('diagram', 'library', 'laboratory', 'book', 'university', 'illustration', 'model'),
        'negative_hints': ('blurry meme', 'clickbait'),
        'accuracy_rule': 'Clear educational diagrams, real specimens, instruments, or authentic institutional scenes.',
    },
}

# Multilingual domain visual translator for common Hindi / English concepts -> clean descriptive search phrases
BILINGUAL_CONCEPT_MAP: List[Tuple[Tuple[str, ...], List[str]]] = [
    # Hindu devotional (multi-deity & symbols)
    (('तीसरा नेत्र', 'त्रिनेत्र', 'third eye'), ['Head of Shiva third eye', 'Brow Chakra Rajasthan', 'Shiva Ajna']),
    (('नीलकंठ', 'हलाहल', 'मंथन', 'samudra manthan', 'neelkanth'), ['Churning of the ocean Manthan', 'Sagar Manthan painting', 'Samudra Manthan']),
    (('जटाओं', 'गंगा', 'gangadhara', 'ganga'), ['Gangadhara Elephanta', 'Elephanta Gangadhara', 'Shiva Ganga Visarjana']),
    (('त्रिशूल', 'trishul', 'trident'), ['Stone Trishul Pashupatinath', '11th century Trishul Shaivism', 'Trishul Shiva trident']),
    (('डमरू', 'नाद', 'damru', 'damaru'), ['Damaru MET', 'Damaru instrument', 'Nataraja Chola bronze']),
    (('केदारनाथ', 'कैलाश', 'मंदिर', 'सब्सक्राइब', 'kedarnath', 'kailash'), ['Kedarnath Temple', 'Mount Kailash', 'Brihadisvara temple Shiva']),
    (('भगवान शिव', 'महादेव', 'शिव', 'shiva', 'mahadev'), ['Lord Shiva statue Murdeshwar', 'MAHAKAL LOK UJJAIN', 'Standing Shiva Mahadeva Kashmir']),
    (('कृष्ण', 'krishna', 'geeta', 'gita'), ['Krishna sculpture museum India', 'Krishna Kangra painting', 'Dwarka temple']),
    (('राम', 'रामायण', 'rama', 'ramayana', 'ayodhya'), ['Ramayana painting museum', 'Rama bronze sculpture Chola', 'Ayodhya Sarayu river']),
    (('हनुमान', 'hanuman'), ['Hanuman bronze sculpture Chola', 'Panchamukhi Hanuman sculpture', 'Hanuman temple statue']),
    (('गणेश', 'ganesha', 'ganesh'), ['Ganesha stone sculpture India', 'Dancing Ganesha sculpture museum', 'Siddhivinayak Ganesha']),
    # Science & Space
    (('black hole', 'ब्लैक होल', 'event horizon', 'singularity'), ['Event Horizon Telescope M87 black hole', 'Black hole accretion disk NASA', 'Cygnus X-1 NASA']),
    (('james webb', 'jwst', 'telescope', 'दूरबीन'), ['James Webb Space Telescope pillars', 'JWST deep field Carina nebula', 'Hubble Space Telescope orbit']),
    (('mars', 'मंगल ग्रह', 'rover', 'perseverance'), ['Mars Perseverance rover NASA', 'Olympus Mons Mars NASA', 'Gale crater Mars Curiosity']),
    (('photosynthesis', 'प्रकाश संश्लेषण', 'chloroplast', 'chlorophyll', 'पत्ती'), ['Chloroplast diagram plant cell', 'Plant leaf stomata microscopy', 'Chlorophyll green leaf sunlight']),
    (('dna', 'genetics', 'genome', 'chromosome', 'डीएनए'), ['DNA double helix crystal structure', 'DNA chemical structure diagram', 'Molecular biology laboratory']),
    (('solar', 'sun', 'सूर्य', 'galaxy', 'nebula', 'आकाशगंगा'), ['Andromeda Galaxy Messier 31', 'Carina Nebula NASA', 'Solar flare SDO NASA']),
    (('vaccine', 'virus', 'cell', 'microscope', 'कोशिका'), ['Eukaryotic cell diagram biology', 'Electron microscope laboratory', 'Cell mitosis fluorescence microscopy']),
    # Technology
    (('neural network', 'deep learning', 'artificial intelligence', 'ai ', 'llm', 'gpu', 'न्यूरल'), ['Artificial neural network diagram', 'Nvidia GPU circuit board', 'Data center server racks']),
    (('semiconductor', 'microchip', 'processor', 'cpu', 'transistor', 'चिप'), ['Silicon wafer microchip', 'Integrated circuit macro', 'Intel microprocessor die']),
    (('server', 'cloud', 'datacenter', 'kubernetes', 'database', 'सर्वर'), ['Server room rack datacenter', 'Optical fiber cables network', 'Supercomputer cluster']),
    (('python', 'programming', 'software', 'code', 'algorithm', 'कोडिंग'), ['Source code computer monitor', 'Binary matrix digital screen', 'Computer motherboard hardware']),
    (('robot', 'robotics', 'autonomous', 'drone', 'रोबोट'), ['Industrial robotic arm factory', 'Autonomous humanoid robot engineering', 'Electronics laboratory robotics']),
    # History & Geography
    (('indus valley', 'harappa', 'mohenjo', 'सिंधु घाटी', 'हड़प्पा', 'मोहनजोदड़ो'), ['Mohenjo-daro Great Bath ruins', 'Indus Valley seal Pashupati', 'Priest-King Mohenjo-daro sculpture']),
    (('ashoka', 'maurya', 'अशोक', 'मौर्य'), ['Lion Capital of Ashoka Sarnath', 'Ashoka pillar Vaishali', 'Sanchi Stupa ancient India']),
    (('mughal', 'taj mahal', 'akbar', 'ताजमहल', 'मुगल'), ['Taj Mahal Agra sunrise', 'Red Fort Delhi Mughal', 'Fatehpur Sikri Mughal architecture']),
    (('egypt', 'pyramid', 'pharaoh', 'मिस्र', 'पिरामिड'), ['Great Sphinx and Pyramids of Giza', 'Hieroglyphs Karnak temple Egypt', 'Tutankhamun museum artifact']),
    (('roman', 'colosseum', 'rome', 'caesar', 'रोमन'), ['Colosseum Rome amphitheatre', 'Roman Forum ruins Italy', 'Augustus Prima Porta statue']),
    (('world war', 'industrial revolution', 'steam engine', 'औद्योगिक क्रांति'), ['James Watt steam engine', 'Industrial Revolution factory archive', 'Locomotive historical railway']),
    # Business, Travel, Education
    (('stock', 'finance', 'market', 'economy', 'शेयर बाजार', 'निवेश'), ['Bombay Stock Exchange building Mumbai', 'New York Stock Exchange trading floor', 'Gold bullion bank vault']),
    (('himalaya', 'everest', 'glacier', 'हिमालय', 'पर्वत'), ['Himalayas snow peaks dawn', 'Pangong Tso Ladakh Himalaya', 'Valley of Flowers Uttarakhand']),
    (('tiger', 'wildlife', 'forest', 'बाघ', 'जंगल'), ['Bengal tiger Ranthambore India', 'Western Ghats rainforest India', 'Kaziranga Indian rhinoceros']),
]

STOP_TOKENS = {
    'the', 'and', 'for', 'with', 'from', 'into', 'about', 'that', 'this', 'what',
    'when', 'where', 'which', 'their', 'there', 'have', 'been', 'will', 'how',
    'why', 'top', 'best', 'secret', 'secrets', 'facts', 'real', 'true', 'behind',
    'scene', 'point', 'title', 'slate', 'visual', 'cue', 'b-roll', 'diagram',
    'card', 'illustrating', 'editorial', 'motion', 'summary', 'clean', 'subscribe',
    'overlay', 'outro', 'intro', 'voiceover', 'youtube', 'shorts', 'video',
    'से', 'जुड़ी', 'जुड़े', 'और', 'उनके', 'का', 'के', 'की', 'में', 'पर', 'को', 'एक',
    'है', 'हैं', 'अर्थ', 'रहस्यमयी', 'पौराणिक', 'मान्यताएँ', 'मान्यताएं', 'जानते',
    'क्या', 'आप', 'लाइक', 'करें', 'चैनल', 'सब्सक्राइब', 'बिंदु', 'चित्रण', 'शीर्षक',
}


def classify_content_category(topic_title: str, context_text: str = '') -> str:
    """Automatically determines content category from topic and narration context."""
    combined = f"{topic_title} {context_text}".lower()
    scores: Dict[str, int] = {}
    for cat, cfg in CATEGORY_RULES.items():
        score = sum(1 for kw in cfg['keywords'] if kw in combined)
        if score > 0:
            scores[cat] = score
    if not scores:
        return 'EDUCATION'
    # Deterministic priority order on ties
    return max(CATEGORIES, key=lambda c: scores.get(c, 0))


PROMPT_FILLER_TOKENS = {
    'detailed', 'detail', 'high', 'quality', 'artwork', 'artistic', 'clearly',
    'visible', 'beautiful', 'majestic', 'atmosphere', 'atmospheric', 'traditional',
    'holding', 'hand', 'hands', 'foreground', 'background', 'close', 'closeup',
    'close-up', 'very', 'ultra', 'realistic', 'photorealistic', 'cinematic',
    'dramatic', 'stunning', 'epic', 'vibrant', 'bright', 'dark', 'moody',
    '4k', '8k', 'hd', 'uhd', 'shot', 'view', 'style', 'look', 'render',
    'three-pronged', 'three', 'pronged', 'indian', 'hindu', 'devotional',
    'lord', 'god', 'spiritual', 'sacred', 'ancient', 'calm', 'respectful',
    'cultural', 'representing', 'isolated', 'exterior', 'empty', 'photograph',
}


def distill_search_queries(raw_query: str, max_variants: int = 5) -> Dict[str, Any]:
    """
    Converts verbose natural-language or prompt-style custom queries into concise
    multi-provider searchable keyword combinations and negative filter constraints.
    Raises ValueError('INVALID_CUSTOM_QUERY: ...') on empty/non-searchable inputs.
    """
    text = re.sub(r'\s+', ' ', str(raw_query or '')).strip()
    if not text or len(re.findall(r'[a-zA-Z0-9\u0900-\u097f]{2,}', text)) == 0:
        raise ValueError("INVALID_CUSTOM_QUERY: Custom search query must contain searchable words or entity names.")

    low = text.lower()
    negative_hints: List[str] = []
    # Extract "no <term>" / "without <term>" exclusions cleanly so they do not break keyword AND searches
    neg_matches = re.findall(r'\b(?:no|without)\s+([a-z0-9\-\s]{2,32}?)(?:,|;|\.|$)', low)
    cleaned_for_terms = re.sub(r'\b(?:no|without)\s+[a-z0-9\-\s]{2,32}(?=,|;|\.|$)', ' ', text, flags=re.IGNORECASE)
    for phrase in neg_matches:
        for tok in re.findall(r'[a-zA-Z0-9]{3,}', phrase):
            if tok not in ('foreground', 'background'):
                negative_hints.append(tok)
                if tok in ('people', 'crowd', 'person'):
                    negative_hints.extend([
                        'crowd', 'crowds', 'selfie', 'group', 'tourist', 'tourists',
                        'devotee', 'devotees', 'pilgrim', 'pilgrims', 'visitors',
                    ])

    all_tokens = re.findall(r'[a-zA-Z0-9\u0900-\u097f][a-zA-Z0-9\u0900-\u097f\-]{1,}', cleaned_for_terms)
    core_tokens: List[str] = []
    seen_core: Set[str] = set()
    secondary_tokens: List[str] = []
    for tok in all_tokens:
        tl = tok.lower()
        if tl in STOP_TOKENS or tl in seen_core or tok.isdigit():
            continue
        if tl in PROMPT_FILLER_TOKENS:
            secondary_tokens.append(tok)
            continue
        seen_core.add(tl)
        core_tokens.append(tok)

    if not core_tokens:
        core_tokens = [t for t in all_tokens if t.lower() not in STOP_TOKENS][:4]
    if not core_tokens:
        raise ValueError("INVALID_CUSTOM_QUERY: Custom search query contains no descriptive visual subjects.")

    # De-emphasize generic words after concrete subjects
    generic_noun_tail = {'view', 'temple', 'drum', 'art', 'photo', 'picture', 'image', 'mountain', 'mountains', 'sunrise'}
    primary_subjects = [t for t in core_tokens if t.lower() not in generic_noun_tail]
    context_nouns = [t for t in core_tokens if t.lower() in generic_noun_tail]
    ordered = primary_subjects + context_nouns

    variants: List[str] = []
    seen_v: Set[str] = set()

    def _add_variant(v: str) -> None:
        vn = re.sub(r'\s+', ' ', v).strip()
        if vn and vn.lower() not in seen_v:
            seen_v.add(vn.lower())
            variants.append(vn)

    # 1. Exact short query if already compact (<= 4 meaningful words)
    if len(core_tokens) <= 4 and len(all_tokens) <= 5:
        _add_variant(" ".join(core_tokens))

    # 2. Top 3 distinct concrete terms
    if len(ordered) >= 3:
        _add_variant(" ".join(ordered[:3]))
    # 3. Top 2 distinct concrete terms + key context (e.g. "Kedarnath temple", "damaru drum", "trishul Shiva")
    if len(ordered) >= 2:
        _add_variant(" ".join(ordered[:2]))
    # 4. Pairings of primary subject with context terms (sunrise, Himalaya, etc.)
    if primary_subjects and context_nouns:
        _add_variant(f"{primary_subjects[0]} {context_nouns[0]}")
        if len(context_nouns) > 1:
            _add_variant(f"{primary_subjects[0]} {context_nouns[-1]}")
    # 5. Bilingual/domain concepts matched inside custom query (preserving focus!)
    for triggers, mapped in BILINGUAL_CONCEPT_MAP:
        if any(re.search(rf'(?:^|\W){re.escape(tr)}(?:$|\W)', low) for tr in triggers):
            for mq in mapped:
                _add_variant(mq)
    # 6. Broad single anchor term fallback (ONLY when >= 4 chars specific entity)
    if primary_subjects and len(primary_subjects[0]) >= 5:
        anchor = primary_subjects[0]
        if anchor.lower() not in ('shiva', 'india', 'indian', 'hindu'):
            _add_variant(f"{anchor} {'India' if any(t.lower() in ('hindu', 'indian', 'shiva', 'trishul', 'damaru', 'kedarnath') for t in all_tokens) else ''}")
            _add_variant(anchor)

    return {
        'sanitized_query': text,
        'queries': variants[:max_variants],
        'core_tokens': [t.lower() for t in ordered],
        'negative_hints': list(dict.fromkeys(negative_hints)),
    }


def _extract_ascii_keywords(text: str) -> List[str]:
    words = re.findall(r'[a-zA-Z0-9][a-zA-Z0-9\-]{2,}', text or '')
    out: List[str] = []
    seen: Set[str] = set()
    for w in words:
        wl = w.lower()
        if wl not in STOP_TOKENS and not wl.isdigit() and wl not in seen:
            seen.add(wl)
            out.append(w)
    return out


def analyze_scene_visual_intent(
    topic_title: str,
    scene: Dict[str, Any],
    category: Optional[str] = None,
    scene_number: int = 1,
    total_scenes: int = 1,
    custom_query: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Performs intelligent scene-level visual analysis across all topic domains.
    Produces distinct search queries, accuracy constraints, and target framing per scene.
    When custom_query is supplied, distills it into searchable queries & prioritizes
    its core subjects cleanly over default scene cues.
    """
    visual_cue = str(scene.get('visual_cue') or '').strip()
    visual_prompt = str(scene.get('visual_generation_prompt') or '').strip()
    narration = str(scene.get('narration') or scene.get('audio_narration') or '').strip()

    resolved_category = category or classify_content_category(topic_title, f"{narration} {visual_cue} {custom_query or ''}")
    cat_cfg = CATEGORY_RULES.get(resolved_category, CATEGORY_RULES['EDUCATION'])

    # Prioritize scene-specific text FIRST so every scene gets distinct queries
    scene_text = f"{visual_cue} {narration} {visual_prompt}".strip()
    scene_lower = scene_text.lower()
    topic_lower = (topic_title or '').lower()

    queries: List[str] = []
    entity_tokens: List[str] = []
    custom_tokens: List[str] = []
    custom_negative_hints: List[str] = []

    if custom_query is not None and custom_query.strip():
        distilled = distill_search_queries(custom_query.strip(), max_variants=6)
        queries.extend(distilled['queries'])
        custom_tokens = distilled['core_tokens']
        custom_negative_hints = distilled['negative_hints']
        entity_tokens.extend(custom_tokens)

    # 1. Match scene-specific concepts first (before falling back to broad topic concepts)
    for triggers, mapped_queries in BILINGUAL_CONCEPT_MAP:
        if any(t in scene_lower for t in triggers):
            # Vary offset by scene_number when multiple scenes hit broad concept
            for idx in range(len(mapped_queries)):
                q = mapped_queries[(idx + (scene_number - 1)) % len(mapped_queries)]
                if q not in queries:
                    queries.append(q)
            entity_tokens.extend(t for t in triggers if len(t) >= 3)

    # 2. Extract distinct scene-level English noun/concept tokens
    scene_ascii = _extract_ascii_keywords(f"{visual_cue} {narration}")
    topic_ascii = _extract_ascii_keywords(topic_title)
    if scene_ascii:
        # Combine top 2 topic terms (if different) with top 3 scene terms for sharp specificity
        distinct_scene = [w for w in scene_ascii if w.lower() not in {t.lower() for t in topic_ascii[:2]}]
        if distinct_scene:
            q_combo = " ".join((topic_ascii[:1] + distinct_scene[:3]))
            queries.append(q_combo)
        queries.append(" ".join(scene_ascii[:4]))
        entity_tokens.extend(scene_ascii[:5])

    # 3. Topic-level concept fallback if scene itself was minimal (e.g., outro/intro)
    if len(queries) < 2:
        for triggers, mapped_queries in BILINGUAL_CONCEPT_MAP:
            if any(t in topic_lower for t in triggers):
                rotated = mapped_queries[(scene_number - 1) % len(mapped_queries)]
                if rotated not in queries:
                    queries.append(rotated)
        if topic_ascii:
            queries.append(" ".join(topic_ascii[:3]))
        entity_tokens.extend(topic_ascii[:4])

    # 4. Category-context suffix variant as an alternate search fallback
    if topic_ascii and resolved_category in ('SCIENCE_SPACE', 'HISTORY_GEOGRAPHY', 'TECHNOLOGY'):
        cat_hint = {
            'SCIENCE_SPACE': 'diagram NASA',
            'HISTORY_GEOGRAPHY': 'museum historical artifact',
            'TECHNOLOGY': 'hardware architecture',
        }[resolved_category]
        queries.append(f"{' '.join(scene_ascii[:2] or topic_ascii[:2])} {cat_hint}")

    # Deduplicate preserving order
    dedup_queries: List[str] = []
    seen_q: Set[str] = set()
    for q in queries:
        qn = re.sub(r'\s+', ' ', q).strip()
        if qn and qn.lower() not in seen_q:
            seen_q.add(qn.lower())
            dedup_queries.append(qn)

    return {
        'category': resolved_category,
        'scene_number': scene_number,
        'total_scenes': total_scenes,
        'preferred_medium': cat_cfg['preferred_medium'],
        'preferred_sources': cat_cfg['preferred_sources'],
        'accuracy_rule': cat_cfg['accuracy_rule'],
        'positive_hints': list(cat_cfg['positive_hints']),
        'negative_hints': list(dict.fromkeys(list(cat_cfg['negative_hints']) + custom_negative_hints)),
        'custom_negative_hints': custom_negative_hints,
        'custom_tokens': custom_tokens,
        'primary_query': dedup_queries[0] if dedup_queries else topic_title[:60],
        'queries': dedup_queries[:8],
        'entity_tokens': list(dict.fromkeys([e.lower() for e in entity_tokens if len(e) >= 2])),
    }


def compute_image_metrics(image_path: str) -> Dict[str, Any]:
    """
    Analyzes actual decoded image pixels:
    - Edge sharpness score via Laplacian/edge magnitude
    - Tonal contrast stddev
    - Aspect ratio
    - 64-bit perceptual average hash (ahash) for duplicate scene detection
    """
    with Image.open(image_path) as im:
        im.verify()
    with Image.open(image_path) as im2:
        rgb = im2.convert("RGB")
        w, h = rgb.size
        rgb_stat = ImageStat.Stat(rgb)
        contrast_std = sum(rgb_stat.stddev) / 3.0

        # Compute edge sharpness on normalized 256px working copy so comparisons are scale-fair
        work = rgb.resize((256, 256), Image.Resampling.BILINEAR).convert("L")
        edges = work.filter(ImageFilter.FIND_EDGES)
        edge_mean = ImageStat.Stat(edges).mean[0]

        # 8x8 perceptual average hash
        small = rgb.resize((8, 8), Image.Resampling.BILINEAR).convert("L")
        pixels = list(small.get_flattened_data() if hasattr(small, 'get_flattened_data') else small.getdata())
        avg_px = sum(pixels) / float(len(pixels))
        bits = "".join('1' if p >= avg_px else '0' for p in pixels)
        ahash = f"{int(bits, 2):016x}"

    return {
        'width': w,
        'height': h,
        'aspect_ratio': round(w / float(h), 3) if h > 0 else 1.0,
        'contrast_stddev': round(contrast_std, 2),
        'edge_sharpness': round(edge_mean, 2),
        'ahash': ahash,
    }


def hamming_distance_hex(h1: str, h2: str) -> int:
    if not h1 or not h2 or len(h1) != len(h2):
        return 64
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def score_visual_candidate(
    candidate: Dict[str, Any],
    intent: Dict[str, Any],
    metrics: Optional[Dict[str, Any]] = None,
    format_type: str = 'SHORTS',
) -> Dict[str, Any]:
    """
    100-point weighted ranking rubric:
    - Scene relevance: 30% (30 pts)
    - Visual quality: 20% (20 pts)
    - Subject accuracy: 20% (20 pts)
    - Composition & aesthetics: 15% (15 pts)
    - Resolution & clarity: 10% (10 pts)
    - License suitability: 5% (5 pts)
    """
    title_str = (candidate.get('commons_title') or candidate.get('title') or '').lower()
    desc_str = (candidate.get('description') or '').lower()
    query_str = (candidate.get('query') or '').lower()
    url_str = (candidate.get('source_url') or '').lower()
    # Evaluate subject truth against ACTUAL asset title/description/URL (never let query_str mask off-subject hits)
    asset_text = f"{title_str} {desc_str} {url_str}"
    meta_blob = f"{title_str} {desc_str}"

    # Reject watermarks immediately with zero score
    if any(wm in f"{asset_text} {query_str}" for wm in WATERMARK_KEYWORDS):
        return {'total_score': 0.0, 'rejected_reason': 'WATERMARK_DETECTED', 'breakdown': {}}

    # Strictly enforce user negative constraints ("no people", "without watermark/crowd") against actual asset text
    custom_neg_hints = intent.get('custom_negative_hints') or []
    if custom_neg_hints and any(re.search(rf'\b{re.escape(nh)}\b', asset_text.replace('_', ' ')) for nh in custom_neg_hints):
        return {'total_score': 0.0, 'rejected_reason': 'NEGATIVE_CONSTRAINT_VIOLATED', 'breakdown': {}}

    # 1. Scene relevance (max 30.0) - scored strictly against asset title/description/filename
    q_tokens = [t for t in re.findall(r'[a-zA-Z0-9\u0900-\u097f]{3,}', query_str) if t not in STOP_TOKENS]
    entity_tokens = intent.get('entity_tokens') or []
    custom_tokens = intent.get('custom_tokens') or []
    asset_match_blob = asset_text.replace('_', ' ').replace('-', ' ')
    if custom_tokens:
        custom_hits = sum(1 for tok in custom_tokens[:6] if tok in asset_match_blob)
        rel_ratio = min(custom_hits / max(min(len(custom_tokens), 3), 1), 1.0)
        query_rank_bonus = 0.18 if (candidate.get('query_index', 0) == 0 and custom_hits > 0) else (0.08 if custom_hits > 0 else 0.0)
        relevance_score = round(min(30.0, (rel_ratio * 0.82 + query_rank_bonus) * 30.0), 2)
    else:
        all_target_tokens = list(dict.fromkeys(q_tokens + entity_tokens))
        if all_target_tokens:
            hits = sum(1 for tok in all_target_tokens if tok in asset_match_blob)
            rel_ratio = min(hits / max(min(len(q_tokens), 4), 1), 1.0)
            query_rank_bonus = 0.25 if candidate.get('query_index', 0) == 0 else 0.10
            relevance_score = round(min(30.0, (rel_ratio * 0.8 + query_rank_bonus) * 30.0), 2)
        else:
            relevance_score = 18.0

    # 2. Visual quality from actual decoded pixels (max 20.0)
    if metrics:
        std = metrics.get('contrast_stddev', 0.0)
        edge = metrics.get('edge_sharpness', 0.0)
        if std < 8.0:
            return {'total_score': 0.0, 'rejected_reason': 'BLANK_OR_FLAT_IMAGE', 'breakdown': {}}
        std_pts = min(std / 48.0, 1.0) * 10.0
        edge_pts = min(edge / 22.0, 1.0) * 10.0
        quality_score = round(std_pts + edge_pts, 2)
    else:
        quality_score = 13.0

    # 3. Subject accuracy & category compliance (max 20.0)
    accuracy_score = 13.0
    pos_hits = sum(1 for h in intent.get('positive_hints', []) if h in asset_match_blob)
    neg_hits = sum(1 for h in intent.get('negative_hints', []) if h in asset_match_blob)
    accuracy_score += min(pos_hits * 2.5, 7.0)
    accuracy_score -= neg_hits * 6.0
    if custom_tokens:
        # Reward exact subject token hits in asset text; strongly penalize zero core-subject overlap
        key_custom = [t for t in custom_tokens[:3] if len(t) >= 4]
        custom_subject_hits = sum(1 for t in key_custom if t in asset_match_blob)
        if key_custom and custom_subject_hits == 0:
            accuracy_score -= 10.0
        elif custom_subject_hits > 0:
            accuracy_score += min(custom_subject_hits * 2.5, 5.0)

    # Category-specific accuracy rules
    cat = intent.get('category')
    if cat == 'DEVOTIONAL_MYTHOLOGY':
        deity_groups = {
            'shiva': ('shiva', 'mahadev', 'mahadeva', 'nataraja', 'gangadhara', 'neelkanth', 'trishul', 'damaru', 'kedarnath', 'kailash', 'omkareshwar', 'pashupatinath', 'lingam'),
            'krishna': ('krishna', 'govinda', 'vrindavan', 'dwarka', 'radha'),
            'rama': ('rama', 'ramayana', 'ayodhya', 'sita'),
            'hanuman': ('hanuman', 'anjaney'),
            'ganesha': ('ganesha', 'ganesh', 'vinayaka'),
            'kartikeya': ('kartikeya', 'murugan', 'subramanya'),
        }
        target_deities = {d for d, toks in deity_groups.items() if any(t in " ".join(entity_tokens) for t in toks)}
        if target_deities:
            matches_target = any(t in meta_blob for d in target_deities for t in deity_groups[d])
            other_deities = [d for d in deity_groups if d not in target_deities and any(re.search(rf'\b{re.escape(t)}\b', meta_blob) for t in deity_groups[d])]
            if other_deities and not matches_target:
                return {'total_score': 0.0, 'rejected_reason': f'UNRELATED_DEITY_{other_deities[0].upper()}', 'breakdown': {}}
            if matches_target:
                accuracy_score += 4.0

    if cat == 'SCIENCE_SPACE':
        if any(noise in meta_blob for noise in ('students', 'school project', 'classroom', 'toy model', 'science fair')):
            accuracy_score -= 12.0
        if candidate.get('source_name') == 'NASA_IMAGES':
            accuracy_score = max(accuracy_score, 19.0)

    accuracy_score = round(max(0.0, min(20.0, accuracy_score)), 2)

    # 4. Composition & aesthetics (aspect ratio alignment) (max 15.0)
    w = int((metrics or {}).get('width') or candidate.get('width') or 0)
    h = int((metrics or {}).get('height') or candidate.get('height') or 0)
    ratio = (w / float(h)) if h > 0 else 1.0
    is_shorts = format_type.upper() == 'SHORTS'
    if is_shorts:
        if 0.45 <= ratio <= 0.85:
            comp_score = 15.0  # Portrait ideal for 9:16
        elif 0.85 < ratio <= 1.25:
            comp_score = 12.5  # Square crops cleanly
        elif ratio <= 1.6:
            comp_score = 9.0   # Moderate landscape crops cleanly
        else:
            comp_score = 5.0   # Panoramic strips side info
    else:
        if 1.3 <= ratio <= 2.0:
            comp_score = 15.0  # Landscape ideal for 16:9
        elif 0.9 <= ratio < 1.3:
            comp_score = 11.5
        else:
            comp_score = 6.5

    # 5. Resolution & clarity (max 10.0)
    min_dim = min(w, h)
    if min_dim >= 1200:
        res_score = 10.0
    elif min_dim >= 900:
        res_score = 8.5
    elif min_dim >= 700:
        res_score = 7.0
    elif min_dim >= 480:
        res_score = 5.0
    else:
        return {'total_score': 0.0, 'rejected_reason': f'LOW_RESOLUTION_{w}x{h}', 'breakdown': {}}

    # 6. License suitability (max 5.0)
    lic = (candidate.get('license') or '').lower()
    if 'public domain' in lic or 'cc0' in lic or 'pd-' in lic:
        lic_score = 5.0
    elif 'cc by-sa' in lic or 'cc-by-sa' in lic:
        lic_score = 4.2
    elif 'cc by' in lic or 'cc-by' in lic:
        lic_score = 4.6
    else:
        lic_score = 3.5

    total = round(relevance_score + quality_score + accuracy_score + comp_score + res_score + lic_score, 2)
    return {
        'total_score': total,
        'rejected_reason': None,
        'breakdown': {
            'scene_relevance_30': relevance_score,
            'visual_quality_20': quality_score,
            'subject_accuracy_20': accuracy_score,
            'composition_aesthetics_15': comp_score,
            'resolution_clarity_10': res_score,
            'license_suitability_5': lic_score,
        },
    }
