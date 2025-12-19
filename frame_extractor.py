"""
Frame Extractor Module
Extracts frames from videos at specified timestamps using FFmpeg
"""

import subprocess
import os
from pathlib import Path
from typing import List, Dict
import json
import cv2
import numpy as np


class FrameExtractor:
    def __init__(self, output_dir: str = "frames"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def is_black_or_text_frame(self, frame_path: str, black_threshold: float = 0.15) -> bool:
        """
        Check if frame is mostly black or contains text overlay (like credits).
        
        Args:
            frame_path: Path to frame image
            black_threshold: Threshold for considering frame as black (0-1)
            
        Returns:
            True if frame is black or has text overlay
        """
        try:
            img = cv2.imread(frame_path)
            if img is None:
                return False
            
            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Calculate mean brightness (0-255)
            mean_brightness = np.mean(gray) / 255.0
            
            # If mean brightness is very low, it's likely a black frame or credits
            if mean_brightness < black_threshold:
                return True
            
            # Check if frame has very uniform color (typical of text overlays)
            std_dev = np.std(gray) / 255.0
            if std_dev < 0.1:  # Very uniform, likely text on black
                return True
            
            return False
        except Exception as e:
            print(f"      Warning: Could not analyze frame {frame_path}: {e}")
            return False
        
    def extract_frames(
        self,
        video_path: str,
        start_time: float,
        end_time: float,
        fps: int = 2,
        prefix: str = "frame"
    ) -> List[Dict]:
        """
        Extract frames from video within time range.
        
        Args:
            video_path: Path to video file
            start_time: Start timestamp in seconds
            end_time: End timestamp in seconds
            fps: Frames per second to extract
            prefix: Prefix for output frame files
            
        Returns:
            List of frame info dictionaries with timestamp, path, etc.
        """
        print(f"\n🎬 Extracting frames from {video_path}")
        print(f"   Time range: {start_time}s - {end_time}s")
        print(f"   FPS: {fps}")
        
        # Create subdirectory for this video
        video_name = Path(video_path).stem
        video_output_dir = self.output_dir / video_name
        video_output_dir.mkdir(exist_ok=True)
        
        # Output pattern
        output_pattern = str(video_output_dir / f"{prefix}_%04d.jpg")
        
        # FFmpeg command to extract frames
        command = [
            'ffmpeg',
            '-ss', str(start_time),  # Start time
            '-to', str(end_time),     # End time
            '-i', video_path,         # Input file
            '-vf', f'fps={fps}',      # Filter: set fps
            '-q:v', '2',              # High quality (2-5 is good, 2 is highest)
            '-f', 'image2',           # Force image format
            output_pattern,
            '-y'                      # Overwrite existing files
        ]
        
        try:
            # Run FFmpeg
            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
            
            # Collect extracted frames
            frames = []
            frame_files = sorted(video_output_dir.glob(f"{prefix}_*.jpg"))
            
            for i, frame_path in enumerate(frame_files):
                timestamp = start_time + (i / fps)
                frames.append({
                    'index': i,
                    'timestamp': timestamp,
                    'path': str(frame_path),
                    'filename': frame_path.name
                })
            
            print(f"   ✅ Extracted {len(frames)} frames")
            return frames
            
        except subprocess.CalledProcessError as e:
            print(f"   ❌ Error extracting frames: {e.stderr}")
            raise
        except Exception as e:
            print(f"   ❌ Unexpected error: {str(e)}")
            raise

    def get_video_info(self, video_path: str) -> Dict:
        """Get video metadata using ffprobe"""
        command = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            video_path
        ]
        
        try:
            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
            return json.loads(result.stdout)
        except Exception as e:
            print(f"Error getting video info: {str(e)}")
            return {}


if __name__ == "__main__":
    # Test the frame extractor
    extractor = FrameExtractor()
    
    # Extract frames from video 1 (around credit cue point at 35s)
    video1_frames = extractor.extract_frames(
        "video/video1.mp4",
        start_time=30.0,
        end_time=35.0,
        fps=2,
        prefix="video1"
    )
    
    # Extract frames from video 2 (around intro cue point at 2s)
    video2_frames = extractor.extract_frames(
        "video/video2.mp4",
        start_time=0.0,
        end_time=5.0,
        fps=2,
        prefix="video2"
    )
    
    print(f"\n📊 Summary:")
    print(f"   Video 1: {len(video1_frames)} frames")
    print(f"   Video 2: {len(video2_frames)} frames")

