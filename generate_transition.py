"""
Generate Transition Metadata
Main script to process videos and generate transition configuration
"""

import json
from pathlib import Path
from datetime import datetime
from frame_extractor import FrameExtractor
from frame_matcher import FrameMatcher


class TransitionGenerator:
    def __init__(self):
        self.extractor = FrameExtractor()
        self.matcher = FrameMatcher(method="auto")
    
    def generate(
        self,
        video1_path: str,
        video2_path: str,
        video1_credit_cue: float,
        video2_intro_cue: float,
        output_file: str = "transition_config.json"
    ):
        """
        Generate complete transition metadata for video pair.
        
        Args:
            video1_path: Path to first video
            video2_path: Path to second video
            video1_credit_cue: Credit start time in video 1 (seconds)
            video2_intro_cue: Content start time in video 2 (seconds)
            output_file: Output JSON file path
        """
        print("\n" + "="*60)
        print("🎬 SEAMLESS TRANSITION GENERATOR")
        print("="*60)
        
        print(f"\n📹 Video 1: {video1_path}")
        print(f"   Credit cue point: {video1_credit_cue}s")
        print(f"\n📹 Video 2: {video2_path}")
        print(f"   Intro cue point: {video2_intro_cue}s")
        
        # Step 1: Extract frames from video 1 before credits to find last content frame
        print("\n" + "-"*60)
        print("STEP 1: Extract frames from Video 1 (before credits)")
        print("-"*60)
        
        # Extract multiple frames before credits to find the last content frame
        v1_start = max(0, video1_credit_cue - 10)  # Last 10 seconds before credits
        v1_end = video1_credit_cue
        
        video1_frames_all = self.extractor.extract_frames(
            video1_path,
            start_time=v1_start,
            end_time=v1_end,
            fps=3,  # 3 FPS to capture different frames
            prefix="video1"
        )
        
        # Filter out black/text frames and find the last content frame
        video1_content_frames = []
        for frame in video1_frames_all:
            is_black = self.extractor.is_black_or_text_frame(frame['path'])
            if not is_black:
                video1_content_frames.append(frame)
                print(f"      Content frame at {frame['timestamp']:.2f}s")
            else:
                print(f"      ⏭️  Skipping black/text frame at {frame['timestamp']:.2f}s")
        
        # Use the last content frame as the endpoint
        if video1_content_frames:
            video1_endpoint = video1_content_frames[-1]
            video1_frames = [video1_endpoint]
            print(f"   ✅ Found {len(video1_content_frames)} content frames")
            print(f"   ✅ Using last content frame at {video1_endpoint['timestamp']:.2f}s as Video 1 endpoint")
        elif video1_frames_all:
            # Fallback: use the last frame even if it's black
            video1_endpoint = video1_frames_all[-1]
            video1_frames = [video1_endpoint]
            print(f"   ⚠️  All frames are black/text, using last frame at {video1_endpoint['timestamp']:.2f}s")
        else:
            print(f"   ❌ No frames extracted!")
            return None
        
        # Step 2: Extract frames from video 2 (WIDE search range) to find best match
        print("\n" + "-"*60)
        print("STEP 2: Extract frames from Video 2 (wide search range)")
        print("-"*60)
        
        # Much wider search range to find the right continuation point
        v2_start = max(0, video2_intro_cue - 10)  # Search 10s before intro cue
        v2_end = video2_intro_cue + 30  # Search 30s after intro cue (wide range)
        
        video2_frames = self.extractor.extract_frames(
            video2_path,
            start_time=v2_start,
            end_time=v2_end,
            fps=4,  # Higher FPS (4 FPS) for more precise matching
            prefix="video2"
        )
        
        # Step 3: Find best matching frame in video 2
        print("\n" + "-"*60)
        print("STEP 3: Find best matching frame in Video 2")
        print("-"*60)
        
        match = self.matcher.find_best_match(
            video1_frames,
            video2_frames,
            threshold=0.65,  # Lower threshold to cast wider net
            avoid_identical=True  # Skip 100% identical frames (black screens, etc.)
        )
        
        # Step 4: Generate transition metadata
        print("\n" + "-"*60)
        print("STEP 4: Generate transition metadata")
        print("-"*60)
        
        if match:
            # Video 1 ends at the credit cue point
            v1_transition_time = match['video1_frame']['timestamp']
            
            # Video 2 starts right after the matched frame for content continuation
            v2_match_time = match['video2_frame']['timestamp']
            v2_start_time = v2_match_time + 0.25  # Start 0.25s after the match for smooth continuation
            
            print(f"\n   ✅ Match found!")
            print(f"      Video 1 endpoint: {v1_transition_time:.2f}s")
            print(f"      Video 2 match frame: {v2_match_time:.2f}s")
            print(f"      Video 2 will start at: {v2_start_time:.2f}s (continuing after match)")
            print(f"      Similarity: {match['similarity']:.3f}")
            
            transition_config = {
                "version": "1.0",
                "created_at": datetime.now().isoformat(),
                
                "video1": {
                    "path": video1_path,
                    "credit_cue_point": video1_credit_cue,
                    "transition_time": v1_transition_time,
                    "transition_frame": match['video1_frame']['path']
                },
                
                "video2": {
                    "path": video2_path,
                    "intro_cue_point": video2_intro_cue,
                    "match_frame_time": v2_match_time,
                    "start_time": v2_start_time,
                    "start_frame": match['video2_frame']['path']
                },
                
                "transition": {
                    "type": "FADE_IN_FROM_BLACK",
                    "duration": 1.0,  # 1 second fade-in
                    "similarity_score": match['similarity'],
                    "method": match['method']
                },
                
                "prebuffer": {
                    "start_time": max(0, video1_credit_cue - 30),
                    "min_buffer_duration": 10
                }
            }
        else:
            # Fallback if no good match
            v1_transition_time = video1_credit_cue - 0.5
            v2_start_time = video2_intro_cue
            print(f"\n   ⚠️  No good match found, using default cue points")
            
            transition_config = {
                "version": "1.0",
                "created_at": datetime.now().isoformat(),
                
                "video1": {
                    "path": video1_path,
                    "credit_cue_point": video1_credit_cue,
                    "transition_time": v1_transition_time,
                    "transition_frame": None
                },
                
                "video2": {
                    "path": video2_path,
                    "intro_cue_point": video2_intro_cue,
                    "match_frame_time": None,
                    "start_time": v2_start_time,
                    "start_frame": None
                },
                
                "transition": {
                    "type": "FADE_IN_FROM_BLACK",
                    "duration": 1.0,
                    "similarity_score": 0.0,
                    "method": 'default'
                },
                
                "prebuffer": {
                    "start_time": max(0, video1_credit_cue - 30),
                    "min_buffer_duration": 10
                }
            }
        
        # Save to JSON file
        output_path = Path(output_file)
        with open(output_path, 'w') as f:
            json.dump(transition_config, f, indent=2)
        
        print(f"\n✅ Transition configuration saved to: {output_file}")
        
        # Print summary
        print("\n" + "="*60)
        print("📊 TRANSITION SUMMARY")
        print("="*60)
        
        if match:
            print(f"\n🎯 Transition Type: {match['transition_type']}")
            print(f"   Similarity Score: {match['similarity']:.3f}")
            print(f"   Method: {match['method']}")
            
            print(f"\n⏱️  Timing:")
            print(f"   Video 1 ends at: {v1_transition_time:.2f}s")
            print(f"   Video 2 match frame: {v2_match_time:.2f}s")
            print(f"   Video 2 starts at: {v2_start_time:.2f}s (continues from match)")
            print(f"   Crossfade duration: {transition_config['transition']['duration']}s")
            
            print(f"\n🎬 Playback Flow:")
            print(f"   1. Play video 1 normally")
            print(f"   2. At {transition_config['prebuffer']['start_time']:.1f}s: Start pre-buffering video 2")
            print(f"   3. At {v1_transition_time:.2f}s: Begin transition")
            print(f"   4. Crossfade for {transition_config['transition']['duration']}s")
            print(f"   5. Video 2 continues from {v2_start_time:.2f}s (after matched frame)")
            
            if match['transition_type'] == 'SEAMLESS':
                print(f"\n🌟 Seamless transition - content flows continuously!")
            else:
                print(f"\n💫 Crossfade transition - smooth scene change")
        
        print("\n" + "="*60)
        
        return transition_config


def main():
    """Main execution"""
    generator = TransitionGenerator()
    
    # Generate transition between video1 and video2
    config = generator.generate(
        video1_path="video/video1.MP4",
        video2_path="video/video2.MP4",
        video1_credit_cue=232.0,  # 3:52
        video2_intro_cue=10.0,     # 0:10
        output_file="transition_config.json"
    )
    
    print("\n✨ All done! You can now use the transition config with the video player.")
    print("   Next: Open player.html in a browser to see the seamless transition!")


if __name__ == "__main__":
    main()

