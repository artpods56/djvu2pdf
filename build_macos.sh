#!/bin/bash

# Build script for DJVU to PDF macOS application
# This creates a distributable .app bundle for macOS

set -e  # Exit on error

echo "🔨 Building DJVU to PDF for macOS..."
echo ""

# Clean previous build artifacts
echo "Cleaning previous builds..."
rm -rf build/ dist/ "DJVU to PDF.spec"

# Ensure we're using the virtual environment
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found. Run 'uv venv' first."
    exit 1
fi

# Activate virtual environment
source .venv/bin/activate

# Verify dependencies are installed
echo "Verifying dependencies..."
if ! python -c "import PySide6" 2>/dev/null; then
    echo "❌ PySide6 not found. Run 'uv sync' first."
    exit 1
fi

if ! python -c "import djvu.decode" 2>/dev/null; then
    echo "❌ djvulibre-python not found. Run 'uv sync' first."
    exit 1
fi

# Create __init__.py if it doesn't exist
if [ ! -f "src/djvu2pdf/__init__.py" ]; then
    echo "Creating __init__.py..."
    touch src/djvu2pdf/__init__.py
fi

# Build with PyInstaller
echo ""
echo "Running PyInstaller..."
pyinstaller \
    --onedir \
    --windowed \
    --name "DJVU to PDF" \
    --add-data "src/djvu2pdf/core.py:." \
    --hidden-import "queue" \
    --hidden-import "threading" \
    --hidden-import "djvu.decode" \
    --hidden-import "djvu.sexpr" \
    --hidden-import "djvu.const" \
    --hidden-import "PIL._tkinter_finder" \
    --collect-all "djvu" \
    --collect-all "PIL" \
    src/djvu2pdf/app.py

# Check if build succeeded
if [ ! -d "dist/DJVU to PDF.app" ]; then
    echo "❌ Build failed - .app bundle not created"
    exit 1
fi

# Display results
echo ""
echo "✅ Build complete!"
echo ""
echo "📦 Application: dist/DJVU to PDF.app"
echo "📊 Size: $(du -sh "dist/DJVU to PDF.app" | cut -f1)"
echo ""
echo "To test the app, run:"
echo "  open \"dist/DJVU to PDF.app\""
echo ""
echo "To see logs if it doesn't work, run:"
echo "  \"dist/DJVU to PDF.app/Contents/MacOS/DJVU to PDF\""