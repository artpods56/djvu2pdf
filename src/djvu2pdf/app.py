"""PySide6 GUI application for DJVU to PDF conversion."""

import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QProgressBar,
    QComboBox,
    QCheckBox,
    QGroupBox,
    QLineEdit,
)
from PySide6.QtCore import Qt, QThread, Signal

from core import convert_folder_to_pdf, ConversionError, QualityLevel, RotationAngle


class ConversionThread(QThread):
    """Background thread for DJVU to PDF conversion."""

    finished = Signal(str)  # Emits output PDF path on success
    error = Signal(str)  # Emits error message on failure
    progress = Signal(int, int)  # Emits current and total progress

    def __init__(
        self,
        folder_path: str,
        quality: QualityLevel,
        split_pages: bool,
        rotation: RotationAngle,
        flip_horizontal: bool,
        flip_vertical: bool,
        max_width: int | None,
        max_height: int | None,
        keep_ratio: bool
    ):
        super().__init__()
        self.folder_path = folder_path
        self.quality = quality
        self.split_pages = split_pages
        self.rotation = rotation
        self.flip_horizontal = flip_horizontal
        self.flip_vertical = flip_vertical
        self.max_width = max_width
        self.max_height = max_height
        self.keep_ratio = keep_ratio

    def run(self):
        """Run the conversion in a background thread."""
        try:
            output_path = convert_folder_to_pdf(
                self.folder_path,
                quality=self.quality,
                split_pages=self.split_pages,
                rotation=self.rotation,
                flip_horizontal=self.flip_horizontal,
                flip_vertical=self.flip_vertical,
                max_width=self.max_width,
                max_height=self.max_height,
                keep_ratio=self.keep_ratio
            )
            self.finished.emit(output_path)
        except (ValueError, ConversionError) as e:
            self.error.emit(str(e))
        except Exception as e:
            self.error.emit(f"Unexpected error: {e}")


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.conversion_thread = None
        self.init_ui()

    def init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("DJVU → PDF Converter")
        self.setMinimumSize(600, 550)

        # Create central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setSpacing(15)
        layout.setContentsMargins(30, 30, 30, 30)

        # Title label
        title_label = QLabel("DJVU to PDF Converter")
        title_label.setStyleSheet("font-size: 18pt; font-weight: bold;")
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Instructions label
        instructions = QLabel(
            "Select a folder containing .djvu files to merge into one PDF.\n"
            "The PDF will be named after the folder and created in the same location."
        )
        instructions.setWordWrap(True)
        instructions.setAlignment(Qt.AlignCenter)
        layout.addWidget(instructions)

        # Options group box
        options_group = QGroupBox("Conversion Options")
        options_layout = QVBoxLayout()

        # Quality selector
        quality_layout = QHBoxLayout()
        quality_label = QLabel("Quality:")
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["High (larger file)", "Medium (balanced)", "Low (smaller file)"])
        self.quality_combo.setCurrentIndex(1)  # Default to medium
        quality_layout.addWidget(quality_label)
        quality_layout.addWidget(self.quality_combo)
        quality_layout.addStretch()
        options_layout.addLayout(quality_layout)

        # Resize options
        resize_layout = QHBoxLayout()
        resize_label = QLabel("Max Size (px):")
        resize_layout.addWidget(resize_label)

        width_label = QLabel("Width:")
        self.width_input = QLineEdit()
        self.width_input.setPlaceholderText("e.g., 2480")
        self.width_input.setMaximumWidth(100)
        resize_layout.addWidget(width_label)
        resize_layout.addWidget(self.width_input)

        height_label = QLabel("Height:")
        self.height_input = QLineEdit()
        self.height_input.setPlaceholderText("e.g., 3508")
        self.height_input.setMaximumWidth(100)
        resize_layout.addWidget(height_label)
        resize_layout.addWidget(self.height_input)

        resize_layout.addStretch()
        options_layout.addLayout(resize_layout)

        # Keep ratio checkbox
        self.keep_ratio_checkbox = QCheckBox("Keep aspect ratio when resizing")
        self.keep_ratio_checkbox.setChecked(True)  # Default enabled
        options_layout.addWidget(self.keep_ratio_checkbox)

        # Rotation selector
        rotation_layout = QHBoxLayout()
        rotation_label = QLabel("Rotation:")
        self.rotation_combo = QComboBox()
        self.rotation_combo.addItems(["0° (no rotation)", "90° clockwise", "180° (upside down)", "270° counter-clockwise"])
        self.rotation_combo.setCurrentIndex(0)  # Default to no rotation
        rotation_layout.addWidget(rotation_label)
        rotation_layout.addWidget(self.rotation_combo)
        rotation_layout.addStretch()
        options_layout.addLayout(rotation_layout)

        # Flip options
        flip_layout = QHBoxLayout()
        self.flip_horizontal_checkbox = QCheckBox("Flip horizontally")
        self.flip_vertical_checkbox = QCheckBox("Flip vertically")
        flip_layout.addWidget(self.flip_horizontal_checkbox)
        flip_layout.addWidget(self.flip_vertical_checkbox)
        flip_layout.addStretch()
        options_layout.addLayout(flip_layout)

        # Split pages checkbox
        self.split_pages_checkbox = QCheckBox("Split double-page scans automatically")
        self.split_pages_checkbox.setChecked(True)  # Default enabled
        self.split_pages_checkbox.setToolTip(
            "When enabled, pages where width ≥ height will be split into two separate pages"
        )
        options_layout.addWidget(self.split_pages_checkbox)

        options_group.setLayout(options_layout)
        layout.addWidget(options_group)

        # Select folder button
        self.select_button = QPushButton("Select Folder and Convert")
        self.select_button.setMinimumHeight(40)
        self.select_button.clicked.connect(self.select_folder)
        layout.addWidget(self.select_button)

        # Status label
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # Progress bar (hidden by default)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        layout.addStretch()

    def select_folder(self):
        """Open folder selection dialog and start conversion."""
        folder_path = QFileDialog.getExistingDirectory(
            self,
            "Select Folder Containing DJVU Files",
            str(Path.home()),
            QFileDialog.ShowDirsOnly
        )

        if folder_path:
            self.start_conversion(folder_path)

    def start_conversion(self, folder_path: str):
        """Start the conversion process in a background thread."""
        # Get user settings
        quality_index = self.quality_combo.currentIndex()
        quality_map = {0: "high", 1: "medium", 2: "low"}
        quality = quality_map[quality_index]

        # Parse width and height
        max_width = None
        max_height = None
        try:
            width_text = self.width_input.text().strip()
            if width_text:
                max_width = int(width_text)
        except ValueError:
            QMessageBox.warning(self, "Invalid Width", "Please enter a valid number for width or leave it empty.")
            return

        try:
            height_text = self.height_input.text().strip()
            if height_text:
                max_height = int(height_text)
        except ValueError:
            QMessageBox.warning(self, "Invalid Height", "Please enter a valid number for height or leave it empty.")
            return

        keep_ratio = self.keep_ratio_checkbox.isChecked()

        rotation_index = self.rotation_combo.currentIndex()
        rotation_map = {0: 0, 1: 90, 2: 180, 3: 270}
        rotation = rotation_map[rotation_index]

        flip_horizontal = self.flip_horizontal_checkbox.isChecked()
        flip_vertical = self.flip_vertical_checkbox.isChecked()
        split_pages = self.split_pages_checkbox.isChecked()

        # Disable controls during conversion
        self.select_button.setEnabled(False)
        self.quality_combo.setEnabled(False)
        self.width_input.setEnabled(False)
        self.height_input.setEnabled(False)
        self.keep_ratio_checkbox.setEnabled(False)
        self.rotation_combo.setEnabled(False)
        self.flip_horizontal_checkbox.setEnabled(False)
        self.flip_vertical_checkbox.setEnabled(False)
        self.split_pages_checkbox.setEnabled(False)
        self.status_label.setText("Converting...")
        self.status_label.setStyleSheet("color: blue;")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate progress

        # Create and start conversion thread
        self.conversion_thread = ConversionThread(
            folder_path, quality, split_pages, rotation,
            flip_horizontal, flip_vertical, max_width, max_height, keep_ratio
        )
        self.conversion_thread.finished.connect(self.on_conversion_success)
        self.conversion_thread.error.connect(self.on_conversion_error)
        self.conversion_thread.start()

    def on_conversion_success(self, output_path: str):
        """Handle successful conversion."""
        self.select_button.setEnabled(True)
        self.quality_combo.setEnabled(True)
        self.width_input.setEnabled(True)
        self.height_input.setEnabled(True)
        self.keep_ratio_checkbox.setEnabled(True)
        self.rotation_combo.setEnabled(True)
        self.flip_horizontal_checkbox.setEnabled(True)
        self.flip_vertical_checkbox.setEnabled(True)
        self.split_pages_checkbox.setEnabled(True)
        self.status_label.setText("")
        self.progress_bar.setVisible(False)

        # Get file size for user feedback
        file_size = Path(output_path).stat().st_size / (1024 * 1024)  # MB

        QMessageBox.information(
            self,
            "Success",
            f"Successfully created:\n{output_path}\n\nFile size: {file_size:.1f} MB"
        )

    def on_conversion_error(self, error_message: str):
        """Handle conversion error."""
        self.select_button.setEnabled(True)
        self.quality_combo.setEnabled(True)
        self.width_input.setEnabled(True)
        self.height_input.setEnabled(True)
        self.keep_ratio_checkbox.setEnabled(True)
        self.rotation_combo.setEnabled(True)
        self.flip_horizontal_checkbox.setEnabled(True)
        self.flip_vertical_checkbox.setEnabled(True)
        self.split_pages_checkbox.setEnabled(True)
        self.status_label.setText("")
        self.progress_bar.setVisible(False)

        if "No .djvu files found" in error_message:
            QMessageBox.warning(
                self,
                "No DJVU Files Found",
                "The selected folder does not contain any .djvu files.\n\n"
                "Please select a folder with DJVU files."
            )
        elif "Unsupported DJVU format" in error_message or "Failed to process" in error_message:
            QMessageBox.critical(
                self,
                "Conversion Error",
                f"Failed to convert DJVU files:\n\n{error_message}\n\n"
                "The DJVU file may be corrupted or in an unsupported format."
            )
        else:
            QMessageBox.critical(
                self,
                "Error",
                f"An error occurred:\n\n{error_message}"
            )


def main():
    """Application entry point."""
    app = QApplication(sys.argv)
    app.setApplicationName("DJVU to PDF Converter")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
