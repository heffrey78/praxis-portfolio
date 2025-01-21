import cv2
import numpy as np
from typing import Tuple

def analyze_image_for_text(image_path: str, debug: bool = False) -> Tuple[bool, float]:
    """
    Analyze an image to determine if it contains significant text.
    
    Args:
        image_path: Path to the image file
        debug: If True, shows debug windows with intermediate processing steps
    
    Returns:
        Tuple of (is_text_heavy: bool, text_score: float)
    """
    # Read the image
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image at {image_path}")
    
    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Apply Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    # Apply adaptive thresholding to handle different lighting conditions
    thresh = cv2.adaptiveThreshold(
        blurred, 
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        11,  # Block size
        2    # C constant
    )
    
    # Find contours
    contours, _ = cv2.findContours(
        thresh,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )
    
    # Analyze contours for text-like properties
    text_like_contours = 0
    total_contours = len(contours)
    
    if total_contours == 0:
        return False, 0.0
    
    # Get image dimensions for relative size calculations
    height, width = img.shape[:2]
    img_area = height * width
    
    for contour in contours:
        # Get contour properties
        x, y, w, h = cv2.boundingRect(contour)
        aspect_ratio = float(w) / h if h != 0 else 0
        area = cv2.contourArea(contour)
        rect_area = w * h
        
        # Criteria for text-like contours:
        # 1. Reasonable aspect ratio (not too tall or wide)
        # 2. Not too large relative to image
        # 3. Not too small to be noise
        # 4. Reasonable density (filled area vs bounding box)
        
        is_text_like = (
            0.1 < aspect_ratio < 15 and           # Reasonable aspect ratio
            area < img_area * 0.1 and            # Not too large
            area > 25 and                        # Not too small
            area / rect_area > 0.1               # Reasonable density
        )
        
        if is_text_like:
            text_like_contours += 1
            
            if debug:
                # Draw rectangles around text-like contours
                cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)
    
    # Calculate text score
    text_score = text_like_contours / total_contours
    
    # Show debug visualization if requested
    if debug:
        cv2.imshow('Original', img)
        cv2.imshow('Threshold', thresh)
        cv2.waitKey(0)
        cv2.destroyAllWindows()
    
    # Determine if image is text-heavy based on score
    is_text_heavy = text_score > 0.4
    
    return is_text_heavy, text_score

def main():
    """
    Example usage of the text detection function.
    """
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python script.py <image_path> [--debug]")
        return
    
    image_path = sys.argv[1]
    debug_mode = "--debug" in sys.argv
    
    try:
        is_text, score = analyze_image_for_text(image_path, debug=debug_mode)
        print(f"Analysis Results:")
        print(f"Text-heavy image: {is_text}")
        print(f"Text score: {score:.2f}")
    except Exception as e:
        print(f"Error analyzing image: {e}")

if __name__ == "__main__":
    main()