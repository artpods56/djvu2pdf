"""Tests for core DJVU to PDF conversion logic."""

import pytest
from pathlib import Path
from PIL import Image

from src.djvu2pdf.core import (
    find_djvu_files,
    convert_djvu_to_images,
    convert_folder_to_pdf,
    ConversionError,
)


# Path to test data
DATA_DIR = Path(__file__).parent.parent / "data"
SAMPLE_DJVU = DATA_DIR / "V_6378_1845_0000-00001.djvu"


class TestFindDjvuFiles:
    """Tests for find_djvu_files function."""

    def test_find_djvu_files_in_data_folder(self):
        """Test finding DJVU files in the data folder."""
        files = find_djvu_files(str(DATA_DIR))

        assert len(files) > 0
        assert all(f.suffix == ".djvu" for f in files)
        # Files should be sorted alphabetically
        assert files == sorted(files)

    def test_find_djvu_files_returns_paths(self):
        """Test that find_djvu_files returns Path objects."""
        files = find_djvu_files(str(DATA_DIR))

        assert all(isinstance(f, Path) for f in files)

    def test_find_djvu_files_invalid_directory(self):
        """Test that invalid directory raises ValueError."""
        with pytest.raises(ValueError, match="Not a valid directory"):
            find_djvu_files("/nonexistent/path")

    def test_find_djvu_files_empty_directory(self, tmp_path):
        """Test finding DJVU files in empty directory."""
        files = find_djvu_files(str(tmp_path))

        assert files == []


class TestConvertDjvuToImages:
    """Tests for convert_djvu_to_images function."""

    def test_convert_single_djvu_file(self):
        """Test converting a single DJVU file to images."""
        if not SAMPLE_DJVU.exists():
            pytest.skip("Sample DJVU file not found")

        images = convert_djvu_to_images(str(SAMPLE_DJVU))

        assert len(images) >= 1
        assert all(isinstance(img, Image.Image) for img in images)

        # Check that images have valid dimensions
        for img in images:
            assert img.width > 0
            assert img.height > 0

    def test_convert_djvu_nonexistent_file(self):
        """Test that converting nonexistent file raises ConversionError."""
        with pytest.raises(ConversionError):
            convert_djvu_to_images("/nonexistent/file.djvu")

    def test_convert_djvu_invalid_file(self, tmp_path):
        """Test that converting invalid DJVU file raises ConversionError."""
        # Create a fake DJVU file
        fake_djvu = tmp_path / "fake.djvu"
        fake_djvu.write_text("This is not a valid DJVU file")

        with pytest.raises(ConversionError):
            convert_djvu_to_images(str(fake_djvu))


class TestConvertFolderToPdf:
    """Tests for convert_folder_to_pdf function."""

    def test_convert_folder_creates_pdf(self, tmp_path):
        """Test that converting a folder creates a PDF file."""
        if not DATA_DIR.exists() or not list(DATA_DIR.glob("*.djvu")):
            pytest.skip("Test data not available")

        # Use a subset of files for faster testing
        test_folder = tmp_path / "test_djvu"
        test_folder.mkdir()

        # Copy first 3 DJVU files to test folder
        djvu_files = sorted(DATA_DIR.glob("*.djvu"))[:3]
        for djvu_file in djvu_files:
            (test_folder / djvu_file.name).write_bytes(djvu_file.read_bytes())

        # Convert folder to PDF
        output_pdf = convert_folder_to_pdf(str(test_folder))

        # Check that PDF was created
        assert Path(output_pdf).exists()
        assert Path(output_pdf).suffix == ".pdf"
        assert Path(output_pdf).stat().st_size > 0

        # Check that PDF is named after the folder
        assert Path(output_pdf).name == f"{test_folder.name}.pdf"

        # Check that PDF is in the parent directory
        assert Path(output_pdf).parent == tmp_path

    def test_convert_folder_with_custom_output_path(self, tmp_path):
        """Test converting folder with custom output path."""
        if not DATA_DIR.exists() or not list(DATA_DIR.glob("*.djvu")):
            pytest.skip("Test data not available")

        # Use a subset of files for faster testing
        test_folder = tmp_path / "test_djvu"
        test_folder.mkdir()

        # Copy first 2 DJVU files
        djvu_files = sorted(DATA_DIR.glob("*.djvu"))[:2]
        for djvu_file in djvu_files:
            (test_folder / djvu_file.name).write_bytes(djvu_file.read_bytes())

        # Custom output path
        custom_output = tmp_path / "custom_name.pdf"

        # Convert folder to PDF
        output_pdf = convert_folder_to_pdf(str(test_folder), str(custom_output))

        # Check that PDF was created at custom path
        assert output_pdf == str(custom_output)
        assert custom_output.exists()
        assert custom_output.stat().st_size > 0

    def test_convert_empty_folder_raises_error(self, tmp_path):
        """Test that converting empty folder raises ValueError."""
        empty_folder = tmp_path / "empty"
        empty_folder.mkdir()

        with pytest.raises(ValueError, match="No .djvu files found"):
            convert_folder_to_pdf(str(empty_folder))

    def test_convert_nonexistent_folder_raises_error(self):
        """Test that converting nonexistent folder raises ValueError."""
        with pytest.raises(ValueError, match="Not a valid directory"):
            convert_folder_to_pdf("/nonexistent/folder")


class TestIntegration:
    """Integration tests with real data."""

    def test_full_conversion_workflow(self, tmp_path):
        """Test complete workflow from folder to PDF."""
        if not DATA_DIR.exists() or not list(DATA_DIR.glob("*.djvu")):
            pytest.skip("Test data not available")

        # Create test folder with subset of DJVU files
        test_folder = tmp_path / "integration_test"
        test_folder.mkdir()

        # Copy first 5 DJVU files for integration test
        djvu_files = sorted(DATA_DIR.glob("*.djvu"))[:5]
        for djvu_file in djvu_files:
            (test_folder / djvu_file.name).write_bytes(djvu_file.read_bytes())

        # Step 1: Find DJVU files
        found_files = find_djvu_files(str(test_folder))
        assert len(found_files) == 5

        # Step 2: Convert to PDF
        output_pdf = convert_folder_to_pdf(str(test_folder))

        # Step 3: Verify output
        assert Path(output_pdf).exists()
        assert Path(output_pdf).suffix == ".pdf"
        assert Path(output_pdf).stat().st_size > 0

        # Verify PDF file format (check magic bytes)
        with open(output_pdf, 'rb') as f:
            header = f.read(5)
            assert header == b'%PDF-'  # PDF files start with this magic number

    def test_alphabetical_ordering(self, tmp_path):
        """Test that DJVU files are processed in alphabetical order."""
        if not DATA_DIR.exists():
            pytest.skip("Test data not available")

        test_folder = tmp_path / "order_test"
        test_folder.mkdir()

        # Copy files with specific names to test ordering
        djvu_files = sorted(DATA_DIR.glob("*.djvu"))[:3]
        for idx, djvu_file in enumerate(djvu_files):
            (test_folder / djvu_file.name).write_bytes(djvu_file.read_bytes())

        # Find files and verify they're sorted
        found_files = find_djvu_files(str(test_folder))
        file_names = [f.name for f in found_files]

        assert file_names == sorted(file_names)
