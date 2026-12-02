import re
from typing import Any, Dict, List, Optional, Set, Tuple

from .visual_intelligence import (
    BILINGUAL_CONCEPT_MAP,
    CATEGORY_RULES,
    PROMPT_FILLER_TOKENS,
    STOP_TOKENS,
    classify_content_category,
    distill_search_queries,
)

# General visual concept -> (subject_type, required_entities, forbidden_entities, attributes, setting, focused_queries)
# Works across ALL video categories without hardcoding any single draft.
SEMANTIC_CONCEPT_RULES: List[Dict[str, Any]] = [
    # Artifacts & Musical / Devotional Symbols (require isolated or dominant object, not random deity portrait)
    {
        'triggers': ('डमरू', 'damru', 'damaru'),
        'subject_type': 'OBJECT',
        'primary_subject': 'Traditional hourglass-shaped damaru two-headed drum',
        'required_entities': ('damaru', 'damru', 'waisted drum', 'hourglass drum', 'membranophone'),
        'secondary_subjects': ('shiva', 'hindu', 'musical instrument', 'drum'),
        'forbidden_entities': ('bhairava', 'virabhadra', 'dvarapala', 'durga', 'kali', 'ganesha', 'mahisasuramardini', 'ardhanarishvara', 'parvati riding nandi', 'violin', 'piano', 'trumpet', 'guitar'),
        'attributes': ('hourglass_shape', 'two_drumheads', 'knotted_cords', 'recognizable_object'),
        'setting': 'Museum artifact studio or clearly visible devotional attribute closeup',
        'queries': ('Damaru instrument', 'Damaru MET drum', 'Damaru waisted drum', 'Shiva holding damaru close up'),
    },
    {
        'triggers': ('त्रिशूल', 'trishul', 'trishula', 'trident'),
        'subject_type': 'OBJECT',
        'primary_subject': 'Three-pronged Hindu Trishula trident',
        'required_entities': ('trishul', 'trishula', 'trident', 'three-pronged', 'three pointed'),
        'secondary_subjects': ('shiva', 'shaivism', 'temple', 'bronze', 'metal'),
        'forbidden_entities': ('mosque', 'masjid', 'durga mahisasuramardini', 'dvarapala', 'pillar inscription', 'stone pillar', 'obelisk', 'stele', 'mrigasthali'),
        'attributes': ('three_prongs_visible', 'recognizable_trident_silhouette'),
        'setting': 'Temple courtyard object, metal trident sculpture, or museum artifact',
        'queries': ('The Trident of Shiva', "Shiva's Trishula trident", 'Trishula Hindu trident temple', 'Bronze trishul sculpture'),
    },
    # Specific Deity Iconographies
    {
        'triggers': ('तीसरा नेत्र', 'त्रिनेत्र', 'third eye', 'trinetra', 'ajna'),
        'subject_type': 'DEITY_FORM',
        'primary_subject': "Lord Shiva with third eye on forehead (Trinetra)",
        'required_entities': ('third eye', 'trinetra', 'trilochana', 'ajna', 'forehead', 'yogic insight'),
        'secondary_subjects': ('shiva', 'head of shiva', 'sculpture', 'statue'),
        'forbidden_entities': ('dvarapala', 'entrance guardians', 'trat', 'island', 'women of thailand', 'tourist', 'beach', 'selfie'),
        'attributes': ('forehead_third_eye_visible', 'serene_meditative_face'),
        'setting': 'Museum stone/bronze Shiva head sculpture or traditional painting',
        'queries': ('Head of Shiva third eye', 'Shiva with the third eye Ashmolean', 'Ajna chakra third eye Shiva', 'Shiva forehead eye sculpture'),
    },
    {
        'triggers': ('नीलकंठ', 'हलाहल', 'मंथन', 'samudra manthan', 'neelkanth', 'churning of the ocean'),
        'subject_type': 'EVENT_CONCEPT',
        'primary_subject': 'Samudra Manthan churning of the cosmic ocean and Neelkanth Shiva',
        'required_entities': ('churning of the ocean', 'samudra manthan', 'manthan', 'vasuki', 'neelkanth', 'halahala', 'mount mandara'),
        'secondary_subjects': ('shiva', 'deva', 'asura', 'painting', 'relief'),
        'forbidden_entities': ('modern boat', 'cruise ship', 'beach party', 'selfie'),
        'attributes': ('mythological_churning_scene', 'ocean_serpent_mount_mandara'),
        'setting': 'Classical Indian miniature painting or historic temple relief',
        'queries': ('Churning of the ocean Manthan', 'Samudra Manthan painting museum', 'Vasuki Samudra Manthan relief'),
    },
    {
        'triggers': ('जटाओं', 'गंगा', 'gangadhara', 'ganga descending'),
        'subject_type': 'DEITY_FORM',
        'primary_subject': 'Lord Shiva as Gangadhara receiving River Ganga in matted hair',
        'required_entities': ('gangadhara', 'ganga', 'ganges', 'bhagiratha', 'matted hair'),
        'secondary_subjects': ('shiva', 'elephanta', 'parvati', 'sculpture'),
        'forbidden_entities': ('ardhanarishvara', 'fusione maschile-femminile', 'nataraja', 'bhairava', 'virabhadra', 'modern bridge crowd'),
        'attributes': ('gangadhara_iconography', 'descending_river_motif'),
        'setting': 'Historic cave relief (Elephanta / Aihole / Ellora) or traditional painting',
        'queries': ('Gangadhara sculpture Elephanta Caves', 'Shiva Gangadhara Ravana Phadi Aihole', 'Gangadhara Shiva river Ganga'),
    },
    # Named Landmarks & Historical Monuments
    {
        'triggers': ('केदारनाथ', 'kedarnath'),
        'subject_type': 'MONUMENT',
        'primary_subject': 'Kedarnath Temple stone shikhara exterior in the Himalayas',
        'required_entities': ('kedarnath', 'kedarnath temple'),
        'secondary_subjects': ('temple', 'shrine', 'shikhara', 'himalaya', 'uttarakhand', 'garhwali', 'mountains', 'snow'),
        'forbidden_entities': ('mosque', 'masjid', 'brihadisvara', 'meenakshi', 'taj mahal', 'film maker', 'awards holder', 'rishi nikam', 'pilgrims', 'devotees', 'lots of devotees', 'crowd', 'selfie', 'nearby view', 'way to', 'road journey', 'trek route', 'walkover', 'trail', 'trek', 'hiking', 'trekkers', 'camp'),
        'attributes': ('stone_shikhara_architecture', 'mountain_backdrop', 'temple_main_subject'),
        'setting': 'Kedarnath Himalayan valley exterior view',
        'queries': ('Kedarnath Temple Uttarakhand', 'Kedarnath Temple', 'Kedarnath temple shikhara Uttarakhand', 'Kedarnath Temple in Rainy season'),
    },
    {
        'triggers': ('taj mahal', 'ताजमहल'),
        'subject_type': 'MONUMENT',
        'primary_subject': 'Taj Mahal marble mausoleum in Agra',
        'required_entities': ('taj mahal',),
        'secondary_subjects': ('agra', 'yamuna', 'mausoleum', 'dome', 'minaret'),
        'forbidden_entities': ('selfie', 'tourist closeup', 'plastic model'),
        'attributes': ('white_marble_dome', 'symmetrical_reflection'),
        'setting': 'Agra gardens reflecting pool exterior',
        'queries': ('Taj Mahal Agra sunrise exterior', 'Taj Mahal garden reflection marble'),
    },
    {
        'triggers': ('mohenjo', 'indus valley', 'harappa', 'सिंधु घाटी', 'मोहनजोदड़ो'),
        'subject_type': 'MONUMENT',
        'primary_subject': 'Mohenjo-daro Indus Valley archaeological ruins or Harappan artifact',
        'required_entities': ('mohenjo', 'harappa', 'indus valley', 'indus', 'pashupati'),
        'secondary_subjects': ('great bath', 'excavation', 'brick', 'seal', 'bronze'),
        'forbidden_entities': ('modern skyscraper', 'neon', 'roman colosseum'),
        'attributes': ('baked_brick_ruins_or_museum_artifact',),
        'setting': 'Archaeological excavation site or museum display',
        'queries': ('Mohenjo-daro Great Bath ruins', 'Indus Valley civilization excavation', 'Dancing Girl Mohenjo-daro museum'),
    },
    # Science & Space
    {
        'triggers': ('black hole', 'ब्लैक होल', 'event horizon', 'm87', 'sagittarius a'),
        'subject_type': 'SCIENTIFIC_PHENOMENON',
        'primary_subject': 'Event Horizon Telescope or NASA black hole observation',
        'required_entities': ('black hole', 'event horizon', 'm87', 'sagittarius', 'accretion'),
        'secondary_subjects': ('nasa', 'eht', 'telescope', 'galaxy', 'relativistic'),
        'forbidden_entities': ('astrology', 'horoscope', 'zodiac', 'tarot', 'sci-fi poster'),
        'attributes': ('observatory_scientific_imagery',),
        'setting': 'Astronomical observatory or dark space field',
        'queries': ('Event Horizon Telescope M87 black hole', 'Sagittarius A* EHT black hole', 'Black hole accretion disk NASA'),
    },
    {
        'triggers': ('james webb', 'jwst', 'carina nebula', 'pillars of creation', 'nebula'),
        'subject_type': 'SCIENTIFIC_PHENOMENON',
        'primary_subject': 'James Webb Space Telescope / NASA deep-space nebula observation',
        'required_entities': ('james webb', 'jwst', 'nebula', 'pillars of creation', 'carina', 'hubble'),
        'secondary_subjects': ('nasa', 'esa', 'csa', 'infrared', 'galaxy'),
        'forbidden_entities': ('astrology', 'horoscope', 'toy telescope', 'cartoon'),
        'attributes': ('deep_space_infrared_or_optical_capture',),
        'setting': 'Deep space astronomical frame',
        'queries': ('James Webb Space Telescope Carina Nebula', 'JWST Pillars of Creation', 'NASA Webb deep field'),
    },
    {
        'triggers': ('chloroplast', 'photosynthesis', 'प्रकाश संश्लेषण'),
        'subject_type': 'SCIENTIFIC_PHENOMENON',
        'primary_subject': 'Plant chloroplast micrograph or botanical photosynthesis leaf structure',
        'required_entities': ('chloroplast', 'photosynthesis', 'chlorophyll', 'stomata', 'plant cell'),
        'secondary_subjects': ('leaf', 'cell', 'microscopy', 'biology', 'botany'),
        'forbidden_entities': ('factory smoke', 'cartoon sticker'),
        'attributes': ('scientific_diagram_or_micrograph',),
        'setting': 'Botanical micrograph or labeled scientific textbook diagram',
        'queries': ('Chloroplast plant cell micrograph', 'Photosynthesis diagram scientific', 'Leaf stomata microscopy'),
    },
    # Technology
    {
        'triggers': ('gpu', 'semiconductor', 'microchip', 'silicon wafer', 'microprocessor', 'neural network'),
        'subject_type': 'HARDWARE_SYSTEM',
        'primary_subject': 'Semiconductor silicon wafer, microprocessor die, or GPU server hardware',
        'required_entities': ('silicon wafer', 'microprocessor', 'microchip', 'gpu', 'integrated circuit', 'datacenter', 'server', 'neural network'),
        'secondary_subjects': ('transistor', 'hardware', 'chip', 'circuit', 'computer'),
        'forbidden_entities': ('handshake', 'smiling businesspeople', 'clipart'),
        'attributes': ('clean_hardware_macro_or_architecture_diagram',),
        'setting': 'Cleanroom hardware closeup or technical schematic',
        'queries': ('Silicon wafer semiconductor microchip', 'Microprocessor integrated circuit die', 'Supercomputer GPU datacenter rack'),
    },
    # Finance & Travel & Education
    {
        'triggers': ('stock exchange', 'inflation', 'central bank', 'economy', 'share market', 'शेयर बाजार'),
        'subject_type': 'EVENT_CONCEPT',
        'primary_subject': 'Financial exchange floor, central bank institution, or economic visual',
        'required_entities': ('stock exchange', 'trading floor', 'reserve bank', 'central bank', 'economy', 'financial', 'currency'),
        'secondary_subjects': ('mumbai', 'new york', 'bank', 'building'),
        'forbidden_entities': ('meme', 'cartoon bag', 'casino'),
        'attributes': ('authentic_financial_institution',),
        'setting': 'Stock exchange exterior/floor or economic institutional chart',
        'queries': ('Bombay Stock Exchange building Mumbai', 'New York Stock Exchange trading floor', 'Reserve Bank of India headquarters'),
    },
    {
        'triggers': ('himalaya', 'pangong', 'glacier', 'national park', 'हिमालय', 'ranthambore'),
        'subject_type': 'LANDSCAPE',
        'primary_subject': 'Scenic Himalayan mountain valley, lake, or wildlife reserve',
        'required_entities': ('himalaya', 'mountain', 'glacier', 'pangong', 'valley', 'ranthambore', 'tiger', 'uttarakhand', 'ladakh'),
        'secondary_subjects': ('sunrise', 'snow', 'river', 'nature'),
        'forbidden_entities': ('billboard', 'parking lot crowd', 'screenshot'),
        'attributes': ('expansive_natural_scenery',),
        'setting': 'Outdoor Himalayan or wildlife conservation reserve',
        'queries': ('Himalayas snow mountain peak sunrise', 'Pangong Tso Ladakh Himalaya landscape', 'Bengal tiger Ranthambore National Park'),
    },
    # General Topic / Deity Anchors (lowest specificity priority=1 so specific objects/iconographies always win)
    {
        'triggers': ('भगवान शिव', 'महादेव', 'शिव', 'shiva', 'mahadev'),
        'priority': 1,
        'subject_type': 'DEITY',
        'primary_subject': 'Lord Shiva statue, sculpture, or devotional mural',
        'required_entities': ('shiva', 'mahadev', 'mahadeva', 'nataraja', 'kailash', 'murdeshwar'),
        'secondary_subjects': ('statue', 'sculpture', 'temple', 'murti', 'india'),
        'forbidden_entities': ('mosque', 'masjid', 'durga', 'ganesha', 'selfie', 'people posing'),
        'attributes': ('recognisable_shiva_depiction', 'devotional_composition'),
        'setting': 'Temple statue, stone sculpture, or sacred shrine mural',
        'queries': ('Lord Shiva statue Murdeshwar', 'Shiva sculpture museum India', 'MAHAKAL LOK UJJAIN', 'Standing Shiva Mahadeva Kashmir'),
    },
]

PEOPLE_FORBIDDEN_TOKENS = (
    'people', 'person', 'crowd', 'crowds', 'selfie', 'group', 'tourist', 'tourists',
    'devotee', 'devotees', 'pilgrim', 'pilgrims', 'visitors', 'film maker', 'awards holder',
    'man posing', 'woman posing', 'portrait of artist', 'festival crowd',
    'walkover', 'trekkers', 'hikers',
)


def extract_scene_visual_requirements(
    *,
    topic_title: str,
    scene: Dict[str, Any],
    category: Optional[str] = None,
    custom_query: Optional[str] = None,
    scene_number: int = 1,
    total_scenes: int = 1,
    format_type: str = 'SHORTS',
) -> Dict[str, Any]:
    """
    Universal structured visual requirements extractor.
    Dynamically analyzes narration, visual cues, category, aspect ratio, and any operator
    custom query to produce explicit required subjects/objects, forbidden elements, and
    multi-angle Wikimedia/NASA/Openverse queries BEFORE searching any provider.
    """
    visual_cue = str(scene.get('visual_cue') or '').strip()
    visual_prompt = str(scene.get('visual_generation_prompt') or '').strip()
    narration = str(scene.get('narration') or scene.get('audio_narration') or '').strip()
    custom_raw = str(custom_query or '').strip()

    combined_text = f"{custom_raw} {visual_cue} {narration} {visual_prompt} {topic_title}".strip()
    resolved_category = category or classify_content_category(topic_title, f"{narration} {visual_cue} {custom_raw}")
    cat_cfg = CATEGORY_RULES.get(resolved_category, CATEGORY_RULES['EDUCATION'])

    # Prioritize scene-specific + custom text FIRST before falling back to topic title
    scene_focus_text = f"{custom_raw} {visual_cue} {narration} {visual_prompt}".strip() or topic_title
    scene_low = scene_focus_text.lower()
    topic_low = (topic_title or '').lower()

    matched_rule: Optional[Dict[str, Any]] = None
    best_hits = 0
    for rule in SEMANTIC_CONCEPT_RULES:
        hits = sum(1 for tr in rule['triggers'] if tr in scene_low)
        weighted = hits * int(rule.get('priority', 10))
        if weighted > best_hits:
            best_hits = weighted
            matched_rule = rule
    if not matched_rule and scene_number == 1:
        for rule in SEMANTIC_CONCEPT_RULES:
            if any(tr in topic_low for tr in rule['triggers']):
                matched_rule = rule
                break

    avoid_people = bool(
        re.search(r'\b(?:no|without)\s+(?:foreground\s+)?(?:people|crowd|crowds|person|tourists|pilgrims)\b', f"{custom_raw} {visual_cue}".lower())
        or resolved_category in ('MONUMENT', 'TECHNOLOGY', 'SCIENCE_SPACE')
        or (matched_rule and matched_rule['subject_type'] in ('OBJECT', 'MONUMENT'))
    )

    custom_distilled: Optional[Dict[str, Any]] = None
    if custom_raw:
        custom_distilled = distill_search_queries(custom_raw, max_variants=6)

    forbidden: List[str] = list(cat_cfg.get('negative_hints', []))
    if matched_rule:
        subject_type = matched_rule['subject_type']
        primary_subject = matched_rule['primary_subject']
        required_entities = list(matched_rule['required_entities'])
        secondary_subjects = list(matched_rule['secondary_subjects'])
        forbidden.extend(matched_rule['forbidden_entities'])
        required_attributes = list(matched_rule['attributes'])
        required_setting = matched_rule['setting']
        rule_queries = list(matched_rule['queries'])
    else:
        # Generic dynamic extraction across ANY unseen future topic/category
        subject_type = (
            'SCIENTIFIC_PHENOMENON' if resolved_category == 'SCIENCE_SPACE' else
            'HARDWARE_SYSTEM' if resolved_category == 'TECHNOLOGY' else
            'MONUMENT' if resolved_category == 'HISTORY_GEOGRAPHY' else
            'LANDSCAPE' if resolved_category == 'LIFESTYLE_TRAVEL_NATURE' else
            'DEITY_FORM' if resolved_category == 'DEVOTIONAL_MYTHOLOGY' else
            'EVENT_CONCEPT'
        )
        tokens_pool = (
            custom_distilled['core_tokens']
            if custom_distilled
            else [
                w.lower()
                for w in re.findall(r'[a-zA-Z0-9\u0900-\u097f]{3,}', scene_focus_text)
                if w.lower() not in STOP_TOKENS and w.lower() not in PROMPT_FILLER_TOKENS
            ]
        )
        required_entities = list(dict.fromkeys(tokens_pool[:5])) or [topic_title.lower()[:40]]
        primary_subject = custom_raw[:100] or visual_cue[:100] or topic_title[:100]
        secondary_subjects = list(dict.fromkeys(tokens_pool[5:9]))
        required_attributes = ['primary_subject_clearly_visible', 'authentic_non_generic_subject']
        required_setting = cat_cfg.get('accuracy_rule', 'Category-authentic setting')
        rule_queries = []
        for triggers, mapped in BILINGUAL_CONCEPT_MAP:
            if any(tr in scene_low for tr in triggers):
                rule_queries.extend(mapped)
        if not rule_queries and required_entities:
            rule_queries.append(" ".join(required_entities[:3]))

    # Add foreground-people exclusions cleanly when requested/required
    if custom_distilled and custom_distilled.get('negative_hints'):
        forbidden.extend(custom_distilled['negative_hints'])
    if avoid_people:
        forbidden.extend(PEOPLE_FORBIDDEN_TOKENS)

    # Assemble precise multi-query set (custom queries take precedence cleanly over bare generic defaults)
    queries: List[str] = []
    if rule_queries:
        queries.extend(rule_queries)
    if custom_distilled:
        for q in custom_distilled['queries']:
            if q not in queries:
                queries.insert(0, q) if len(q.split()) <= 4 else queries.append(q)

    # Deduplicate queries & strip bare 1-word generic religious/topic nouns (like "Shiva", "temple", "Hindu")
    banned_generic_queries = {'shiva', 'temple', 'hindu', 'religion', 'science', 'history', 'technology', 'nature', 'india', 'devotional', 'allah', 'god'}
    clean_queries: List[str] = []
    seen_q: Set[str] = set()
    for q in queries:
        qn = re.sub(r'\s+', ' ', q).strip()
        if not qn or qn.lower() in banned_generic_queries:
            continue
        if len(qn.split()) == 1 and qn.lower() in {'museum', 'statue', 'sculpture', 'drum', 'mountain', 'sunrise'}:
            continue
        if qn.lower() not in seen_q:
            seen_q.add(qn.lower())
            clean_queries.append(qn)

    if not clean_queries and required_entities:
        clean_queries = [" ".join(required_entities[:3])]

    return {
        'category': resolved_category,
        'scene_number': scene_number,
        'total_scenes': total_scenes,
        'subject_type': subject_type,
        'primary_subject': primary_subject,
        'required_entities': [e.lower() for e in dict.fromkeys(required_entities) if len(e) >= 2],
        'secondary_subjects': [s.lower() for s in dict.fromkeys(secondary_subjects) if len(s) >= 2],
        'forbidden_entities': [f.lower() for f in dict.fromkeys(forbidden) if len(f) >= 2],
        'required_attributes': required_attributes,
        'required_setting': required_setting,
        'required_composition': 'PORTRAIT_CENTERED_SUBJECT' if format_type.upper() == 'SHORTS' else 'LANDSCAPE_WIDE_FRAMING',
        'avoid_foreground_people': avoid_people,
        'search_queries': clean_queries[:8],
        'preferred_sources': list(cat_cfg.get('preferred_sources', ('WIKIMEDIA_COMMONS',))),
        'positive_hints': list(cat_cfg.get('positive_hints', ())),
    }
