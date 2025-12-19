"""
Hybrid Optimization - Advanced Transition Matching
Combines subtitle matching, frame matching, and optional AI vision
"""

import re
import os
import base64
from typing import List, Dict, Optional, Tuple
from difflib import SequenceMatcher
from pathlib import Path

# AI Vision support (optional)
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False


class SubtitleMatcher:
    """Advanced subtitle-based matching with dialogue understanding"""
    
    def __init__(self):
        pass
    
    def parse_srt(self, srt_path: str) -> List[Dict]:
        """
        Parse SRT subtitle file
        
        Args:
            srt_path: Path to SRT file
            
        Returns:
            List of subtitle entries with timestamps and text
        """
        try:
            with open(srt_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # SRT format: index\ntimestamp range\nsubtitle text\n
            pattern = r'(\d+)\n(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n((?:.*\n?)*?)(?=\n\d+\n|\Z)'
            matches = re.findall(pattern, content, re.MULTILINE)
            
            subtitles = []
            for match in matches:
                index, start, end, text = match
                subtitles.append({
                    'index': int(index),
                    'start': self._timestamp_to_seconds(start),
                    'end': self._timestamp_to_seconds(end),
                    'text': text.strip().replace('\n', ' ')
                })
            
            return subtitles
        except FileNotFoundError:
            return []
        except Exception as e:
            print(f"   ⚠️  Error parsing subtitle: {e}")
            return []
    
    def _timestamp_to_seconds(self, timestamp: str) -> float:
        """Convert SRT timestamp to seconds (00:01:23,456)"""
        time_part, ms = timestamp.split(',')
        h, m, s = map(int, time_part.split(':'))
        return h * 3600 + m * 60 + s + int(ms) / 1000
    
    def find_matching_dialogue(
        self,
        ep1_subtitles: List[Dict],
        ep2_subtitles: List[Dict],
        ep1_credit_cue: float,
        ep2_intro_end_cue: float,
        min_similarity: float = 0.5
    ) -> Optional[Dict]:
        """
        Find matching dialogue between two episodes
        
        Strategy:
        1. Get last 5 dialogues from Episode 1 before credits
        2. Search for similar dialogues in Episode 2 after intro
        3. Return best match with similarity score
        
        Args:
            ep1_subtitles: Episode 1 subtitles
            ep2_subtitles: Episode 2 subtitles
            ep1_credit_cue: Credit start time in Episode 1
            ep2_intro_end_cue: Intro end time in Episode 2
            min_similarity: Minimum similarity threshold (0-1)
            
        Returns:
            Match dictionary with similarity score and timestamps
        """
        # Get Episode 1 dialogues before credit
        ep1_before_credit = [
            sub for sub in ep1_subtitles
            if sub['end'] <= ep1_credit_cue
        ]
        
        if not ep1_before_credit:
            return None
        
        # Take last 5 dialogues
        last_dialogues = ep1_before_credit[-5:]
        
        # Get Episode 2 dialogues after intro
        ep2_after_intro = [
            sub for sub in ep2_subtitles
            if sub['start'] >= 0
        ][:50]  # First 50 entries (covers ~2-3 minutes)
        
        if not ep2_after_intro:
            return None
        
        # Find best match
        best_match = None
        best_score = 0.0
        
        for ep1_sub in last_dialogues:
            for ep2_sub in ep2_after_intro:
                # Calculate text similarity using SequenceMatcher
                similarity = SequenceMatcher(
                    None,
                    ep1_sub['text'].lower(),
                    ep2_sub['text'].lower()
                ).ratio()
                
                if similarity > best_score and similarity >= min_similarity:
                    best_score = similarity
                    best_match = {
                        'ep1_subtitle': ep1_sub,
                        'ep2_subtitle': ep2_sub,
                        'similarity': similarity,
                        'match_type': 'exact' if similarity >= 0.9 else 'similar',
                        'ep1_time': ep1_sub['end'],
                        'ep2_time': ep2_sub['start']
                    }
        
        return best_match


class VisionAIMatcher:
    """
    AI Vision-based matching using GPT-4 Vision, Gemini, or Claude
    
    Cost per pair (1 frame Ep1 + 20 frames Ep2):
    - GPT-4 Vision: $0.21
    - Claude 3: $0.168
    - Gemini Pro: $0.0525 (recommended)
    """
    
    def __init__(self, api_key: Optional[str] = None, service: str = "openai"):
        """
        Initialize AI vision matcher
        
        Args:
            api_key: API key for the service
            service: 'openai', 'anthropic', or 'google'
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.service = service
        
        if OPENAI_AVAILABLE and self.api_key:
            self.client = OpenAI(api_key=self.api_key)
        else:
            self.client = None
    
    def encode_image(self, image_path: str) -> str:
        """Encode image to base64"""
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    
    def analyze_frame_pair(
        self,
        ep1_frame_path: str,
        ep2_frame_paths: List[str],
        ep2_timestamps: List[float]
    ) -> Optional[Dict]:
        """
        Analyze frames using AI vision to find best match
        
        Args:
            ep1_frame_path: Path to Episode 1 last frame
            ep2_frame_paths: List of Episode 2 candidate frame paths
            ep2_timestamps: Corresponding timestamps
            
        Returns:
            Match result with timestamp and reasoning
        """
        if not self.client:
            print("⚠️  AI Vision not available (missing API key)")
            return None
        
        print(f"\n🤖 Using AI Vision to analyze frames...")
        
        # Encode images
        ep1_image = self.encode_image(ep1_frame_path)
        
        # Build prompt
        system_prompt = """You are a professional video editing AI assistant.
Your task is to analyze video frames and find the most natural seam point.

Analyze these dimensions:
1. Scene continuity: Same location?
2. Character state: Same person? Similar action?
3. Time coherence: Continuous timeline?
4. Visual style: Similar color/lighting?
5. Narrative flow: Natural story continuation?

Return JSON format only."""
        
        user_content = [
            {
                "type": "text",
                "text": f"""This is the last frame from Episode 1:"""
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{ep1_image}",
                    "detail": "high"
                }
            },
            {
                "type": "text",
                "text": f"""Now analyze Episode 2 candidate frames (timestamps: {[f"{t:.2f}s" for t in ep2_timestamps[:10]]}).

Find which frame best continues from Episode 1.

Return JSON:
{{
  "best_match_index": 3,
  "best_match_timestamp": "0.75s",
  "similarity_score": 0.92,
  "is_same_scene": true,
  "continuity_type": "same_location_different_angle" | "same_conversation" | "different_scene",
  "confidence": "high" | "medium" | "low",
  "reasoning": "Explain why this frame was chosen"
}}"""
            }
        ]
        
        # Add Episode 2 frames (max 10 to avoid token limit)
        for i, ep2_path in enumerate(ep2_frame_paths[:10]):
            ep2_image = self.encode_image(ep2_path)
            user_content.append({
                "type": "text",
                "text": f"\nCandidate #{i} ({ep2_timestamps[i]:.2f}s):"
            })
            user_content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{ep2_image}",
                    "detail": "high"
                }
            })
        
        try:
            # Call API
            response = self.client.chat.completions.create(
                model="gpt-4-vision-preview",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                max_tokens=500,
                response_format={"type": "json_object"}
            )
            
            # Parse result
            import json
            result = json.loads(response.choices[0].message.content)
            
            match_index = result.get('best_match_index', 0)
            
            print(f"   ✅ AI Vision result:")
            print(f"      Match: {ep2_timestamps[match_index]:.2f}s")
            print(f"      Similarity: {result.get('similarity_score', 0):.2%}")
            print(f"      Confidence: {result.get('confidence', 'unknown')}")
            print(f"      Reason: {result.get('reasoning', 'N/A')}")
            
            return {
                'match_time': ep2_timestamps[match_index],
                'match_index': match_index,
                'similarity': result.get('similarity_score', 0),
                'confidence': result.get('confidence', 'unknown'),
                'reasoning': result.get('reasoning', ''),
                'is_same_scene': result.get('is_same_scene', False)
            }
            
        except Exception as e:
            print(f"   ❌ AI Vision failed: {e}")
            return None


class HybridOptimization:
    """
    Enhanced hybrid approach with subtitle and AI vision support
    
    Usage Example:
    
    optimizer = HybridOptimization()
    
    # With subtitles
    result = optimizer.find_best_match(
        subtitle1_path="video1.srt",
        subtitle2_path="video2.srt",
        video1_credit_cue=232.0,
        video2_intro_end_cue=28.0
    )
    
    # With AI vision (optional)
    result = optimizer.find_best_match_with_ai(
        ep1_frame="frame1.jpg",
        ep2_frames=["frame2_1.jpg", "frame2_2.jpg", ...],
        ep2_timestamps=[10.0, 10.5, 11.0, ...],
        api_key="your-api-key"
    )
    """
    
    def __init__(self):
        self.subtitle_matcher = SubtitleMatcher()
    
    def find_best_match(
        self,
        subtitle1_path: str,
        subtitle2_path: str,
        video1_credit_cue: float,
        video2_intro_end_cue: float
    ) -> Optional[Dict]:
        """
        Find best match using subtitle matching
        
        Args:
            subtitle1_path: Path to Episode 1 subtitle file
            subtitle2_path: Path to Episode 2 subtitle file
            video1_credit_cue: Credit start time in Episode 1
            video2_intro_end_cue: Intro end time in Episode 2
            
        Returns:
            Match result with timestamps and similarity
        """
        print("📝 Analyzing subtitles...")
        
        ep1_subs = self.subtitle_matcher.parse_srt(subtitle1_path)
        ep2_subs = self.subtitle_matcher.parse_srt(subtitle2_path)
        
        if not ep1_subs or not ep2_subs:
            print("   ⚠️  Subtitles not available")
            return None
        
        match = self.subtitle_matcher.find_matching_dialogue(
            ep1_subs,
            ep2_subs,
            video1_credit_cue,
            video2_intro_end_cue
        )
        
        if match:
            print(f"   ✅ Found subtitle match:")
            print(f"      Ep1: \"{match['ep1_subtitle']['text']}\" @ {match['ep1_time']:.2f}s")
            print(f"      Ep2: \"{match['ep2_subtitle']['text']}\" @ {match['ep2_time']:.2f}s")
            print(f"      Similarity: {match['similarity']:.1%}")
        
        return match
    
    def find_best_match_with_ai(
        self,
        ep1_frame: str,
        ep2_frames: List[str],
        ep2_timestamps: List[float],
        api_key: Optional[str] = None
    ) -> Optional[Dict]:
        """
        Find best match using AI vision
        
        Args:
            ep1_frame: Path to Episode 1 frame
            ep2_frames: List of Episode 2 frame paths
            ep2_timestamps: Corresponding timestamps
            api_key: OpenAI API key
            
        Returns:
            Match result with timestamp and reasoning
        """
        ai_matcher = VisionAIMatcher(api_key=api_key)
        return ai_matcher.analyze_frame_pair(ep1_frame, ep2_frames, ep2_timestamps)


# Cost estimation utilities
class CostEstimator:
    """Calculate costs for different approaches"""
    
    PRICING = {
        'gpt4_vision': 0.01,      # $0.01 per image
        'claude_vision': 0.008,    # $0.008 per image
        'gemini_vision': 0.0025,   # $0.0025 per image
        'whisper_api': 0.006,      # $0.006 per minute
    }
    
    @staticmethod
    def estimate_subtitle_generation(video_duration_minutes: float) -> float:
        """Estimate cost to generate subtitles with Whisper API"""
        return video_duration_minutes * CostEstimator.PRICING['whisper_api']
    
    @staticmethod
    def estimate_ai_vision_cost(
        num_ep1_frames: int = 1,
        num_ep2_frames: int = 20,
        service: str = 'gemini_vision'
    ) -> Dict:
        """Estimate AI vision matching cost"""
        total_frames = num_ep1_frames + num_ep2_frames
        cost_per_pair = total_frames * CostEstimator.PRICING[service]
        
        return {
            'cost_per_pair': cost_per_pair,
            'cost_per_100_pairs': cost_per_pair * 100,
            'cost_per_1000_pairs': cost_per_pair * 1000,
            'service': service
        }
    
    @staticmethod
    def print_cost_comparison():
        """Print cost comparison for different approaches"""
        print("\n💰 Cost Comparison (per 1000 pairs)")
        print("="*60)
        
        print("\n1. Subtitle Matching (Current)")
        print(f"   Cost: $0 (if subtitles exist)")
        print(f"   With Whisper: ${CostEstimator.estimate_subtitle_generation(45) * 1000:.2f}")
        
        print("\n2. AI Vision Matching")
        for service in ['gemini_vision', 'claude_vision', 'gpt4_vision']:
            cost = CostEstimator.estimate_ai_vision_cost(service=service)
            print(f"   {service.replace('_', ' ').title()}: ${cost['cost_per_1000_pairs']:.2f}")
        
        print("\n3. Hybrid (70% subtitle + 30% AI)")
        hybrid_cost = 0.7 * 0 + 0.3 * CostEstimator.estimate_ai_vision_cost()['cost_per_1000_pairs']
        print(f"   Cost: ${hybrid_cost:.2f}")
        
        print("\n" + "="*60)


if __name__ == "__main__":
    """Demo usage"""
    
    print("🎬 Hybrid Optimization Demo\n")
    
    # Demo 1: Cost estimation
    CostEstimator.print_cost_comparison()
    
    # Demo 2: Subtitle matching (requires actual subtitle files)
    print("\n📝 Subtitle Matching Example:")
    print("   optimizer = HybridOptimization()")
    print("   result = optimizer.find_best_match(")
    print("       subtitle1_path='video1.srt',")
    print("       subtitle2_path='video2.srt',")
    print("       video1_credit_cue=232.0,")
    print("       video2_intro_end_cue=28.0")
    print("   )")
    
    # Demo 3: AI vision matching (requires API key)
    print("\n🤖 AI Vision Matching Example:")
    print("   optimizer = HybridOptimization()")
    print("   result = optimizer.find_best_match_with_ai(")
    print("       ep1_frame='frames/video1_last.jpg',")
    print("       ep2_frames=['frames/video2_1.jpg', ...],")
    print("       ep2_timestamps=[10.0, 10.5, 11.0, ...],")
    print("       api_key='your-openai-api-key'")
    print("   )")
    
    print("\n✨ See OPTIMIZATION_GUIDE.md for detailed documentation")

