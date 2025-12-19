"""
Frame Matcher Module
Uses AI/ML to find matching frames between two video segments
"""

import numpy as np
from PIL import Image
import imagehash
from typing import List, Dict, Optional, Tuple
import cv2

try:
    import torch
    import torchvision.models as models
    import torchvision.transforms as transforms
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    print("⚠️  PyTorch not available, using perceptual hash only")


class FrameMatcher:
    def __init__(self, method: str = "auto"):
        """
        Initialize frame matcher.
        
        Args:
            method: 'perceptual' for fast hash-based, 'deep' for deep learning,
                   'auto' to use deep learning if available
        """
        self.method = method
        
        if method in ["deep", "auto"] and TORCH_AVAILABLE:
            self._init_deep_learning_model()
            self.method = "deep"
            print("✅ Using Deep Learning frame matching (ResNet50)")
        else:
            self.method = "perceptual"
            print("✅ Using Perceptual Hash frame matching")
    
    def _init_deep_learning_model(self):
        """Initialize ResNet50 for feature extraction"""
        # Load pre-trained ResNet50
        self.model = models.resnet50(pretrained=True)
        self.model.eval()
        
        # Remove final classification layer to get features
        self.feature_extractor = torch.nn.Sequential(
            *list(self.model.children())[:-1]
        )
        
        # Image preprocessing
        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            )
        ])
        
        # Move to GPU if available
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.feature_extractor.to(self.device)
    
    def extract_perceptual_hash(self, frame_path: str) -> str:
        """Compute perceptual hash for frame"""
        image = Image.open(frame_path)
        # Use average hash (fast) - can also try phash (more accurate)
        return str(imagehash.average_hash(image, hash_size=16))
    
    def compare_hashes(self, hash1: str, hash2: str) -> float:
        """Compare two perceptual hashes, return similarity 0-1"""
        h1 = imagehash.hex_to_hash(hash1)
        h2 = imagehash.hex_to_hash(hash2)
        distance = h1 - h2
        
        # Convert Hamming distance to similarity
        # hash_size=16 means 256 bits
        max_distance = 256
        similarity = 1 - (distance / max_distance)
        return similarity
    
    def extract_deep_features(self, frame_path: str) -> np.ndarray:
        """Extract deep learning features from frame"""
        image = Image.open(frame_path).convert('RGB')
        image_tensor = self.transform(image).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            features = self.feature_extractor(image_tensor)
        
        return features.cpu().squeeze().numpy()
    
    def compute_cosine_similarity(
        self,
        features1: np.ndarray,
        features2: np.ndarray
    ) -> float:
        """Compute cosine similarity between feature vectors"""
        dot_product = np.dot(features1, features2)
        norm1 = np.linalg.norm(features1)
        norm2 = np.linalg.norm(features2)
        similarity = dot_product / (norm1 * norm2)
        return float(similarity)
    
    def compute_structural_similarity(
        self,
        frame1_path: str,
        frame2_path: str
    ) -> float:
        """Compute SSIM (Structural Similarity Index) between two frames"""
        # Read images
        img1 = cv2.imread(frame1_path)
        img2 = cv2.imread(frame2_path)
        
        # Resize to same dimensions if needed
        if img1.shape != img2.shape:
            img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))
        
        # Convert to grayscale
        gray1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
        gray2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)
        
        # Compute SSIM
        from scipy.signal import correlate2d
        
        # Simple SSIM implementation
        C1 = (0.01 * 255) ** 2
        C2 = (0.03 * 255) ** 2
        
        mu1 = cv2.GaussianBlur(gray1.astype(float), (11, 11), 1.5)
        mu2 = cv2.GaussianBlur(gray2.astype(float), (11, 11), 1.5)
        
        mu1_sq = mu1 ** 2
        mu2_sq = mu2 ** 2
        mu1_mu2 = mu1 * mu2
        
        sigma1_sq = cv2.GaussianBlur(gray1.astype(float) ** 2, (11, 11), 1.5) - mu1_sq
        sigma2_sq = cv2.GaussianBlur(gray2.astype(float) ** 2, (11, 11), 1.5) - mu2_sq
        sigma12 = cv2.GaussianBlur(gray1.astype(float) * gray2.astype(float), (11, 11), 1.5) - mu1_mu2
        
        ssim_map = ((2 * mu1_mu2 + C1) * (2 * sigma12 + C2)) / \
                   ((mu1_sq + mu2_sq + C1) * (sigma1_sq + sigma2_sq + C2))
        
        return float(np.mean(ssim_map))
    
    def find_best_match(
        self,
        video1_frames: List[Dict],
        video2_frames: List[Dict],
        threshold: float = 0.75,
        avoid_identical: bool = True  # New parameter to avoid 100% matches
    ) -> Optional[Dict]:
        """
        Find best matching frame pair between two video segments.
        
        Args:
            video1_frames: List of frame info from video 1
            video2_frames: List of frame info from video 2
            threshold: Minimum similarity score to consider a match
            avoid_identical: If True, skip perfect matches (likely black screens or duplicates)
            
        Returns:
            Match info dict if good match found, None otherwise
        """
        print(f"\n🔍 Finding best frame match using {self.method} method...")
        print(f"   Comparing {len(video1_frames)} × {len(video2_frames)} = {len(video1_frames) * len(video2_frames)} frame pairs")
        
        best_match = None
        best_similarity = 0.0
        
        if self.method == "perceptual":
            # Fast perceptual hash method
            print("   Computing perceptual hashes...")
            v1_hashes = [self.extract_perceptual_hash(f['path']) for f in video1_frames]
            v2_hashes = [self.extract_perceptual_hash(f['path']) for f in video2_frames]
            
            print("   Comparing hashes...")
            for i, (frame1, hash1) in enumerate(zip(video1_frames, v1_hashes)):
                for j, (frame2, hash2) in enumerate(zip(video2_frames, v2_hashes)):
                    similarity = self.compare_hashes(hash1, hash2)
                    
                    # Skip identical frames (black screens, duplicates, or recaps)
                    if avoid_identical and similarity > 0.98:
                        print(f"   ⏭️  Skipping near-identical match: {similarity:.3f} (v1[{i}] @ {frame1['timestamp']:.1f}s ↔ v2[{j}] @ {frame2['timestamp']:.1f}s)")
                        continue
                    
                    if similarity > best_similarity:
                        best_similarity = similarity
                        best_match = {
                            'video1_frame': frame1,
                            'video2_frame': frame2,
                            'similarity': similarity,
                            'method': 'perceptual_hash'
                        }
                        print(f"   📈 New best match: {similarity:.3f} (v1[{i}] @ {frame1['timestamp']:.1f}s ↔ v2[{j}] @ {frame2['timestamp']:.1f}s)")
        
        elif self.method == "deep":
            # Deep learning method
            print("   Extracting deep features from video 1...")
            v1_features = [self.extract_deep_features(f['path']) for f in video1_frames]
            
            print("   Extracting deep features from video 2...")
            v2_features = [self.extract_deep_features(f['path']) for f in video2_frames]
            
            print("   Computing similarities...")
            for i, (frame1, feat1) in enumerate(zip(video1_frames, v1_features)):
                for j, (frame2, feat2) in enumerate(zip(video2_frames, v2_features)):
                    similarity = self.compute_cosine_similarity(feat1, feat2)
                    
                    if similarity > best_similarity:
                        best_similarity = similarity
                        best_match = {
                            'video1_frame': frame1,
                            'video2_frame': frame2,
                            'similarity': similarity,
                            'method': 'deep_learning'
                        }
                        print(f"   📈 New best match: {similarity:.3f} (v1[{i}] @ {frame1['timestamp']:.1f}s ↔ v2[{j}] @ {frame2['timestamp']:.1f}s)")
        
        # Determine transition type
        if best_match and best_similarity >= threshold:
            best_match['transition_type'] = 'SEAMLESS'
            print(f"\n   ✅ SEAMLESS transition found! Similarity: {best_similarity:.3f}")
        elif best_match:
            best_match['transition_type'] = 'CROSSFADE'
            print(f"\n   ⚠️  No strong match (similarity: {best_similarity:.3f} < {threshold})")
            print(f"   → Using CROSSFADE transition")
        else:
            print(f"\n   ❌ No match found, using default CROSSFADE")
            # Default to crossfade at cue points
            best_match = {
                'video1_frame': video1_frames[-1] if video1_frames else None,
                'video2_frame': video2_frames[0] if video2_frames else None,
                'similarity': 0.0,
                'transition_type': 'CROSSFADE',
                'method': 'default'
            }
        
        return best_match


if __name__ == "__main__":
    # Test the frame matcher
    from frame_extractor import FrameExtractor
    
    extractor = FrameExtractor()
    
    # Extract frames
    video1_frames = extractor.extract_frames(
        "video/video1.mp4",
        start_time=30.0,
        end_time=35.0,
        fps=2,
        prefix="video1"
    )
    
    video2_frames = extractor.extract_frames(
        "video/video2.mp4",
        start_time=0.0,
        end_time=5.0,
        fps=2,
        prefix="video2"
    )
    
    # Find matching frames
    matcher = FrameMatcher(method="auto")
    match = matcher.find_best_match(video1_frames, video2_frames, threshold=0.75)
    
    if match:
        print(f"\n🎯 Best Match Found:")
        print(f"   Video 1: {match['video1_frame']['path']} @ {match['video1_frame']['timestamp']}s")
        print(f"   Video 2: {match['video2_frame']['path']} @ {match['video2_frame']['timestamp']}s")
        print(f"   Similarity: {match['similarity']:.3f}")
        print(f"   Type: {match['transition_type']}")

