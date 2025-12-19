"""
Hybrid Transition Generator
Intelligently selects between subtitle matching and frame matching
"""

import re
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from difflib import SequenceMatcher
from frame_extractor import FrameExtractor
from frame_matcher import FrameMatcher


class SubtitleParser:
    """Subtitle parser for SRT files"""
    
    @staticmethod
    def parse_srt(srt_path: str) -> List[Dict]:
        """Parse SRT subtitle file"""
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
                    'start': SubtitleParser._timestamp_to_seconds(start),
                    'end': SubtitleParser._timestamp_to_seconds(end),
                    'text': text.strip().replace('\n', ' ')
                })
            
            return subtitles
        except FileNotFoundError:
            return []
        except Exception as e:
            print(f"   ⚠️  Error parsing subtitle: {e}")
            return []
    
    @staticmethod
    def _timestamp_to_seconds(timestamp: str) -> float:
        """Convert SRT timestamp to seconds"""
        # Format: 00:01:23,456
        time_part, ms = timestamp.split(',')
        h, m, s = map(int, time_part.split(':'))
        return h * 3600 + m * 60 + s + int(ms) / 1000


class HybridTransitionGenerator:
    """Hybrid approach transition generator"""
    
    def __init__(self):
        self.extractor = FrameExtractor()
        self.matcher = FrameMatcher(method="auto")
        self.subtitle_parser = SubtitleParser()
    
    def check_subtitles_near_point(
        self,
        subtitles: List[Dict],
        reference_time: float,
        search_before: float = 60.0,
        search_after: float = 60.0
    ) -> Tuple[bool, List[Dict]]:
        """
        Check if there are subtitles near the reference point
        
        Args:
            subtitles: List of subtitle entries
            reference_time: Reference time point
            search_before: Seconds to search before reference
            search_after: Seconds to search after reference
        
        Returns:
            (has_subtitles, nearby_subtitles)
        """
        if not subtitles:
            return False, []
        
        start_time = max(0, reference_time - search_before)
        end_time = reference_time + search_after
        
        nearby_subs = [
            sub for sub in subtitles
            if start_time <= sub['start'] <= end_time or start_time <= sub['end'] <= end_time
        ]
        
        has_subtitles = len(nearby_subs) > 0
        return has_subtitles, nearby_subs
    
    def find_subtitle_match(
        self,
        ep1_subtitles: List[Dict],
        ep2_subtitles: List[Dict],
        ep1_credit_cue: float,
        ep2_intro_cue: float
    ) -> Optional[Dict]:
        """
        Find matching point based on subtitle content
        
        Strategy:
        1. Get last few dialogues before Episode 1 credit
        2. Search for similar dialogues in Episode 2 after intro
        3. Return best match
        """
        # Get dialogues before Episode 1 credit
        ep1_before_credit = [
            sub for sub in ep1_subtitles
            if sub['end'] <= ep1_credit_cue
        ]
        
        if not ep1_before_credit:
            return None
        
        # Take last 5 dialogues
        last_dialogues = ep1_before_credit[-5:]
        
        # Get dialogues after Episode 2 intro
        ep2_after_intro = [
            sub for sub in ep2_subtitles
            if sub['start'] >= 0  # Search from beginning
        ][:50]  # First 50 entries (covers enough range)
        
        if not ep2_after_intro:
            return None
        
        # Find best match
        best_match = None
        best_score = 0.0
        
        for ep1_sub in last_dialogues:
            for ep2_sub in ep2_after_intro:
                # Calculate text similarity
                similarity = SequenceMatcher(
                    None,
                    ep1_sub['text'].lower(),
                    ep2_sub['text'].lower()
                ).ratio()
                
                if similarity > best_score and similarity > 0.5:  # At least 50% similar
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
    
    def find_frame_match_near_subtitle(
        self,
        video1_path: str,
        video2_path: str,
        subtitle_match: Dict,
        search_window: float = 2.0
    ) -> Optional[Dict]:
        """
        Find best visual seam point near subtitle match
        
        Args:
            video1_path: Path to video 1
            video2_path: Path to video 2
            subtitle_match: Subtitle match result
            search_window: Search window in seconds
        
        Returns:
            Frame match result
        """
        print(f"\n   🖼️  Searching for visual seam point near subtitle match...")
        print(f"      Search window: ±{search_window}s")
        
        # Extract frames near Episode 1 subtitle time
        ep1_time = subtitle_match['ep1_time']
        v1_frames = self.extractor.extract_frames(
            video1_path,
            start_time=max(0, ep1_time - search_window),
            end_time=ep1_time + search_window,
            fps=3,
            prefix="video1_sub"
        )
        
        # Extract frames near Episode 2 subtitle time
        ep2_time = subtitle_match['ep2_time']
        v2_frames = self.extractor.extract_frames(
            video2_path,
            start_time=max(0, ep2_time - search_window),
            end_time=ep2_time + search_window,
            fps=3,
            prefix="video2_sub"
        )
        
        if not v1_frames or not v2_frames:
            print(f"      ⚠️  Unable to extract frames")
            return None
        
        # Find best visual match
        frame_match = self.matcher.find_best_match(
            v1_frames,
            v2_frames,
            threshold=0.65,
            avoid_identical=True
        )
        
        if frame_match:
            print(f"      ✅ Found visual seam point:")
            print(f"         Video 1: {frame_match['video1_frame']['timestamp']:.2f}s")
            print(f"         Video 2: {frame_match['video2_frame']['timestamp']:.2f}s")
            print(f"         Similarity: {frame_match['similarity']:.3f}")
        
        return frame_match
    
    def generate(
        self,
        video1_path: str,
        video2_path: str,
        video1_credit_cue: float,
        video2_intro_end_cue: float,
        subtitle1_path: Optional[str] = None,
        subtitle2_path: Optional[str] = None,
        output_file: str = "transition_config.json"
    ) -> Dict:
        """
        Generate transition configuration (hybrid approach)
        
        Logic:
        1. Check if subtitles exist 1 minute before credit
        2. Check if subtitles exist 1 minute after intro ends
        3. If both have subtitles → subtitle match → refine with frame match near subtitle point
        4. If either lacks subtitles → pure frame match → CROSSFADE
        """
        print("\n" + "="*60)
        print("🎬 Hybrid Transition Generator")
        print("="*60)
        
        print(f"\n📹 Video 1: {video1_path}")
        print(f"   Credit cue: {video1_credit_cue}s")
        print(f"📹 Video 2: {video2_path}")
        print(f"   Intro end cue: {video2_intro_end_cue}s")
        
        # Step 1: Parse subtitle files
        print("\n" + "-"*60)
        print("STEP 1: Check subtitle files")
        print("-"*60)
        
        # Auto-detect subtitle files
        if subtitle1_path is None:
            video1_base = Path(video1_path).with_suffix('')
            subtitle1_path = f"{video1_base}.srt"
        
        if subtitle2_path is None:
            video2_base = Path(video2_path).with_suffix('')
            subtitle2_path = f"{video2_base}.srt"
        
        ep1_subtitles = self.subtitle_parser.parse_srt(subtitle1_path)
        ep2_subtitles = self.subtitle_parser.parse_srt(subtitle2_path)
        
        print(f"   Video 1 subtitles: {'✅ Found' if ep1_subtitles else '❌ Not found'} ({len(ep1_subtitles)} entries)")
        print(f"   Video 2 subtitles: {'✅ Found' if ep2_subtitles else '❌ Not found'} ({len(ep2_subtitles)} entries)")
        
        # Step 2: Check if subtitles exist near key points
        print("\n" + "-"*60)
        print("STEP 2: Check subtitles near key points")
        print("-"*60)
        
        has_ep1_subs, ep1_nearby = self.check_subtitles_near_point(
            ep1_subtitles,
            video1_credit_cue,
            search_before=60.0,
            search_after=0.0
        )
        
        has_ep2_subs, ep2_nearby = self.check_subtitles_near_point(
            ep2_subtitles,
            video2_intro_end_cue,
            search_before=0.0,
            search_after=60.0
        )
        
        print(f"   1 min before credit: {'✅ Has subtitles' if has_ep1_subs else '❌ No subtitles'} ({len(ep1_nearby)} entries)")
        if has_ep1_subs and ep1_nearby:
            print(f"      Last line: \"{ep1_nearby[-1]['text']}\" @ {ep1_nearby[-1]['end']:.1f}s")
        
        print(f"   1 min after intro ends: {'✅ Has subtitles' if has_ep2_subs else '❌ No subtitles'} ({len(ep2_nearby)} entries)")
        if has_ep2_subs and ep2_nearby:
            print(f"      First line: \"{ep2_nearby[0]['text']}\" @ {ep2_nearby[0]['start']:.1f}s")
        
        # Step 3: Decide which approach to use
        print("\n" + "-"*60)
        print("STEP 3: Decide matching approach")
        print("-"*60)
        
        use_subtitle_matching = has_ep1_subs and has_ep2_subs
        
        if use_subtitle_matching:
            print("   ✅ Decision: Use subtitle matching")
            print("      Reason: Both key points have subtitles nearby")
            method = "subtitle_with_frame_refinement"
        else:
            print("   ⚠️  Decision: Use pure frame matching")
            reason = []
            if not has_ep1_subs:
                reason.append("No subtitles before credit")
            if not has_ep2_subs:
                reason.append("No subtitles after intro ends")
            print(f"      Reason: {', '.join(reason)}")
            method = "frame_only"
        
        # Step 4: Execute matching
        print("\n" + "-"*60)
        print("STEP 4: Execute matching")
        print("-"*60)
        
        if use_subtitle_matching:
            # Subtitle matching approach
            print("\n   📝 Finding subtitle match...")
            subtitle_match = self.find_subtitle_match(
                ep1_subtitles,
                ep2_subtitles,
                video1_credit_cue,
                video2_intro_cue
            )
            
            if subtitle_match:
                print(f"\n   ✅ Found subtitle match!")
                print(f"      Video 1: \"{subtitle_match['ep1_subtitle']['text']}\"")
                print(f"               @ {subtitle_match['ep1_time']:.2f}s")
                print(f"      Video 2: \"{subtitle_match['ep2_subtitle']['text']}\"")
                print(f"               @ {subtitle_match['ep2_time']:.2f}s")
                print(f"      Similarity: {subtitle_match['similarity']:.1%}")
                print(f"      Type: {subtitle_match['match_type']}")
                
                # Find visual seam point near subtitle match
                frame_match = self.find_frame_match_near_subtitle(
                    video1_path,
                    video2_path,
                    subtitle_match,
                    search_window=2.0
                )
                
                if frame_match:
                    # Use precise visual match time
                    v1_time = frame_match['video1_frame']['timestamp']
                    v2_time = frame_match['video2_frame']['timestamp'] + 0.25
                    transition_type = "SEAMLESS" if frame_match['similarity'] >= 0.75 else "CROSSFADE"
                    similarity = frame_match['similarity']
                else:
                    # Fallback: use subtitle time
                    v1_time = subtitle_match['ep1_time']
                    v2_time = subtitle_match['ep2_time']
                    transition_type = "CROSSFADE"
                    similarity = subtitle_match['similarity']
                
                transition_duration = 1.5 if transition_type == "SEAMLESS" else 2.0
                
            else:
                print(f"\n   ⚠️  No subtitle match found, falling back to frame matching")
                use_subtitle_matching = False
        
        if not use_subtitle_matching:
            # Pure frame matching approach (fallback or direct use)
            print("\n   🖼️  Using pure frame matching...")
            
            # Extract frames from video 1 (reduced range: 15s before credit)
            # End extraction 1 second before credit to avoid showing credit during crossfade
            v1_end_time = video1_credit_cue - 1.0  # End 1 second before credit starts
            v1_frames = self.extractor.extract_frames(
                video1_path,
                start_time=max(0, v1_end_time - 15),
                end_time=v1_end_time,
                fps=2,
                prefix="video1"
            )
            
            # Filter content frames
            v1_content = [f for f in v1_frames if not self.extractor.is_black_or_text_frame(f['path'])]
            v1_frames_to_use = [v1_content[-1]] if v1_content else v1_frames[-1:]
            
            # Extract frames from video 2 (reduced range: 15s after intro ends)
            v2_frames = self.extractor.extract_frames(
                video2_path,
                start_time=video2_intro_end_cue,
                end_time=video2_intro_end_cue + 15,
                fps=2,
                prefix="video2"
            )
            
            # Find match
            frame_match = self.matcher.find_best_match(
                v1_frames_to_use,
                v2_frames,
                threshold=0.65,
                avoid_identical=True
            )
            
            if frame_match:
                v1_time = frame_match['video1_frame']['timestamp']
                v2_time = frame_match['video2_frame']['timestamp'] + 0.25
                similarity = frame_match['similarity']
                transition_type = "CROSSFADE"  # Always use CROSSFADE when no subtitles
                transition_duration = 1.0  # 1 second crossfade
                print(f"      ✅ Found frame match")
                print(f"         Video 1: {v1_time:.2f}s")
                print(f"         Video 2: {v2_time:.2f}s")
                print(f"         Similarity: {similarity:.3f}")
            else:
                # Complete failure, use defaults
                v1_time = video1_credit_cue - 0.5
                v2_time = video2_intro_end_cue
                similarity = 0.0
                transition_type = "CROSSFADE"
                transition_duration = 1.0  # 1 second crossfade
                print(f"      ⚠️  No match found, using defaults")
        
        # Step 5: Generate configuration
        print("\n" + "-"*60)
        print("STEP 5: Generate transition configuration")
        print("-"*60)
        
        transition_config = {
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            
            "video1": {
                "path": video1_path,
                "credit_cue_point": video1_credit_cue,
                "transition_time": v1_time,
                "has_subtitles": has_ep1_subs
            },
            
            "video2": {
                "path": video2_path,
                "intro_end_cue_point": video2_intro_end_cue,
                "start_time": v2_time,
                "has_subtitles": has_ep2_subs
            },
            
            "transition": {
                "type": transition_type,
                "duration": transition_duration,
                "similarity_score": similarity,
                "method": method,
                "used_subtitles": use_subtitle_matching
            },
            
            "prebuffer": {
                "start_time": max(0, video1_credit_cue - 30),
                "min_buffer_duration": 10
            }
        }
        
        # Save config
        with open(output_file, 'w') as f:
            json.dump(transition_config, f, indent=2)
        
        print(f"\n✅ Configuration saved: {output_file}")
        
        # Print summary
        print("\n" + "="*60)
        print("📊 Transition Summary")
        print("="*60)
        
        print(f"\n🎯 Method: {method}")
        print(f"   Transition type: {transition_type}")
        print(f"   Duration: {transition_duration}s")
        print(f"   Similarity: {similarity:.3f}")
        print(f"   Used subtitles: {'Yes' if use_subtitle_matching else 'No'}")
        
        print(f"\n⏱️  Timing:")
        print(f"   Video 1 ends: {v1_time:.2f}s")
        print(f"   Video 2 starts: {v2_time:.2f}s")
        
        print(f"\n🎬 Playback flow:")
        print(f"   1. Video 1 plays until {v1_time:.2f}s")
        print(f"   2. Transition ({transition_type}, {transition_duration}s)")
        print(f"   3. Video 2 starts from {v2_time:.2f}s")
        
        print("\n" + "="*60)
        
        return transition_config


def main():
    """Main function"""
    generator = HybridTransitionGenerator()
    
    config = generator.generate(
        video1_path="video/video1.MP4",
        video2_path="video/video2.MP4",
        video1_credit_cue=232.0,  # 3:52
        video2_intro_end_cue=28.0,  # 0:28
        subtitle1_path="video/video1.srt",
        subtitle2_path="video/video2.srt",
        output_file="transition_config.json"
    )
    
    print("\n✨ Done! Open player.html in browser to see the result")


if __name__ == "__main__":
    main()
