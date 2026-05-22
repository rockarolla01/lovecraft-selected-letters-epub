#!/usr/bin/env bash
#
# build-epub.sh
# Creates an EPUB file with controlled file order using an array
#

set -euo pipefail

# =============================================
# CONFIGURATION
# =============================================

EPUB_NAME="lovecraft_selected_letters_1.epub"
EPUB_NAME_REL="../$EPUB_NAME"
SRC_FOLDER="lovecraft_selected_letters_1"
# Define the exact order of files here
# - First file MUST be "mimetype" (uncompressed)
# - Put files in the order you want them to appear in the ZIP
# - Use relative paths from the current directory
EPUB_FILES_ORDERED="epub_files.txt"


read_file_into_array() {
    local input_file="$1"
    local -n output_array="$2"

    output_array=()

    while IFS= read -r line || [[ -n "$line" ]]; do
        # Strip Windows CR (\r)
        line="${line%$'\r'}"

        output_array+=("$line")
    done < "$input_file"
}


declare -a FILE_ORDER=()
read_file_into_array "$EPUB_FILES_ORDERED" FILE_ORDER

# =============================================
# MAIN SCRIPT
# =============================================

cd "$(dirname "$0")/$SRC_FOLDER" || {
    echo "Error: cannot cd into my_book folder"
    exit 1
}

# Remove old EPUB if it exists
rm -f "$EPUB_NAME_REL"

echo "Building EPUB: $EPUB_NAME"
echo "Source folder: $SRC_FOLDER"
echo "Adding files in defined order..."

# 1. Add mimetype - MUST be first and STORED (no compression)
if [[ -f "mimetype" ]]; then
    zip -X -0 "$EPUB_NAME_REL" "mimetype"
    echo "  added: mimetype (stored, no compression)"
else
    echo "ERROR: mimetype file not found!"
    exit 1
fi

# 2. Add all other files in the specified order (with compression)
for file in "${FILE_ORDER[@]:1}"; do    # skip first element (mimetype)
    if [[ -e "$file" ]]; then
        zip -X -9 -r "$EPUB_NAME_REL" "$file" > /dev/null
        echo "  added: $file"
    else
        echo "  WARNING: file not found, skipping → $file"
    fi
done

echo ""
echo "EPUB created: $EPUB_NAME"
echo "Total files added: $(zip -sf "$EPUB_NAME_REL" | grep -c '^  [a-zA-Z0-9]')"

cd ..

./epubcheck.sh "$EPUB_NAME"

# Optional: quick validation
#if command -v epubcheck >/dev/null 2>&1; then
#    echo ""
#    echo "Running epubcheck..."
#    epubcheck "$EPUB_NAME_REL" | grep -E "Valid|ERROR|WARNING"
#else
#    echo "epubcheck not found — consider installing it for validation"
#fi

exit 0