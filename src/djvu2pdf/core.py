"""Core DJVU to PDF conversion logic."""

import os
from pathlib import Path
from typing import List, Optional, Literal
from io import BytesIO

import djvu.decode as djvu_decode
from PIL import Image


class ConversionError(Exception):
    """Raised when DJVU to PDF conversion fails."""
    pass


# Quality presets for PDF compression
QUALITY_PRESETS = {
    "high": {"quality": 95, "optimize": True},
    "medium": {"quality": 85, "optimize": True},
    "low": {"quality": 75, "optimize": True},
}

QualityLevel = Literal["high", "medium", "low"]
RotationAngle = Literal[0, 90, 180, 270]


def find_djvu_files(folder_path: str) -> List[Path]:
    """
    Find all .djvu files in the specified folder (non-recursive).

    Args:
        folder_path: Path to the folder to search

    Returns:
        List of Path objects for .djvu files, sorted alphabetically
    """
    folder = Path(folder_path)
    if not folder.is_dir():
        raise ValueError(f"Not a valid directory: {folder_path}")

    djvu_files = sorted(folder.glob("*.djvu"))
    return djvu_files


def render_djvu_page(page: djvu_decode.Page) -> Image.Image:
    """
    Render a single DJVU page to a PIL Image.

    Args:
        page: DJVU page object

    Returns:
        PIL Image object
    """
    # Decode the page
    page_job = page.decode(wait=True)

    # Get page dimensions
    width = page.width
    height = page.height

    # Create rendering parameters
    render_mode = djvu_decode.RENDER_COLOR
    pixel_format = djvu_decode.PixelFormatRgb()

    # Create a rectangle representing the full page
    page_rect = (0, 0, width, height)

    # Render the page and get the image data
    image_data = page_job.render(
        render_mode,
        page_rect,
        page_rect,
        pixel_format
    )

    # Convert to PIL Image
    image = Image.frombytes("RGB", (width, height), image_data)

    return image


def rotate_image(image: Image.Image, angle: RotationAngle) -> Image.Image:
    """
    Rotate an image by the specified angle.

    Args:
        image: PIL Image object
        angle: Rotation angle (0, 90, 180, 270)

    Returns:
        Rotated PIL Image object
    """
    if angle == 0:
        return image
    elif angle == 90:
        return image.rotate(90, expand=True)
    elif angle == 180:
        return image.rotate(180, expand=True)
    elif angle == 270:
        return image.rotate(270, expand=True)
    else:
        return image


def flip_image(image: Image.Image, flip_horizontal: bool, flip_vertical: bool) -> Image.Image:
    """
    Flip an image horizontally and/or vertically.

    Args:
        image: PIL Image object
        flip_horizontal: If True, flip left-to-right
        flip_vertical: If True, flip top-to-bottom

    Returns:
        Flipped PIL Image object
    """
    result = image
    if flip_horizontal:
        result = result.transpose(Image.FLIP_LEFT_RIGHT)
    if flip_vertical:
        result = result.transpose(Image.FLIP_TOP_BOTTOM)
    return result


def resize_image(
    image: Image.Image,
    max_width: Optional[int] = None,
    max_height: Optional[int] = None,
    keep_ratio: bool = True
) -> Image.Image:
    """
    Resize an image to fit within max_width and max_height constraints.

    Args:
        image: PIL Image object
        max_width: Maximum width in pixels (None = no limit)
        max_height: Maximum height in pixels (None = no limit)
        keep_ratio: If True, maintain aspect ratio; if False, stretch to exact dimensions

    Returns:
        Resized PIL Image object
    """
    if max_width is None and max_height is None:
        return image

    current_width, current_height = image.size

    # If no constraints, return original
    if max_width is None and max_height is None:
        return image

    if keep_ratio:
        # Calculate scaling factor to fit within constraints
        scale_width = max_width / current_width if max_width else float('inf')
        scale_height = max_height / current_height if max_height else float('inf')

        # Use the smaller scale to ensure we fit within both constraints
        scale = min(scale_width, scale_height)

        # Only resize if we need to scale down
        if scale < 1.0:
            new_width = int(current_width * scale)
            new_height = int(current_height * scale)
            return image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        else:
            return image
    else:
        # Stretch to exact dimensions
        new_width = max_width if max_width else current_width
        new_height = max_height if max_height else current_height
        return image.resize((new_width, new_height), Image.Resampling.LANCZOS)


def split_double_page(image: Image.Image) -> List[Image.Image]:
    """
    Split a double-page image into two separate pages if it's wider than tall.

    Args:
        image: PIL Image object

    Returns:
        List containing either [original_image] or [right_page, left_page]
    """
    width, height = image.size

    # If width >= height, it's likely a double-page scan
    if width >= height:
        # Split down the middle
        mid = width // 2

        # Right page (first in reading order for most books)
        right_page = image.crop((mid, 0, width, height))

        # Left page
        left_page = image.crop((0, 0, mid, height))

        return [right_page, left_page]
    else:
        # Single page - return as-is
        return [image]


def convert_djvu_to_images(
    djvu_path: str,
    split_pages: bool = True,
    rotation: RotationAngle = 0,
    flip_horizontal: bool = False,
    flip_vertical: bool = False,
    max_width: Optional[int] = None,
    max_height: Optional[int] = None,
    keep_ratio: bool = True
) -> List[Image.Image]:
    """
    Convert all pages from a DJVU file to PIL Images.

    Args:
        djvu_path: Path to the DJVU file
        split_pages: If True, split double-page scans (width >= height) into two pages
        rotation: Rotation angle to apply (0, 90, 180, 270)
        flip_horizontal: If True, flip image left-to-right
        flip_vertical: If True, flip image top-to-bottom
        max_width: Maximum width in pixels (None = no limit)
        max_height: Maximum height in pixels (None = no limit)
        keep_ratio: If True, maintain aspect ratio when resizing

    Returns:
        List of PIL Image objects, one per page

    Raises:
        ConversionError: If the DJVU file cannot be processed
    """
    try:
        context = djvu_decode.Context()
        document = context.new_document(djvu_decode.FileURI(djvu_path))
        document.decoding_job.wait()

        images = []

        for page_num in range(len(document.pages)):
            page = document.pages[page_num]
            try:
                image = render_djvu_page(page)

                # Apply rotation first
                if rotation != 0:
                    image = rotate_image(image, rotation)

                # Apply flips
                if flip_horizontal or flip_vertical:
                    image = flip_image(image, flip_horizontal, flip_vertical)

                # Split double pages if enabled (after rotation/flip)
                if split_pages:
                    page_images = split_double_page(image)
                else:
                    page_images = [image]

                # Resize pages if needed (after splitting)
                if max_width is not None or max_height is not None:
                    page_images = [
                        resize_image(img, max_width, max_height, keep_ratio)
                        for img in page_images
                    ]

                images.extend(page_images)

            except Exception as e:
                raise ConversionError(f"Failed to render page {page_num + 1} of {djvu_path}: {e}")

        if not images:
            raise ConversionError(f"No pages found in {djvu_path}")

        return images

    except Exception as e:
        if isinstance(e, ConversionError):
            raise
        raise ConversionError(f"Failed to process DJVU file {djvu_path}: {e}")


def compress_image(image: Image.Image, quality: QualityLevel = "medium") -> BytesIO:
    """
    Compress an image using JPEG compression and return as BytesIO.

    Args:
        image: PIL Image object
        quality: Quality level ("high", "medium", or "low")

    Returns:
        BytesIO buffer containing compressed JPEG image
    """
    quality_settings = QUALITY_PRESETS[quality]

    # Create a buffer for JPEG compression
    buffer = BytesIO()

    # Convert to RGB (required for JPEG)
    rgb_image = image.convert("RGB")

    # Save as JPEG to buffer with compression
    rgb_image.save(
        buffer,
        format="JPEG",
        quality=quality_settings["quality"],
        optimize=quality_settings["optimize"]
    )

    buffer.seek(0)
    return buffer


def convert_folder_to_pdf(
    folder_path: str,
    output_path: Optional[str] = None,
    quality: QualityLevel = "medium",
    split_pages: bool = True,
    rotation: RotationAngle = 0,
    flip_horizontal: bool = False,
    flip_vertical: bool = False,
    max_width: Optional[int] = None,
    max_height: Optional[int] = None,
    keep_ratio: bool = True
) -> str:
    """
    Convert all DJVU files in a folder to a single PDF.

    Args:
        folder_path: Path to folder containing DJVU files
        output_path: Optional custom output path. If None, creates <folder_name>.pdf
                    in the same directory as the folder
        quality: Quality level for PDF compression ("high", "medium", or "low")
        split_pages: If True, split double-page scans (width >= height) into two pages
        rotation: Rotation angle to apply to all pages (0, 90, 180, 270)
        flip_horizontal: If True, flip all images left-to-right
        flip_vertical: If True, flip all images top-to-bottom
        max_width: Maximum width in pixels (None = no limit)
        max_height: Maximum height in pixels (None = no limit)
        keep_ratio: If True, maintain aspect ratio when resizing

    Returns:
        Path to the created PDF file

    Raises:
        ValueError: If folder_path is invalid or contains no DJVU files
        ConversionError: If conversion fails
    """
    folder = Path(folder_path)

    # Find all DJVU files
    djvu_files = find_djvu_files(folder_path)

    if not djvu_files:
        raise ValueError(f"No .djvu files found in {folder_path}")

    # Determine output path
    if output_path is None:
        output_path = folder.parent / f"{folder.name}.pdf"
    else:
        output_path = Path(output_path)

    # Collect all images from all DJVU files
    all_images = []

    for djvu_file in djvu_files:
        try:
            images = convert_djvu_to_images(
                str(djvu_file),
                split_pages=split_pages,
                rotation=rotation,
                flip_horizontal=flip_horizontal,
                flip_vertical=flip_vertical,
                max_width=max_width,
                max_height=max_height,
                keep_ratio=keep_ratio
            )
            all_images.extend(images)
        except ConversionError as e:
            raise ConversionError(f"Error processing {djvu_file.name}: {e}")

    if not all_images:
        raise ConversionError("No pages extracted from DJVU files")

    # Compress and convert all images to RGB mode
    try:
        compressed_buffers = []
        for img in all_images:
            buffer = compress_image(img, quality)
            # Load the compressed JPEG from buffer
            compressed_img = Image.open(buffer)
            # Keep buffer alive
            compressed_img._buffer = buffer
            compressed_buffers.append(compressed_img)

        # Save all images as a single PDF
        first_image = compressed_buffers[0]
        remaining_images = compressed_buffers[1:] if len(compressed_buffers) > 1 else []

        # Save as PDF with quality settings
        quality_settings = QUALITY_PRESETS[quality]
        first_image.save(
            output_path,
            "PDF",
            save_all=True,
            append_images=remaining_images,
            quality=quality_settings["quality"],
            optimize=quality_settings["optimize"]
        )

        return str(output_path)

    except Exception as e:
        raise ConversionError(f"Failed to create PDF: {e}")
