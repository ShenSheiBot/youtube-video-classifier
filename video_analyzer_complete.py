#!/usr/bin/env python3
"""
YouTube Video Analyzer using Gemini-2.5-Pro
Complete implementation following EVERY instruction from the xlsx categorization system v5.1
With parallel processing support for faster analysis
"""

import os
import json
import time
import hashlib
from typing import List, Optional, Literal, Union, Tuple, Dict, Set
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

# Configuration
API_KEY = ""
DEFAULT_MAX_WORKERS = 3  # Default number of parallel threads
DEFAULT_RETRY_ATTEMPTS = 2  # Number of retry attempts for failed videos
USE_LOW_RESOLUTION = True  # DEFAULT TO LOW RESOLUTION TO SAVE 67% ON COSTS
MAX_VIDEO_DURATION_SECONDS = 3600  # Clip to first hour (1 hour = 3600 seconds)
DEFAULT_MODEL = "gemini-2.5-flash"  # Use Gemini 2.5 Flash model

# Pricing for Gemini-2.5-Flash (as of 2024)
# Much cheaper than Pro for input, but output includes thinking tokens
PRICE_PER_MILLION_INPUT_TOKENS = 0.30  # USD for video (vs 1.25 for Pro)
PRICE_PER_MILLION_OUTPUT_TOKENS = 2.50  # USD including thinking tokens (vs 10.00 for Pro)
ESTIMATED_OUTPUT_TOKENS = 1000  # Per video estimate

# Token rates
TOKENS_PER_SECOND_DEFAULT = 300  # Default resolution
TOKENS_PER_SECOND_LOW = 100  # Low resolution (67% fewer tokens)

# Thread-safe client initialization
client = genai.Client(api_key=API_KEY)
print_lock = Lock()  # Lock for thread-safe printing

# Resume/checkpoint configuration
CHECKPOINT_DIR = Path(".video_analyzer_checkpoints")
CHECKPOINT_FILE = CHECKPOINT_DIR / "processed_videos.json"
BATCH_SAVE_INTERVAL = 5  # Save checkpoint every N videos

# ===============================================
# COMPLETE SCHEMA FROM XLSX v5.1
# ===============================================

# 1. FORMAL ANALYSIS
MainVideoSource = Literal["Animation", "Game", "Live-action Performance", "Mixed"]

FormalElements = Literal[
    "Avatar",  # Digital avatar (vtuber, fursona, kyara)
    "Camera",  # Live camera feed
    "Text",    # Embedded text on screen (overlays, subtitles)
]

OtherSignificantTags = Literal[
    "Background",       # Permanent background for most of video
    "Extra Music",      # Music different from game source
    "Multiple Actors",  # More than one person on camera/voice
    "Re-used videos",   # Previously published content
    "Voice/sound FX",   # Voices/sounds not from game
]

# 2. CONTENT - SEMANTIC ANALYSIS
ContentType = Literal[
    "Creative",         # Creative performance inspired by game
    "Experiment",       # Testing game simulation/conditions
    "Game Comparison",  # Comparison between games
    "Reaction Video",   # Reaction to another video
    "Speedrunning",     # Completing game as fast as possible
    "Tournament",       # Video game tournament
    "Training",         # Training session
    "Walkthrough",      # Progressing through game
    "Opinion/Review",   # Opinions and discussions
]

ContentFocus = Literal[
    "Boss fight",   # Focuses on boss fights
    "Character",    # Character narrative/aesthetics
    "Crafting",     # Crafting dynamics
    "Derivative",   # Derivative content (fanfiction, memes)
    "Equipment",    # Items/equipment
    "Glitch",       # Glitches or bugs
    "Graphics",     # Visuals (graphics, animations, textures)
    "MODs",         # Modifications
    "OST/Music",    # Soundtrack or music
    "PvP mode",     # Competitive mode
    "Story",        # Narrative or story
]

# 3. VALUES
ValuesPurpose = Literal[
    "Entertainment",  # Entertainment activity without specific ends
    "Informative",   # Providing information/teaching
    "Promotional",   # Marketing/advertising
    "Comedic",       # Making viewers laugh
]

# ===============================================
# PYDANTIC MODELS
# ===============================================

class FormalAnalysis(BaseModel):
    """1. VIDEO - FORMAL ANALYSIS"""
    main_video_source: MainVideoSource = Field(
        description="The most important source that defines the whole video. Only 1 can be selected."
    )
    formal_elements: List[FormalElements] = Field(
        default=[],
        description="Other sources that appear in the video. Multiple choice possible, can be left blank."
    )
    other_significant_tags: List[OtherSignificantTags] = Field(
        default=[],
        description="Secondary elements that might be part of the video. Multiple choice, can be left blank."
    )
    youtube_shorts: bool = Field(
        description="Is this a YouTube Short (vertical format, max 1 minute)?"
    )
    other_noteworthy_formal: Optional[str] = Field(
        default=None,
        description="Other noteworthy formal elements not covered by previous tags"
    )

class ContentAnalysis(BaseModel):
    """2. CONTENT - SEMANTIC ANALYSIS"""
    content_type: Optional[ContentType] = Field(
        default=None,
        description="Type or genre of video. Only 1 choice possible. Can be left blank."
    )
    content_focus: List[ContentFocus] = Field(
        default=[],
        max_items=2,
        description="Most important content/object of video. Max 2 choices. Can be left blank."
    )
    other_noteworthy_content: Optional[str] = Field(
        default=None,
        description="Other noteworthy content elements not covered by previous tags"
    )

class ValuesAnalysis(BaseModel):
    """3. VALUES - SUBJECTIVE EVALUATION"""
    purposes: List[ValuesPurpose] = Field(
        description="Subjective interpretation of video aim. Multiple choice possible."
    )
    other_noteworthy_values: Optional[str] = Field(
        default=None,
        description="Other noteworthy evaluation elements"
    )

class VideoClassification(BaseModel):
    """Complete video classification following xlsx v5.1"""
    video_url: str
    video_id: str
    title: Optional[str] = None
    channel: Optional[str] = None
    video_language: Optional[str] = None
    
    # The three main categories from xlsx
    formal_analysis: FormalAnalysis
    content_analysis: ContentAnalysis
    values_analysis: ValuesAnalysis
    
    # Meta information
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: Optional[str] = None
    key_timestamps: Optional[List[str]] = None
    new_tags_memos: Optional[str] = Field(
        default=None,
        description="New tags needed and explanations (as per 'Doubts' sheet)"
    )

# ===============================================
# SYSTEM INSTRUCTIONS - COMPLETE FROM XLSX
# ===============================================

SYSTEM_INSTRUCTIONS = """You are analyzing YouTube gaming videos for academic research using the EXACT categorization framework from "Youtube Research Categories draft, v5.1".

YOU MUST FOLLOW THESE EXACT INSTRUCTIONS FROM THE SPREADSHEET:

==============================================================================
1. VIDEO - FORMAL ANALYSIS 
"How is the video made? In which way the content is shown?"
==============================================================================

MAIN VIDEO SOURCE (choose exactly 1):
- "Animation": The video is based on any form of animation (2d, 3d, analog, digital, etc). 
  USE ONLY if animation is the CORE of the video itself, not just a secondary element.
  
- "Game": The main source is the game audiovisual output created by the game engine, directly (e.g. live gameplay) or indirectly (e.g. machinima).
  The videogame should be the MOST RELEVANT element. The game doesn't need to be played live.
  
- "Live-action Performance": The main source is recorded or live performance of individuals, captured through cameras with traditional filming techniques.
  The live-action feed needs to be the MOST RELEVANT in the video.
  
- "Mixed": The video mixes different video sources with no differentiation, to the point that it's IMPOSSIBLE to establish the main source.
  Use RARELY - only when you truly cannot distinguish boundaries between sources.

FORMAL ELEMENTS (multiple choice, can be left blank):
- "Avatar": A digital avatar is represented on screen (vtuber, fursona, kyara and similar). 
  The avatar should represent the youtuber and react during the video in a dynamic way.
  
- "Camera": The video includes live camera feed (PC or professional camera).
  The camera should appear CONTINUOUSLY and CONSISTENTLY during the video.
  
- "Text": The video includes embedded text on screen (overlay, incorporated subtitles etc).
  The text should appear FREQUENTLY during the video, not just once-twice.

OTHER SIGNIFICANT TAGS (multiple choice, can be left blank):
- "Background": Permanent (static or semi-dynamic) background that appears for MOST of the video.
  Includes both full backgrounds or frame-like backgrounds if they're important formal elements.
  
- "Extra Music": Music DIFFERENT from the music/sound originating from the game source.
  If unsure whether music is from game, check description/comments or web search. If still in doubt, add "?" to memos.
  
- "Multiple Actors": More than one person on camera OR voices of multiple people as main host/character.
  These actors should be MAIN characters, not simply appearing in background or for limited time.
  
- "Re-used videos": Incorporating previously published content (remixing, cut-out, reaction video, game recording).
  Check description/comments if unsure. If still in doubt, add "?" to memos.
  
- "Voice/sound FX": Voices or sound effects DIFFERENT from those originating from game or other sources.
  Should have recurring voice/sounds that do NOT originate from other audiovisual sources.

YOUTUBE SHORTS (Yes/No):
- Mark Yes if: vertical format AND max 1 minute long
- Check even if video doesn't have #Shorts hashtag
- Many YouTube shorts don't have the specific tag

==============================================================================
2. CONTENT - SEMANTIC ANALYSIS
"What is shown? What are we seeing?"
==============================================================================

CONTENT TYPE (leave blank OR choose exactly 1):
- "Creative": Creative performance creating something inspired/related to game in innovative way.
  Centers on creative/performance aspect, not just using derivative content.
  
- "Experiment": Testing game simulation or specific conditions. Takes form of "what if...".

- "Game Comparison": Comparison between two or more DIFFERENT videogames.
  CAN'T be used with: Game-paratext content, Experiment, Speedrunning, Tournament, Walkthrough.
  
- "Reaction Video": Shows reaction to another video playing in background.
  Should include: double screen, youtuber's camera, another content playing.
  
- "Speedrunning": Completing the game as fast as possible.

- "Tournament": Shows a video game tournament being played or shown.
  Includes official and grassroots tournaments.
  
- "Training": Training session, often with tutorials or specific training modes.
  Should be explicitly presented as Training or recognized as such.
  
- "Walkthrough": Progressing through the game to complete it in front of other players.

- "Opinion/Review": Centered on giving opinions, reviews, commentary on the game.

CONTENT FOCUS (leave blank OR choose maximum 2):
- "Boss fight": Focuses on one or more boss fights (not just including them).
- "Character": Focus on character(s) narrative, aesthetics (not just including them).
- "Crafting": Crafting dynamics or similar mechanics (not just showing crafting).
- "Derivative": Derivative content based on game IP (fanfiction, memes, animated shorts).
- "Equipment": Focuses on items, equipment, objects as main focus.
- "Glitch": Focuses on glitches/bugs (not just mentioning them).
- "Graphics": Visuals are focus (graphics, animations, textures, style, framerate, aesthetics).
- "MODs": Focuses on MODs and alterations (not just including MODs).
- "OST/Music": Game soundtrack or music focus (original or re-arranged).
- "PvP mode": Competitive mode where player plays against others online/in person.
- "Story": Narrative or story at center (not just included as part of gameplay).

==============================================================================
3. VALUES - SUBJECTIVE EVALUATION
"Why is this video made?" (multiple choice)
==============================================================================

PURPOSE (choose all that apply):
- "Entertainment": Entertainment activity without more specific ends.
- "Informative": Providing information or teaching something.
- "Promotional": Marketing or advertising purposes.
- "Comedic": Main aim is making the audience/viewers laugh.

==============================================================================
ADDITIONAL RULES FROM SPREADSHEET:
==============================================================================

1. Detect the spoken language from audio and set as BCP-47 code (e.g., 'en', 'ja')
2. If categories don't fit well, suggest new tags in new_tags_memos field
3. For ambiguous cases:
   - Lower confidence score
   - Include timestamps (MM:SS) of key moments used for decisions
   - Explain reasoning in rationale field
4. When tournament with many cameras/commenters: consider if game is still main source
5. For videos discussing gameplay/balance/metagame: consider if "Focus(Gameplay)" tag would be useful
6. For controller/input focus: consider if "Focus(Controls)" tag would be useful
7. For game trailers with mixed game engine/animation: generally use "Game" if it looks made with game engine

Return ONLY the structured JSON following the schema. Be EXTREMELY precise with tag selection based on the xlsx instructions."""

USER_PROMPT = """Analyze this YouTube video EXACTLY according to the xlsx v5.1 categorization framework.

Remember:
1. MAIN VIDEO SOURCE: Choose exactly 1
2. FORMAL ELEMENTS: Multiple choice or leave blank - only if they appear CONTINUOUSLY
3. OTHER SIGNIFICANT TAGS: Multiple choice or leave blank - for secondary elements
4. YOUTUBE SHORTS: Check if vertical format AND under 1 minute
5. CONTENT TYPE: Choose 0 or 1 (can leave blank)
6. CONTENT FOCUS: Choose 0-2 (can leave blank)
7. VALUES PURPOSE: Multiple choice

If the video doesn't fit the categories well, suggest new tags in new_tags_memos.
Include timestamps for key decision points."""

# ===============================================
# THREAD-SAFE PRINTING & CHECKPOINT MANAGEMENT
# ===============================================

def thread_safe_print(*args, **kwargs):
    """Thread-safe printing function"""
    with print_lock:
        print(*args, **kwargs)

def get_video_hash(url: str) -> str:
    """Generate unique hash for video URL"""
    return hashlib.md5(url.encode()).hexdigest()

def load_checkpoint() -> Dict[str, Dict]:
    """Load previously processed videos from checkpoint"""
    if CHECKPOINT_FILE.exists():
        try:
            with open(CHECKPOINT_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                thread_safe_print(f"📂 Loaded {len(data)} previously processed videos from checkpoint")
                return data
        except Exception as e:
            thread_safe_print(f"⚠️ Error loading checkpoint: {e}")
            return {}
    return {}

def save_checkpoint(processed_videos: Dict[str, Dict], force: bool = False):
    """Save checkpoint with processed videos"""
    try:
        CHECKPOINT_DIR.mkdir(exist_ok=True)
        with open(CHECKPOINT_FILE, 'w', encoding='utf-8') as f:
            json.dump(processed_videos, f, indent=2, ensure_ascii=False)
        if force:
            thread_safe_print(f"💾 Checkpoint saved: {len(processed_videos)} videos processed")
    except Exception as e:
        thread_safe_print(f"⚠️ Error saving checkpoint: {e}")

def clear_checkpoint():
    """Clear all cached results"""
    if CHECKPOINT_FILE.exists():
        CHECKPOINT_FILE.unlink()
        thread_safe_print("🗑️ Cleared all cached results")

# ===============================================
# ANALYSIS FUNCTIONS
# ===============================================

def estimate_video_cost(duration_seconds: int, use_low_resolution: bool = USE_LOW_RESOLUTION) -> float:
    """
    Estimate the cost to process a video
    
    Args:
        duration_seconds: Video duration in seconds (will be capped at 1 hour)
        use_low_resolution: Whether to use low resolution mode
    
    Returns:
        Estimated cost in USD
    """
    # Cap duration at 1 hour
    actual_duration = min(duration_seconds, MAX_VIDEO_DURATION_SECONDS)
    
    tokens_per_sec = TOKENS_PER_SECOND_LOW if use_low_resolution else TOKENS_PER_SECOND_DEFAULT
    input_tokens = actual_duration * tokens_per_sec
    
    input_cost = (input_tokens / 1_000_000) * PRICE_PER_MILLION_INPUT_TOKENS
    output_cost = (ESTIMATED_OUTPUT_TOKENS / 1_000_000) * PRICE_PER_MILLION_OUTPUT_TOKENS
    
    return input_cost + output_cost

def analyze_video_with_retry(youtube_url: str, video_index: int, total_videos: int, 
                            retry_attempts: int = DEFAULT_RETRY_ATTEMPTS,
                            use_low_resolution: bool = USE_LOW_RESOLUTION) -> Tuple[str, VideoClassification, bool]:
    """
    Analyze a single YouTube video with retry logic
    Returns: (url, classification, success)
    """
    video_id = youtube_url.split("v=")[-1].split("&")[0]
    
    resolution_mode = "LOW" if use_low_resolution else "DEFAULT"
    thread_safe_print(f"[Thread-{video_index}/{total_videos}] Analyzing: {youtube_url} (Resolution: {resolution_mode})")
    
    for attempt in range(retry_attempts):
        try:
            if attempt > 0:
                thread_safe_print(f"[Thread-{video_index}] Retry attempt {attempt + 1}/{retry_attempts}")
            
            # Create the request with YouTube URL
            # Clip to first hour for long videos
            parts = [
                types.Part(
                    file_data=types.FileData(file_uri=youtube_url),
                    video_metadata=types.VideoMetadata(
                        start_offset="0s",
                        end_offset=f"{MAX_VIDEO_DURATION_SECONDS}s"  # e.g. "3600s"
                    )
                ),
                types.Part(text=USER_PROMPT)
            ]
            
            # Configure with resolution settings
            config = types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTIONS,
                response_mime_type="application/json",
                response_schema=VideoClassification,
                temperature=0.1  # Very low for consistency
            )
            
            # Add low resolution if enabled (saves 67% on costs)
            if use_low_resolution:
                config.media_resolution = types.MediaResolution.MEDIA_RESOLUTION_LOW
            
            # Generate content with structured output using Flash model
            response = client.models.generate_content(
                model=DEFAULT_MODEL,  # Using Flash model (10x cheaper than Pro!)
                contents=parts,
                config=config
            )
            
            # Parse the response
            result = response.parsed
            result.video_url = youtube_url
            result.video_id = video_id
            
            # Skip videos with no title (likely private/members-only)
            if result.title is None or result.title == "N/A" or result.title == "":
                thread_safe_print(f"[Thread-{video_index}] ⚠️ Skipping: No title (likely private/members-only)")
                return youtube_url, None, False
            
            # Skip videos with 0 confidence (likely failed analysis)
            if result.confidence == 0.0:
                thread_safe_print(f"[Thread-{video_index}] ⚠️ Skipping: Zero confidence (likely inaccessible content)")
                return youtube_url, None, False
            
            thread_safe_print(f"[Thread-{video_index}] ✅ Success: {result.title}")
            return youtube_url, result, True
            
        except Exception as e:
            thread_safe_print(f"[Thread-{video_index}] ⚠️ Attempt {attempt + 1} failed: {str(e)}")
            if attempt < retry_attempts - 1:
                time.sleep(2 ** attempt)  # Exponential backoff
            else:
                thread_safe_print(f"[Thread-{video_index}] ❌ Failed after {retry_attempts} attempts")
                # Return None for failed videos - don't add to results
                return youtube_url, None, False

# ===============================================
# PARALLEL PROCESSING
# ===============================================

def analyze_videos_parallel(videos: List[str], max_workers: int = DEFAULT_MAX_WORKERS, 
                          retry_attempts: int = DEFAULT_RETRY_ATTEMPTS,
                          show_progress: bool = True,
                          use_low_resolution: bool = USE_LOW_RESOLUTION,
                          show_cost_estimate: bool = True,
                          use_checkpoint: bool = True,
                          clear_cache: bool = False) -> List[VideoClassification]:
    """
    Analyze multiple videos in parallel using ThreadPoolExecutor
    
    Args:
        videos: List of YouTube URLs to analyze
        max_workers: Maximum number of parallel threads
        retry_attempts: Number of retry attempts for failed videos
        show_progress: Whether to show progress bar
        use_low_resolution: Use low resolution to save costs (default: True)
        show_cost_estimate: Show cost estimation before processing
        use_checkpoint: Use checkpoint to resume from previous runs
        clear_cache: Clear all cached results before starting
        
    Returns:
        List of VideoClassification objects (ordered by completion)
    """
    # Clear cache if requested
    if clear_cache:
        clear_checkpoint()
    
    # Load checkpoint
    processed_videos = load_checkpoint() if use_checkpoint else {}
    results_cache = {}
    
    # Separate cached and new videos
    cached_videos = []
    new_videos = []
    
    for url in videos:
        video_hash = get_video_hash(url)
        if use_checkpoint and video_hash in processed_videos:
            cached_videos.append(url)
        else:
            new_videos.append(url)
    
    results = []
    successful = 0
    failed = 0
    total_videos = len(videos)
    
    start_time = time.time()
    
    # Cost estimation - only for new videos
    if show_cost_estimate and new_videos:
        # Estimate assuming average 10-minute videos (600 seconds)
        avg_duration = 600
        cost_per_video = estimate_video_cost(avg_duration, use_low_resolution)
        total_estimated_cost = cost_per_video * len(new_videos)
        
        # For 7-hour videos
        seven_hour_cost = estimate_video_cost(7 * 3600, use_low_resolution)
    
    print("=" * 80)
    print(f"YouTube Video Analysis using Gemini-2.5-Flash")
    print(f"Following xlsx categorization system v5.1 EXACTLY")
    print(f"Resolution Mode: {'LOW (Cost-Optimized)' if use_low_resolution else 'DEFAULT (High Quality)'}")
    print(f"Video Duration: Clipped to first hour for videos >1 hour")
    print(f"Parallel Processing: {max_workers} workers, {retry_attempts} retry attempts")
    
    if use_checkpoint:
        print(f"\n📂 Resume Status:")
        print(f"  • Total videos: {total_videos}")
        print(f"  • Already processed (cached): {len(cached_videos)}")
        print(f"  • To be processed: {len(new_videos)}")
    
    if show_cost_estimate and new_videos:
        print(f"\n💰 COST ESTIMATION (Using Gemini-2.5-Flash):")
        print(f"  • Per 10-min video: ${cost_per_video:.4f}")
        print(f"  • Per 1-hour video (max): ${estimate_video_cost(3600, use_low_resolution):.4f}")
        print(f"  • Per 7-hour video (clipped to 1hr): ${seven_hour_cost:.4f}")
        print(f"  • Total ({len(new_videos)} new videos): ~${total_estimated_cost:.3f}")
        if not use_low_resolution:
            low_res_cost = estimate_video_cost(avg_duration, True) * len(new_videos)
            print(f"  💡 Switch to low resolution to save ${total_estimated_cost - low_res_cost:.3f} (67% reduction)")
    
    print("=" * 80)
    
    # Load cached results first
    for url in cached_videos:
        video_hash = get_video_hash(url)
        if video_hash in processed_videos:
            cached_data = processed_videos[video_hash]
            # Reconstruct VideoClassification from cached data
            classification = VideoClassification(**cached_data['result'])
            results.append(classification)
            successful += 1
            print(f"✓ Loaded from cache: {classification.title or url}")
    
    # Process new videos
    if new_videos:
        print(f"\n📊 Processing {len(new_videos)} new videos...")
    
    # Create progress bar if requested (only for new videos)
    if show_progress and new_videos:
        try:
            from tqdm import tqdm
            progress_bar = tqdm(total=len(new_videos), desc="Processing new videos", unit="video")
        except ImportError:
            thread_safe_print("Note: Install 'tqdm' for progress bar (pip install tqdm)")
            progress_bar = None
            show_progress = False
    else:
        progress_bar = None
    
    # Process new videos in parallel
    if new_videos:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks for new videos only
            future_to_video = {}
            for i, video_url in enumerate(new_videos, 1):
                future = executor.submit(analyze_video_with_retry, video_url, i, len(new_videos), retry_attempts, use_low_resolution)
                future_to_video[future] = (i, video_url)
        
            # Process completed tasks
            for future in as_completed(future_to_video):
                video_index, original_url = future_to_video[future]
                
                try:
                    url, classification, success = future.result()
                    
                    if success and classification is not None:
                        results.append(classification)
                        successful += 1
                        
                        # Save to checkpoint
                        if use_checkpoint:
                            video_hash = get_video_hash(url)
                            results_cache[video_hash] = {
                                'url': url,
                                'processed_at': datetime.now().isoformat(),
                                'result': classification.model_dump()
                            }
                            
                            # Save checkpoint periodically
                            if len(results_cache) % BATCH_SAVE_INTERVAL == 0:
                                processed_videos.update(results_cache)
                                save_checkpoint(processed_videos)
                    else:
                        failed += 1
                        thread_safe_print(f"⚠️ Skipping failed video: {original_url}")
                    
                    # Update progress bar
                    if progress_bar:
                        progress_bar.update(1)
                        progress_bar.set_postfix({"Success": successful, "Failed": failed})
                        
                except Exception as e:
                    thread_safe_print(f"[Thread-{video_index}] Unexpected error: {str(e)}")
                    failed += 1
                    thread_safe_print(f"⚠️ Skipping video due to error: {original_url}")
                    
                    # Don't add failed videos to results
                    
                    if progress_bar:
                        progress_bar.update(1)
        
        # Final checkpoint save
        if use_checkpoint and results_cache:
            processed_videos.update(results_cache)
            save_checkpoint(processed_videos, force=True)
    
    if progress_bar:
        progress_bar.close()
    
    elapsed_time = time.time() - start_time
    
    print(f"\n" + "=" * 80)
    print(f"✅ Analysis Complete!")
    print(f"   Total videos: {total_videos}")
    if use_checkpoint:
        print(f"   From cache: {len(cached_videos)}")
        print(f"   Newly processed: {len(new_videos) - failed if new_videos else 0}")
    print(f"   Successful: {successful}")
    print(f"   Failed: {failed}")
    if new_videos:
        print(f"   Time for new videos: {elapsed_time:.2f}s ({elapsed_time/len(new_videos):.2f}s per video)")
    print("=" * 80)
    
    return results

# ===============================================
# MAIN EXECUTION
# ===============================================

def main(max_workers: int = DEFAULT_MAX_WORKERS, 
         retry_attempts: int = DEFAULT_RETRY_ATTEMPTS,
         output_file: str = "video_analysis_parallel_results.json",
         custom_videos: List[str] = None,
         use_low_resolution: bool = USE_LOW_RESOLUTION,
         use_checkpoint: bool = True,
         clear_cache: bool = False):
    """
    Main execution function with configurable parameters
    
    Args:
        max_workers: Maximum number of parallel threads (default: 3)
        retry_attempts: Number of retry attempts for failed videos (default: 2)
        output_file: Path to save results JSON
        custom_videos: Custom list of video URLs (if None, uses xlsx examples)
        use_low_resolution: Use low resolution mode to save 67% on costs (default: True)
        use_checkpoint: Use checkpoint to resume from previous runs (default: True)
        clear_cache: Clear all cached results before starting (default: False)
    """
    
    # Use custom videos or default from xlsx
    if custom_videos:
        videos = custom_videos
    else:
        # The exact videos from the xlsx "Doubts about tags" sheet
        videos = [
            "https://www.youtube.com/watch?v=cZ9t1N33zVY",  # Casual SF6 gameplay
            "https://www.youtube.com/watch?v=_TcaWC551bw",  # Music video with static background
            "https://www.youtube.com/watch?v=M6hf4Ll_WkE",  # Documentary about SF6 makers
            "https://www.youtube.com/watch?v=2RATv8ioeUI",  # Controller combo (YouTube Short?)
            "https://www.youtube.com/watch?v=TFIHK44xBZA",  # Tournament with commenters
            "https://www.youtube.com/watch?v=DzcHdhbirfA",  # Gameplay/balance/metagame discussion
            "https://www.youtube.com/watch?v=1INU3FOJsTw",  # Announce trailer
            "https://www.youtube.com/watch?v=yQdSJ9umMvY",  # Popular YouTuber beginner guide
        ]
    
    # Analyze videos in parallel
    results = analyze_videos_parallel(
        videos=videos,
        max_workers=max_workers,
        retry_attempts=retry_attempts,
        show_progress=True,
        use_low_resolution=use_low_resolution,
        show_cost_estimate=True,
        use_checkpoint=use_checkpoint,
        clear_cache=clear_cache
    )
    
    # Save results to JSON
    results_dict = [r.model_dump() for r in results]
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results_dict, f, indent=2, ensure_ascii=False)
    
    print(f"\n💾 Results saved to: {output_file}")
    
    # Generate basic statistics report
    print("\n📊 Statistics Report:")
    print("-" * 40)
    
    if results_dict:
        # Count main sources
        main_sources = {}
        content_types = {}
        purposes = {}
        
        for video in results_dict:
            # Count main sources
            source = video.get('formal_analysis', {}).get('main_video_source', 'Unknown')
            main_sources[source] = main_sources.get(source, 0) + 1
            
            # Count content types
            ctype = video.get('content_analysis', {}).get('content_type', 'Not specified')
            content_types[ctype] = content_types.get(ctype, 0) + 1
            
            # Count purposes
            for purpose in video.get('values_analysis', {}).get('purposes', []):
                purposes[purpose] = purposes.get(purpose, 0) + 1
        
        print(f"Total videos analyzed: {len(results_dict)}")
        print(f"\nMain Sources: {main_sources}")
        print(f"Content Types: {content_types}")
        print(f"Top Purposes: {dict(sorted(purposes.items(), key=lambda x: x[1], reverse=True)[:3])}")
    
    # Export to CSV
    try:
        import pandas as pd
        
        # Flatten results for CSV
        flattened = []
        for video in results_dict:
            flat = {
                'video_id': video.get('video_id'),
                'title': video.get('title'),
                'url': video.get('video_url'),
                'language': video.get('video_language'),
                'main_source': video.get('formal_analysis', {}).get('main_video_source'),
                'content_type': video.get('content_analysis', {}).get('content_type'),
                'purposes': '|'.join(video.get('values_analysis', {}).get('purposes', [])),
                'confidence': video.get('confidence')
            }
            flattened.append(flat)
        
        df = pd.DataFrame(flattened)
        csv_file = output_file.replace('.json', '.csv')
        df.to_csv(csv_file, index=False)
        print(f"\n📄 Results exported to: {csv_file}")
        
        # Export to Excel with multiple sheets
        excel_file = output_file.replace('.json', '_report.xlsx')
        with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Results', index=False)
            
            # Add summary sheet
            summary_data = {
                'Metric': ['Total Videos', 'Unique Sources', 'Unique Content Types'],
                'Value': [len(results_dict), len(main_sources), len(content_types)]
            }
            pd.DataFrame(summary_data).to_excel(writer, sheet_name='Summary', index=False)
        
        print(f"📊 Excel report exported to: {excel_file}")
        
    except ImportError:
        print("\n💡 Install pandas for Excel/CSV export: pip install pandas openpyxl")
    
    # Print detailed results
    print("\n📋 DETAILED RESULTS:")
    print("-" * 80)
    
    for i, classification in enumerate(results, 1):
        print(f"\n{i}. {classification.video_url}")
        print(f"   📹 Title: {classification.title or 'N/A'}")
        print(f"   🌐 Language: {classification.video_language or 'N/A'}")
        
        print(f"\n   FORMAL ANALYSIS:")
        print(f"   - Main Source: {classification.formal_analysis.main_video_source}")
        print(f"   - Formal Elements: {', '.join(classification.formal_analysis.formal_elements) or 'None'}")
        print(f"   - Other Tags: {', '.join(classification.formal_analysis.other_significant_tags) or 'None'}")
        print(f"   - YouTube Short: {'Yes' if classification.formal_analysis.youtube_shorts else 'No'}")
        
        print(f"\n   CONTENT ANALYSIS:")
        print(f"   - Type: {classification.content_analysis.content_type or 'Not specified'}")
        print(f"   - Focus: {', '.join(classification.content_analysis.content_focus) or 'None'}")
        
        print(f"\n   VALUES:")
        print(f"   - Purposes: {', '.join(classification.values_analysis.purposes)}")
        
        print(f"\n   📊 Confidence: {classification.confidence:.2f}")
        
        if classification.new_tags_memos:
            print(f"   💡 Suggested new tags: {classification.new_tags_memos}")
            
        print("-" * 80)
    
    return results

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Analyze YouTube videos using Gemini-2.5-Flash")
    parser.add_argument("--max-workers", type=int, default=DEFAULT_MAX_WORKERS,
                       help=f"Maximum number of parallel threads (default: {DEFAULT_MAX_WORKERS})")
    parser.add_argument("--retry", type=int, default=DEFAULT_RETRY_ATTEMPTS,
                       help=f"Number of retry attempts for failed videos (default: {DEFAULT_RETRY_ATTEMPTS})")
    parser.add_argument("--output", type=str, default="video_analysis_parallel_results.json",
                       help="Output JSON file path")
    parser.add_argument("--videos", nargs="+", help="Custom YouTube video URLs to analyze")
    parser.add_argument("--high-res", action="store_true",
                       help="Use high resolution (3x more expensive, better quality)")
    parser.add_argument("--low-res", action="store_true", default=True,
                       help="Use low resolution (default, 67% cheaper)")
    parser.add_argument("--no-checkpoint", action="store_true",
                       help="Don't use checkpoint/resume functionality")
    parser.add_argument("--clear-cache", action="store_true",
                       help="Clear all cached results before starting")
    parser.add_argument("--show-cache", action="store_true",
                       help="Show cache statistics and exit")
    
    args = parser.parse_args()
    
    # Show cache stats if requested
    if args.show_cache:
        processed_videos = load_checkpoint()
        print(f"\n📊 Cache Statistics:")
        print(f"   Total cached videos: {len(processed_videos)}")
        if processed_videos:
            print("\n📹 Cached Videos:")
            for i, (hash_id, data) in enumerate(list(processed_videos.items())[:10], 1):
                print(f"   {i}. {data['url']}")
                print(f"      Processed: {data['processed_at'][:19]}")
                if 'result' in data and 'title' in data['result']:
                    print(f"      Title: {data['result']['title']}")
            if len(processed_videos) > 10:
                print(f"   ... and {len(processed_videos) - 10} more")
        exit(0)
    
    # Determine resolution mode
    use_low_resolution = not args.high_res  # Default to low unless high-res specified
    use_checkpoint = not args.no_checkpoint
    
    main(
        max_workers=args.max_workers,
        retry_attempts=args.retry,
        output_file=args.output,
        custom_videos=args.videos,
        use_low_resolution=use_low_resolution,
        use_checkpoint=use_checkpoint,
        clear_cache=args.clear_cache
    )